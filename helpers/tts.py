"""Generate voiceover audio from text (TTS).

Unified interface for text-to-speech providers:

  - fish:       Fish Audio TTS and persistent private voice cloning (FISH_API_KEY)
  - elevenlabs: ElevenLabs text-to-speech (ELEVENLABS_API_KEY)

Output is a plain audio file (mp3/wav) that can be mixed into a video
with ffmpeg.

Usage:
    # Fish Audio (default) — needs --fish-voice-id or --reference-audio
    python helpers/tts.py "这段话用克隆声音" -o voice.mp3 --reference-audio sample.wav
    python helpers/tts.py "继续使用同一声线" -o voice.mp3 --fish-voice-id <fish_voice_id>

    # Fish Audio advanced generation controls (JSON object)
    python helpers/tts.py "更稳定的旁白" -o voice.mp3 --fish-voice-id <fish_voice_id> \
        --extra_params '{"temperature": 0.5, "top_p": 0.7, "repetition_penalty": 1.2}'

    # ElevenLabs
    python helpers/tts.py "Hello world" -o voice.mp3 --provider elevenlabs
    python helpers/tts.py "Hello" -o voice.mp3 --provider elevenlabs --voice-id <elevenlabs_voice_id>

    # Read text from a file
    python helpers/tts.py --text-file script.txt -o voice.mp3
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import requests

from env_file import load_env_value


# ---------------------------------------------------------------------------
# API key loading (same .env convention as transcribe.py)
# ---------------------------------------------------------------------------

PROVIDER_ENV_KEYS = {
    "elevenlabs": "ELEVENLABS_API_KEY",
    "fish": "FISH_API_KEY",
}


def load_api_key(provider: str) -> str:
    """Load an API key from the user config .env, skill-root, cwd, or the environment."""
    env_var = PROVIDER_ENV_KEYS[provider]
    value = load_env_value(env_var)
    if not value:
        sys.exit(f"{env_var} not found in .env or environment")
    return value


# ---------------------------------------------------------------------------
# ElevenLabs TTS
# ---------------------------------------------------------------------------

ELEVENLABS_TTS_URL = "https://api.elevenlabs.io/v1/text-to-speech"

# Rachel — a sensible default; override with --voice-id.
ELEVENLABS_DEFAULT_VOICE_ID = "21m00Tcm4TlvDq8ikWAM"
ELEVENLABS_DEFAULT_MODEL = "eleven_multilingual_v2"


def synthesize_elevenlabs(
    text: str,
    api_key: str,
    voice_id: str = ELEVENLABS_DEFAULT_VOICE_ID,
    model_id: str = ELEVENLABS_DEFAULT_MODEL,
    output_format: str = "mp3_44100_128",
    stability: float = 0.5,
    similarity_boost: float = 0.75,
    style: float = 0.0,
) -> bytes:
    """Call ElevenLabs TTS and return raw audio bytes."""
    url = f"{ELEVENLABS_TTS_URL}/{voice_id}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": model_id,
        "voice_settings": {
            "stability": stability,
            "similarity_boost": similarity_boost,
            "style": style,
        },
    }
    resp = requests.post(
        f"{url}?output_format={output_format}",
        headers=headers,
        json=payload,
        timeout=600,
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"ElevenLabs TTS returned {resp.status_code}: {resp.text[:500]}"
        )
    return resp.content


# ---------------------------------------------------------------------------
# Fish Audio TTS and persistent voice cloning
# ---------------------------------------------------------------------------

FISH_CREATE_VOICE_URL = "https://api.fish.audio/model"
FISH_TTS_URL = "https://api.fish.audio/v1/tts"
FISH_DEFAULT_MODEL = "s2.1-pro-free"
FISH_REFERENCE_SUFFIXES = {".wav", ".mp3", ".m4a", ".opus"}
FISH_OUTPUT_FORMATS = {".mp3": "mp3", ".wav": "wav", ".pcm": "pcm", ".opus": "opus"}
FISH_PROTECTED_EXTRA_PARAMS = {"text", "reference_id", "references", "format", "model"}


def parse_fish_extra_params(raw_value: str | None) -> dict[str, object]:
    """Parse Fish Audio advanced parameters from a JSON object.

    Input: optional JSON from ``--extra_params``. Returns: a JSON-object
    dictionary safe to merge into the Fish TTS payload. Raises ValueError for
    malformed JSON, non-object JSON, or fields owned by the CLI.
    """
    if raw_value is None:
        return {}
    try:
        params = json.loads(raw_value)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--extra_params must be valid JSON: {exc.msg}") from exc
    if not isinstance(params, dict):
        raise ValueError("--extra_params must be a JSON object")
    protected = sorted(FISH_PROTECTED_EXTRA_PARAMS.intersection(params))
    if protected:
        raise ValueError(
            "--extra_params cannot override CLI-owned fields: " + ", ".join(protected)
        )
    return params


def fish_output_format(output_path: Path) -> str:
    """Map a Fish Audio output file suffix to its API format.

    Input: requested output path. Returns: Fish Audio's matching format name.
    Raises ValueError when the suffix cannot reliably describe the payload.
    """
    output_format = FISH_OUTPUT_FORMATS.get(output_path.suffix.lower())
    if output_format is None:
        supported = ", ".join(sorted(FISH_OUTPUT_FORMATS))
        raise ValueError(f"Fish output must use one of: {supported}")
    return output_format


def create_fish_voice(
    reference_audio: Path,
    api_key: str,
    title: str,
    description: str | None = None,
) -> str:
    """Create a private Fish Audio voice from one sample and return its voice ID.

    Inputs: an existing reference audio path, Fish API key, model title, and
    optional description. Returns: the trained or newly-created voice ID.
    """
    if reference_audio.suffix.lower() not in FISH_REFERENCE_SUFFIXES:
        supported = ", ".join(sorted(FISH_REFERENCE_SUFFIXES))
        raise ValueError(f"Fish reference audio must be one of: {supported}")
    with reference_audio.open("rb") as audio_file:
        response = requests.post(
            FISH_CREATE_VOICE_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            data={
                "type": "tts",
                "title": title,
                "description": description or "Voice cloned for video narration",
                "visibility": "private",
                "train_mode": "fast",
            },
            files={"voices": (reference_audio.name, audio_file)},
            timeout=600,
        )
    if response.status_code not in (200, 201):
        raise RuntimeError(
            f"Fish Audio voice clone returned {response.status_code}: {response.text[:500]}"
        )
    try:
        voice_id = response.json().get("_id") or response.json().get("id")
    except ValueError as exc:
        raise RuntimeError("Fish Audio voice clone returned invalid JSON") from exc
    if not voice_id:
        raise RuntimeError(f"Fish Audio voice clone response has no voice ID: {response.text[:500]}")
    return str(voice_id)


def synthesize_fish(
    text: str,
    api_key: str,
    reference_id: str,
    model: str = FISH_DEFAULT_MODEL,
    output_format: str = "mp3",
    extra_params: dict[str, object] | None = None,
) -> bytes:
    """Synthesize text with a Fish Audio voice model and return MP3 audio bytes.

    Inputs: synthesis text, Fish API key, reusable Fish voice ID, model name,
    output format, and optional advanced API parameters. Returns: complete audio bytes.
    """
    payload: dict[str, object] = {
        "text": text,
        "reference_id": reference_id,
        "format": output_format,
    }
    if extra_params:
        payload.update(extra_params)
    response = requests.post(
        FISH_TTS_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "model": model,
        },
        json=payload,
        timeout=600,
    )
    if response.status_code != 200:
        raise RuntimeError(f"Fish Audio TTS returned {response.status_code}: {response.text[:500]}")
    return response.content


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(
        description="Generate voiceover audio from text (Fish Audio / ElevenLabs TTS)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("text", nargs="?", help="Text to synthesize")
    ap.add_argument("--text", dest="inline_text", help="Text to synthesize")
    ap.add_argument("--text-file", type=Path, help="Read text from a file (UTF-8)")
    ap.add_argument("-o", "--output", type=Path, required=True, help="Output audio path")

    ap.add_argument(
        "--provider",
        choices=["fish", "elevenlabs"],
        default="fish",
        help="TTS provider (default: fish)",
    )

    # ---- ElevenLabs options ------------------------------------------------
    ap.add_argument(
        "--voice-id",
        default=None,
        help=f"ElevenLabs voice ID (default: {ELEVENLABS_DEFAULT_VOICE_ID})",
    )
    ap.add_argument(
        "--model-id",
        default=None,
        help=f"ElevenLabs model ID (default: {ELEVENLABS_DEFAULT_MODEL})",
    )
    ap.add_argument("--stability", type=float, default=0.5)
    ap.add_argument("--similarity-boost", type=float, default=0.75)
    ap.add_argument("--el-style", type=float, default=0.0, dest="el_style",
                    help="ElevenLabs style exaggeration (0.0-1.0)")

    # ---- Fish Audio options ------------------------------------------------
    ap.add_argument(
        "--reference-audio",
        type=Path,
        default=None,
        help="Path to a .wav/.mp3/.m4a/.opus sample for Fish Audio private voice cloning",
    )
    ap.add_argument(
        "--fish-voice-id",
        default=None,
        help="Existing Fish Audio voice model ID to reuse",
    )
    ap.add_argument(
        "--fish-voice-title",
        default="Video Use Voice Clone",
        help="Title used only when creating a Fish Audio voice clone",
    )
    ap.add_argument(
        "--fish-description",
        default=None,
        help="Optional description saved with a newly created Fish Audio voice clone",
    )
    ap.add_argument(
        "--fish-model",
        default=FISH_DEFAULT_MODEL,
        help=f"Fish Audio synthesis model (default: {FISH_DEFAULT_MODEL})",
    )
    ap.add_argument(
        "--extra_params",
        "--extra-params",
        dest="extra_params",
        default=None,
        help=(
            "Fish Audio advanced TTS parameters as a JSON object, for example "
            "'{\"temperature\":0.5,\"top_p\":0.7}'. Cannot override text, "
            "reference_id, references, format, or model."
        ),
    )

    args = ap.parse_args()

    if args.extra_params and args.provider != "fish":
        ap.error("--extra_params is currently supported only with --provider fish")

    # Resolve text source
    if args.inline_text and args.text_file:
        ap.error("use either --text or --text-file, not both")
    if args.inline_text:
        text = args.inline_text.strip()
    elif args.text_file:
        text = args.text_file.read_text(encoding="utf-8").strip()
    elif args.text:
        text = args.text
    else:
        ap.error("provide text as a positional argument or --text-file")
    if not text:
        sys.exit("error: text is empty")

    args.output.parent.mkdir(parents=True, exist_ok=True)

    if args.provider == "elevenlabs":
        api_key = load_api_key("elevenlabs")
        print(f"[elevenlabs] synthesizing {len(text)} chars -> {args.output.name}")
        audio = synthesize_elevenlabs(
            text=text,
            api_key=api_key,
            voice_id=args.voice_id or ELEVENLABS_DEFAULT_VOICE_ID,
            model_id=args.model_id or ELEVENLABS_DEFAULT_MODEL,
            stability=args.stability,
            similarity_boost=args.similarity_boost,
            style=args.el_style,
        )
    else:  # fish
        api_key = load_api_key("fish")
        if args.fish_voice_id and args.reference_audio:
            ap.error("use either --fish-voice-id or --reference-audio with --provider fish, not both")
        if not args.fish_voice_id and not args.reference_audio:
            ap.error("Fish Audio requires --fish-voice-id or --reference-audio to clone a voice")
        if args.reference_audio and not args.reference_audio.exists():
            sys.exit(f"reference audio not found: {args.reference_audio}")
        voice_id = args.fish_voice_id
        if args.reference_audio:
            print(f"[fish] creating private voice clone from {args.reference_audio.name}")
            voice_id = create_fish_voice(
                reference_audio=args.reference_audio,
                api_key=api_key,
                title=args.fish_voice_title,
                description=args.fish_description,
            )
            print(f"[fish] created voice model: {voice_id}")
        try:
            extra_params = parse_fish_extra_params(args.extra_params)
            output_format = fish_output_format(args.output)
        except ValueError as exc:
            ap.error(str(exc))
        print(f"[fish:{args.fish_model}] synthesizing {len(text)} chars -> {args.output.name}")
        audio = synthesize_fish(
            text=text,
            api_key=api_key,
            reference_id=voice_id,
            model=args.fish_model,
            output_format=output_format,
            extra_params=extra_params,
        )

    args.output.write_bytes(audio)
    size_kb = args.output.stat().st_size / 1024
    print(f"done: {args.output} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
