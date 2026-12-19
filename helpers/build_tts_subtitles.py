"""Build final-audio-aligned SRT captions without adopting ASR wording."""

from __future__ import annotations

import argparse
import difflib
import json
import re
from pathlib import Path


# Sentence-final marks: a caption must break here and the mark is not shown.
SENTENCE_PUNCTUATION = "。！？；!?…"
# Clause marks: the preferred break point. When a whole sentence fits on one line
# anyway, the mark survives on screen as a single space, so the viewer still sees
# where the narrator paused.
CLAUSE_PUNCTUATION = "，、,"
# Decorative marks that never appear on screen.
ERASED_PUNCTUATION = SENTENCE_PUNCTUATION + "「」『』（）()【】[]《》\"'"

HARD_BREAK = frozenset(SENTENCE_PUNCTUATION)
SOFT_BREAK = frozenset(CLAUSE_PUNCTUATION)
# Minimum on-screen cue duration to avoid sub-second flashes when space before the
# next cue permits, matching upstream caption floor (0.35s).
MIN_CUE_DURATION_S = 0.35
# A real speech gap at or above this threshold inside an overlong unpunctuated
# clause is preferred as a split point before falling back to character counting.
PAUSE_BREAK_S = 0.30
# Lighter breathing pause used as a tie-breaker during balanced fallback splits.
SOFT_PAUSE_BREAK_S = 0.15


def normalized_characters(text: str) -> str:
    """Keep only spoken letters and digits for script-to-ASR alignment.

    Input: source script or ASR text. Returns: a punctuation-free comparison string.
    """
    return "".join(char.lower() for char in text if char.isalnum())


def format_caption_text(chunk: str) -> str:
    """Turn a script chunk into one on-screen caption line.

    Input: a source-text chunk that may still contain punctuation.
    Returns: caption text where sentence-final and decorative marks are dropped,
    clause marks become a single visible space, and quantity marks such as 1/7
    and 2.0 stay untouched.
    """
    caption = re.sub("[" + re.escape(ERASED_PUNCTUATION) + "]+", "", chunk)
    caption = re.sub("[" + re.escape(CLAUSE_PUNCTUATION) + "]+", " ", caption)
    return re.sub(r"\s+", " ", caption).strip()


def script_segments(script: str) -> list[tuple[str, bool]]:
    """Split the approved script at every clause boundary without losing text.

    Input: approved script. Returns: ordered (segment, is_sentence_end) pairs.
    Caption breaks may only land on these boundaries, so each cue stays a whole
    clause instead of being cut mid-phrase by a running character count.
    """
    segments: list[tuple[str, bool]] = []
    buffer = ""
    for char in script:
        if char == "\r":
            continue
        if char == "\n":
            if normalized_characters(buffer):
                segments.append((buffer, True))
                buffer = ""
            continue
        buffer += char
        if char in HARD_BREAK:
            segments.append((buffer, True))
            buffer = ""
        elif char in SOFT_BREAK:
            segments.append((buffer, False))
            buffer = ""
    if normalized_characters(buffer):
        segments.append((buffer, False))
    return segments


def segment_length(segments: list[tuple[str, bool]]) -> int:
    """Count the spoken characters carried by a list of segments."""
    return sum(len(normalized_characters(text)) for text, _ in segments)


def even_out_groups(
    groups: list[list[tuple[str, bool]]],
    maximum_characters: int,
    minimum_characters: int,
) -> list[list[tuple[str, bool]]]:
    """Push a trailing clause forward when it would strand a stub caption.

    Input: greedily packed groups and the per-line budget. Returns: the same
    clauses regrouped so neighbouring lines are less lopsided. Only clause marks
    move; a sentence-final mark never leaves the line it closes.
    """
    index = 0
    while index < len(groups) - 1:
        current, following = groups[index], groups[index + 1]
        if segment_length(following) >= minimum_characters or len(current) == 1:
            index += 1
            continue
        last = current[-1]
        last_length = len(normalized_characters(last[0]))
        moved = segment_length(current) - last_length
        after = segment_length(following) + last_length
        if (
            last[1]
            or moved < minimum_characters
            or after < minimum_characters
            or after > maximum_characters
        ):
            index += 1
            continue
        groups[index] = current[:-1]
        groups[index + 1] = [last] + following
        index += 1
    return groups


def group_segments(
    segments: list[tuple[str, bool]],
    maximum_characters: int,
    minimum_characters: int,
) -> list[list[tuple[str, bool]]]:
    """Pack segments into caption lines without ever exceeding the budget.

    Input: script segments plus the per-line budget. Returns: one segment list
    per caption line, greedily filled and then evened out.
    """
    groups: list[list[tuple[str, bool]]] = []
    current: list[tuple[str, bool]] = []
    for segment, is_sentence_end in segments:
        length = segment_length(current) + len(normalized_characters(segment))
        if current and length > maximum_characters:
            groups.append(current)
            current = []
        current.append((segment, is_sentence_end))
        if is_sentence_end:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return even_out_groups(groups, maximum_characters, minimum_characters)


def safe_break_positions(text: str) -> list[int]:
    """Locate indexes where a line may be cut without slicing a word in half.

    Input: caption text. Returns: ascending indexes, each the start of the next
    piece, marking Latin/CJK and space boundaries.
    """
    positions: list[int] = []
    for index in range(1, len(text)):
        before, after = text[index - 1], text[index]
        if before.isspace() != after.isspace():
            positions.append(index)
            continue
        if not before.isalnum() or not after.isalnum():
            continue
        before_cjk = "\u4e00" <= before <= "\u9fff"
        after_cjk = "\u4e00" <= after <= "\u9fff"
        if before_cjk != after_cjk:
            positions.append(index)
    return positions


def _normalized_offset_to_text_index(text: str, target_norm_offset: int) -> int | None:
    """Convert a 1-based normalized character offset inside `text` to a string slice index."""
    if target_norm_offset <= 0:
        return None
    seen = 0
    for idx, ch in enumerate(text):
        if ch.isalnum():
            seen += 1
            if seen == target_norm_offset:
                return idx + 1
    return None


def _balanced_cut_index(
    text: str, start: int, limit: int, soft_pause_positions: list[int]
) -> int:
    """Choose a balanced fallback split instead of stranding a 1–3 char stub.

    When an unpunctuated Chinese run exceeds the line budget with no strong pause or
    script boundary, cut near the midpoint (preferring a light breath pause if one
    sits close to the middle) so e.g. 20 chars become 10 + 10 rather than 18 + 2.
    """
    remaining_norm = len(normalized_characters(text[start:]))
    max_norm = len(normalized_characters(text[start:limit]))
    target_norm = (remaining_norm + 1) // 2
    candidates = [pos for pos in soft_pause_positions if start < pos <= limit]
    if candidates:
        def _dist(pos: int) -> int:
            return abs(len(normalized_characters(text[start:pos])) - target_norm)

        best = min(candidates, key=_dist)
        if _dist(best) <= 4:
            return best
    if remaining_norm <= 2 * max_norm:
        cut = start
        seen = 0
        for idx in range(start, limit):
            seen += len(normalized_characters(text[idx]))
            cut = idx + 1
            if seen >= target_norm:
                break
        return cut
    return limit


def split_overlong_caption(
    text: str,
    maximum_characters: int,
    pause_norm_offsets: set[int] | None = None,
    soft_pause_norm_offsets: set[int] | None = None,
) -> list[str]:
    """Hard-split one caption so no piece exceeds the single-line budget.

    Input: caption text, max normalized characters, and optional normalized-character
    offsets (relative to `text`) where the narrator paused in the audio.
    Returns: one or more pieces, cut at an ASR pause boundary first when one fits
    inside the budget, then at a Latin/CJK or space boundary, and finally at a
    balanced midpoint (preferring a light pause near the middle).
    """
    if maximum_characters < 1:
        raise ValueError("maximum_characters must be >= 1")
    if len(normalized_characters(text)) <= maximum_characters:
        return [text] if normalized_characters(text) else []

    safe = safe_break_positions(text)
    pause_positions = sorted(
        pos
        for offset in (pause_norm_offsets or set())
        if (pos := _normalized_offset_to_text_index(text, offset)) is not None
    )
    soft_pause_positions = sorted(
        pos
        for offset in (soft_pause_norm_offsets or set())
        if (pos := _normalized_offset_to_text_index(text, offset)) is not None
    )
    pieces: list[str] = []
    start = 0
    while len(normalized_characters(text[start:])) > maximum_characters:
        limit = start
        count = 0
        for index in range(start, len(text)):
            count += len(normalized_characters(text[index]))
            if count > maximum_characters:
                break
            limit = index + 1
        pause_candidate = max(
            (position for position in pause_positions if start < position <= limit),
            default=None,
        )
        safe_candidate = max(
            (position for position in safe if start < position <= limit),
            default=None,
        )
        if pause_candidate is not None:
            cut = pause_candidate
        elif safe_candidate is not None:
            cut = safe_candidate
        else:
            cut = _balanced_cut_index(text, start, limit, soft_pause_positions)
        pieces.append(text[start:cut].strip())
        start = cut
    pieces.append(text[start:].strip())
    return [piece for piece in pieces if normalized_characters(piece)]


def load_semantic_lines(lines_text: str, script: str, maximum_characters: int) -> list[str]:
    """Validate and return LLM-curated semantic caption lines.

    Every non-empty line becomes one caption cue. Spoken text must match `script`
    verbatim after punctuation/spacing normalization, and no line may exceed
    `maximum_characters` so the LLM retains full control over phrasing breaks
    without triggering silent mid-word cuts.
    """
    lines = [line.strip() for line in lines_text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("semantic lines file is empty")
    expected = normalized_characters(script)
    actual = "".join(normalized_characters(line) for line in lines)
    if expected != actual:
        limit = 120
        raise ValueError(
            "semantic lines file does not match the final TTS script verbatim.\n"
            f"script: {expected[:limit]}\n"
            f"lines:  {actual[:limit]}"
        )
    for index, line in enumerate(lines, 1):
        length = len(normalized_characters(line))
        if length == 0:
            raise ValueError(f"semantic line {index} has no spoken characters: {line!r}")
        if length > maximum_characters:
            raise ValueError(
                f"semantic line {index} exceeds {maximum_characters} characters "
                f"({length}): {line!r}"
            )
    return lines


def build_caption_chunks(
    script: str,
    maximum_characters: int,
    minimum_characters: int,
    pause_norm_offsets: set[int] | None = None,
    soft_pause_norm_offsets: set[int] | None = None,
) -> list[str]:
    """Turn the approved script into on-screen caption chunks.

    Input: approved script, per-line budget, and optional script-wide normalized
    character offsets where the audio has a speech pause >= PAUSE_BREAK_S.
    Returns: ordered chunks whose breaks sit on clause or sentence boundaries,
    falling back to an audio-pause, Latin/CJK cut, or balanced midpoint split
    only for a single clause longer than the budget.
    """
    if minimum_characters > maximum_characters:
        raise ValueError("minimum_characters must not exceed maximum_characters")
    chunks: list[str] = []
    norm_cursor = 0
    all_pauses = pause_norm_offsets or set()
    all_soft_pauses = soft_pause_norm_offsets or set()
    for group in group_segments(script_segments(script), maximum_characters, minimum_characters):
        group_text = "".join(text for text, _ in group)
        group_norm_len = len(normalized_characters(group_text))
        local_pauses = {
            offset - norm_cursor
            for offset in all_pauses
            if norm_cursor < offset < norm_cursor + group_norm_len
        }
        local_soft_pauses = {
            offset - norm_cursor
            for offset in all_soft_pauses
            if norm_cursor < offset < norm_cursor + group_norm_len
        }
        chunks.extend(
            split_overlong_caption(
                group_text, maximum_characters, local_pauses, local_soft_pauses
            )
        )
        norm_cursor += group_norm_len
    return chunks


def split_caption_text(
    script: str, maximum_characters: int, minimum_characters: int = 1
) -> list[str]:
    """Split a script into single-line semantic captions without dropping text.

    Input: approved script and the per-line character budget.
    Returns: ordered source-text chunks; punctuation remains until final SRT
    formatting.
    """
    return build_caption_chunks(script, maximum_characters, minimum_characters)


def source_to_asr_positions(source: str, words: list[dict]) -> tuple[str, list[int]]:
    """Map every normalized source character to an ASR character position.

    Input: final TTS script plus word-level ASR data. Returns: normalized source text
    and a same-length list of aligned ASR character indexes. Non-verbatim ASR errors
    (for example, brand-name recognition) are interpolated only for timing.
    """
    source_normalized = normalized_characters(source)
    asr_normalized = "".join(normalized_characters(word.get("text", "")) for word in words)
    matcher = difflib.SequenceMatcher(None, source_normalized, asr_normalized, autojunk=False)
    mapping = [-1] * len(source_normalized)
    for tag, source_start, source_end, asr_start, _asr_end in matcher.get_opcodes():
        if tag == "equal":
            for offset in range(source_end - source_start):
                mapping[source_start + offset] = asr_start + offset

    anchors = [index for index, value in enumerate(mapping) if value >= 0]
    if not anchors:
        raise ValueError("ASR has no text that can be aligned to the final TTS script")
    for index, value in enumerate(mapping):
        if value >= 0:
            continue
        left = max((anchor for anchor in anchors if anchor < index), default=None)
        right = min((anchor for anchor in anchors if anchor > index), default=None)
        if left is None:
            mapping[index] = mapping[right]  # type: ignore[index]
        elif right is None:
            mapping[index] = mapping[left]
        else:
            fraction = (index - left) / (right - left)
            mapping[index] = round(mapping[left] + fraction * (mapping[right] - mapping[left]))
    return source_normalized, mapping


def detect_pause_offsets(
    mapping: list[int],
    asr_char_to_word: list[int],
    spoken_words: list[dict],
    min_pause_s: float = PAUSE_BREAK_S,
) -> set[int]:
    """Find 1-based normalized source character offsets followed by an ASR pause.

    When an overlong unpunctuated clause must be split, breaking at a real speech
    pause keeps the visual cut aligned with the narrator's breathing.
    """
    pauses: set[int] = set()
    for src_idx in range(len(mapping) - 1):
        w_curr = asr_char_to_word[mapping[src_idx]]
        w_next = asr_char_to_word[mapping[src_idx + 1]]
        if w_next > w_curr:
            gap = float(spoken_words[w_next]["start"]) - float(spoken_words[w_curr]["end"])
            if gap >= min_pause_s:
                pauses.add(src_idx + 1)
    return pauses


def srt_timestamp(seconds: float) -> str:
    """Convert a floating-point timestamp to HH:MM:SS,mmm SRT form."""
    milliseconds = round(seconds * 1000)
    hours, milliseconds = divmod(milliseconds, 3_600_000)
    minutes, milliseconds = divmod(milliseconds, 60_000)
    seconds, milliseconds = divmod(milliseconds, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{milliseconds:03d}"


def build_srt(
    script: str,
    words: list[dict],
    maximum_characters: int,
    minimum_characters: int = 1,
    semantic_lines: str | None = None,
) -> str:
    """Create a verbatim-script SRT using ASR timestamps only.

    Input: final TTS script, word-level ASR words, caption length limits, and an
    optional LLM-curated semantic line-break text (one cue per line).
    Returns: complete UTF-8 SRT content with one semantic line per cue, never with
    two cues on screen at the same time, and extending sub-0.35s cues when space
    before the next cue allows.
    """
    spoken_words = [
        word
        for word in words
        if word.get("type") == "word" and normalized_characters(word.get("text", ""))
    ]
    asr_char_to_word: list[int] = []
    for word_index, word in enumerate(spoken_words):
        asr_char_to_word.extend([word_index] * len(normalized_characters(word["text"])))
    source_normalized, mapping = source_to_asr_positions(script, spoken_words)
    if semantic_lines is not None:
        chunks = load_semantic_lines(semantic_lines, script, maximum_characters)
    else:
        pause_offsets = detect_pause_offsets(
            mapping, asr_char_to_word, spoken_words, PAUSE_BREAK_S
        )
        soft_pause_offsets = detect_pause_offsets(
            mapping, asr_char_to_word, spoken_words, SOFT_PAUSE_BREAK_S
        )
        chunks = build_caption_chunks(
            script,
            maximum_characters,
            minimum_characters,
            pause_offsets,
            soft_pause_offsets,
        )
    cursor = 0
    previous_end = 0.0
    raw_cues: list[tuple[float, float, str]] = []
    for chunk in chunks:
        normalized = normalized_characters(chunk)
        start_source = cursor
        end_source = cursor + len(normalized) - 1
        start_asr = mapping[start_source]
        end_asr = mapping[end_source]
        start_index = asr_char_to_word[start_asr]
        end_index = asr_char_to_word[end_asr]
        # An unmatched run of source characters (a brand name the ASR renders as
        # unrelated syllables) is timed by interpolating between its neighbours.
        # That interpolation can land back inside the previous cue, which would
        # draw two captions on top of each other; walk forward to the first word
        # that actually starts after it instead.
        while (
            start_index < end_index
            and float(spoken_words[start_index]["start"]) < previous_end - 1e-3
        ):
            start_index += 1
        start_word = spoken_words[start_index]
        end_word = spoken_words[end_index]
        start_time = max(float(start_word["start"]), previous_end)
        end_time = max(float(end_word["end"]), start_time + MIN_CUE_DURATION_S)
        previous_end = end_time
        caption = format_caption_text(chunk)
        if "\n" in caption:
            raise ValueError("caption cue contains a line break; ad subtitles must stay one line")
        if len(normalized_characters(caption)) > maximum_characters:
            raise ValueError("caption cue exceeds the single-line character budget")
        raw_cues.append((start_time, end_time, caption))
        cursor += len(normalized)
    if cursor != len(source_normalized):
        raise ValueError("caption splitting did not preserve the complete final TTS script")

    lines: list[str] = []
    for number, (start_time, end_time, caption) in enumerate(raw_cues, 1):
        lines.extend(
            [
                str(number),
                f"{srt_timestamp(start_time)} --> {srt_timestamp(end_time)}",
                caption,
                "",
            ]
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build verbatim TTS subtitles, using ASR only for word-level timing."
    )
    parser.add_argument("script", type=Path, help="Exact final text sent to TTS")
    parser.add_argument("transcript", type=Path, help="Word-level ASR JSON of that final audio")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output SRT path")
    parser.add_argument(
        "--max-chars",
        type=int,
        default=18,
        help="Maximum normalized characters per single-line cue; ad burns must use 18",
    )
    parser.add_argument(
        "--min-chars",
        type=int,
        default=8,
        help="Preferred minimum characters per cue; a shorter stub is merged forward",
    )
    parser.add_argument(
        "--lines-file",
        type=Path,
        default=None,
        help="Optional LLM-curated caption file (one cue per line, verbatim match to script)",
    )
    args = parser.parse_args()
    script = args.script.read_text(encoding="utf-8").strip()
    transcript = json.loads(args.transcript.read_text(encoding="utf-8"))
    semantic_lines = args.lines_file.read_text(encoding="utf-8") if args.lines_file else None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        build_srt(
            script,
            transcript.get("words", []),
            args.max_chars,
            args.min_chars,
            semantic_lines=semantic_lines,
        ),
        encoding="utf-8",
    )
    mode = "LLM semantic lines" if semantic_lines is not None else "auto clause split"
    print(f"master SRT → {args.output} (verbatim final TTS script, {mode})")


if __name__ == "__main__":
    main()
