"""Render stable still-image motion clips for product-video timelines."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image, ImageOps


# 非 macOS 以固定 2× 画布渲染后再下采样，消除慢推镜中的整数像素台阶。
DEFAULT_SUPERSAMPLE = 2
# VideoToolbox 硬编码可用时，以 1.5× 画布平衡慢推镜稳定性与渲染速度。
MACOS_SUPERSAMPLE = 1.5
# VideoToolbox 不支持 libx264 的 CRF 质量控制，改用适合 1080p30 静图运动的目标码率。
MACOS_VIDEO_BITRATE = "16M"
# 显式编码器选项：auto 先跑 1 帧空测探测 VideoToolbox，不可用时自动回退 libx264。
ENCODER_CHOICES = ("auto", "libx264", "h264_videotoolbox")
# libx264 显式调用默认质量与预设（保持原有默认值兼容）。
DEFAULT_X264_CRF = 17
DEFAULT_X264_PRESET = "medium"
# auto 模式探测 h264_videotoolbox 失败时的回退参数。
FALLBACK_X264_CRF = 18
FALLBACK_X264_PRESET = "fast"
# 1 帧空测参数：避免无头/沙盒 macOS 下直接进入正式渲染后才报 187。
ENCODER_PROBE_INPUT = "color=black:s=64x64:d=0.1"
ENCODER_PROBE_TIMEOUT_S = 10
# 统一输出 Rec.709 色彩空间元数据，避免广色域商品图与插入的 OP/ED 拼接时偏色。
BT709_COLOR_ARGS = ("-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709")
# 只在内容明显超出一屏时才滚动；较短长图改为整图缓慢推近展示。
MIN_SCROLL_TRAVEL_VIEWPORTS = 0.15
# 推镜默认最大缩放率（兼容原有不变量）。
PUSH_MAX_ZOOM = 1.045
PUSH_FOREGROUND_SCALE = 1 / PUSH_MAX_ZOOM
# 拉镜默认起始缩放率：从微放大平滑退回 1.0（终点恰好贴满至少一条完整轴，不产生四周留白小图）。
PULL_MAX_ZOOM = 1.08
# 长图滚动时保留少量左右空间，避免信息图贴边。
SCROLL_FOREGROUND_WIDTH_SCALE = 0.92
# 可读匀速：约 5.5 秒滚过一屏。只按这个速度走；镜头更长就停在末帧，更短就裁窗。
DEFAULT_SCROLL_VIEWPORTS_PER_SEC = 0.18
DEFAULT_MAX_VIEWPORTS_PER_SEC = DEFAULT_SCROLL_VIEWPORTS_PER_SEC
# 缓慢横向赏析：约 8.3 秒移动一个画面宽度。
DEFAULT_PAN_VIEWPORTS_PER_SEC = 0.12
# 16:9 细节图轻放大后慢扫，尽量让 6 秒镜头覆盖大部分行程。
DEFAULT_DETAIL_PAN_VIEWPORTS_PER_SEC = 0.04
# 细节扫镜保留 12% 横向余量（16:9 约 1.12×，上下各约裁 5.4%，比原 1.18×/7.6% 更保全主体）。
DETAIL_PAN_TARGET_VIEWPORTS = 0.12
MIN_DETAIL_PAN_TRAVEL_VIEWPORTS = 0.10
MIN_DETAIL_PAN_ASPECT_RATIO = 0.98
# 只有横向余量达到成片画面宽度的 15% 才值得自然宽图扫镜。
MIN_PAN_TRAVEL_VIEWPORTS = 0.15


@dataclass(frozen=True)
class RenderProfile:
    """Describe the render supersample scale and FFmpeg encoder configuration."""

    supersample: float
    encoder_args: tuple[str, ...]
    encoder: str = ""
    preset: str = DEFAULT_X264_PRESET
    default_crf: int = DEFAULT_X264_CRF
    fallback_from: str | None = None


def probe_encoder(encoder: str) -> bool:
    """Run a 1-frame FFmpeg null encode to test whether a video encoder works.

    Input: FFmpeg video encoder name (e.g. 'h264_videotoolbox' or 'libx264').
    Returns: True if the 1-frame black-frame encode exits with code 0, False otherwise.
    """
    try:
        result = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-v", "error",
                "-f", "lavfi", "-i", ENCODER_PROBE_INPUT,
                "-frames:v", "1", "-c:v", encoder, "-pix_fmt", "yuv420p",
                "-f", "null", "-",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=ENCODER_PROBE_TIMEOUT_S,
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def render_profile(system_name: str | None = None, *, encoder: str = "auto") -> RenderProfile:
    """Choose the motion render profile based on explicit encoder mode and live probing.

    Input: optional legacy `system_name` (ignored; kept only for signature compatibility) and
    `encoder` ('auto', 'libx264', or 'h264_videotoolbox').
    Returns: RenderProfile with supersample factor and encoder settings. In 'auto' mode, probes
    `h264_videotoolbox` with a 1-frame encode and falls back to `libx264` (-preset fast -crf 18)
    when unavailable.
    """
    del system_name
    if encoder not in ENCODER_CHOICES:
        raise ValueError(f"encoder must be one of {ENCODER_CHOICES}, got {encoder!r}")
    if encoder == "h264_videotoolbox":
        return RenderProfile(
            supersample=MACOS_SUPERSAMPLE,
            encoder_args=("-c:v", "h264_videotoolbox", "-b:v", MACOS_VIDEO_BITRATE),
            encoder="h264_videotoolbox",
        )
    if encoder == "libx264":
        return RenderProfile(
            supersample=DEFAULT_SUPERSAMPLE,
            encoder_args=("-c:v", "libx264", "-crf"),
            encoder="libx264",
            preset=DEFAULT_X264_PRESET,
            default_crf=DEFAULT_X264_CRF,
        )
    if probe_encoder("h264_videotoolbox"):
        return RenderProfile(
            supersample=MACOS_SUPERSAMPLE,
            encoder_args=("-c:v", "h264_videotoolbox", "-b:v", MACOS_VIDEO_BITRATE),
            encoder="h264_videotoolbox",
        )
    return RenderProfile(
        supersample=DEFAULT_SUPERSAMPLE,
        encoder_args=("-c:v", "libx264", "-crf"),
        encoder="libx264",
        preset=FALLBACK_X264_PRESET,
        default_crf=FALLBACK_X264_CRF,
        fallback_from="h264_videotoolbox",
    )


def encoder_args(profile: RenderProfile, crf: int | None = None) -> list[str]:
    """Build complete FFmpeg encoder arguments from a render profile.

    Input: selected render profile and optional x264 CRF override (`None` uses profile default).
    Returns: FFmpeg encoder argument list; CRF and preset apply only to `libx264`.
    """
    if profile.encoder_args[1] == "libx264":
        selected_crf = profile.default_crf if crf is None else crf
        return [*profile.encoder_args, str(selected_crf), "-preset", profile.preset]
    return list(profile.encoder_args)


def resolve_encoder_name(profile: RenderProfile) -> str:
    """Return the active video encoder name from a RenderProfile.

    Input: RenderProfile instance. Returns: encoder name string (e.g. 'libx264').
    """
    if profile.encoder:
        return profile.encoder
    if len(profile.encoder_args) >= 2 and profile.encoder_args[0] == "-c:v":
        return profile.encoder_args[1]
    return "unknown"


def run(command: list[str]) -> None:
    """Run one FFmpeg/FFprobe command.

    Input: complete command argument list. Returns: None after a successful process.
    """
    subprocess.run(command, check=True)


def run_atomic_encode(command: list[str], output: Path) -> None:
    """Encode to a unique partial MP4 in the destination folder and atomically replace `output`."""
    temporary = output.with_name(f".{output.stem}-{uuid.uuid4().hex}.partial.mp4")
    cmd = [*command[:-1], str(temporary)]
    try:
        run(cmd)
        if temporary.exists():
            temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)


def even(value: float) -> int:
    """Round a size down to the nearest positive even integer.

    Input: a pixel value. Returns: an H.264-compatible even pixel count.
    """
    return max(2, int(math.floor(value / 2) * 2))


def even_coord(value: float) -> int:
    """Round a crop origin down to an even non-negative integer (0 allowed)."""
    return max(0, int(math.floor(value / 2) * 2))


def image_dimensions(path: Path) -> tuple[int, int]:
    """Read the display image/video dimensions, honoring EXIF / displaymatrix 90°/270° rotation.

    Input: source media path. Returns: (width, height), or raises on invalid input.
    """
    if path.is_file():
        try:
            with Image.open(path) as img:
                width, height = ImageOps.exif_transpose(img).size
                if width > 0 and height > 0:
                    return width, height
        except Exception:
            pass

    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height:stream_tags=rotate:stream_side_data=rotation",
            "-of", "json", str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    raw = (result.stdout or "").strip()
    try:
        if raw.startswith("{"):
            stream = (json.loads(raw).get("streams") or [{}])[0]
            width = int(stream["width"])
            height = int(stream["height"])
            rot = 0
            tags = stream.get("tags") or {}
            if "rotate" in tags:
                rot = int(float(tags["rotate"]))
            for sd in stream.get("side_data_list") or []:
                if "rotation" in sd:
                    rot = int(float(sd["rotation"]))
            if abs(rot) % 180 == 90:
                width, height = height, width
        else:
            width, height = (int(value) for value in raw.split(","))
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"could not resolve image dimensions for {path}") from error
    if width <= 0 or height <= 0:
        raise ValueError(f"invalid image dimensions for {path}: {width}×{height}")
    return width, height


def parse_region(text: str | None) -> tuple[float, float] | None:
    """Parse a 0–1 vertical band `start,end` of the source image."""
    if not text:
        return None
    parts = [part.strip() for part in text.split(",")]
    if len(parts) != 2:
        raise ValueError("region must be START,END in 0–1 source-height fractions")
    start, end = float(parts[0]), float(parts[1])
    if not 0.0 <= start < end <= 1.0:
        raise ValueError("region START,END must satisfy 0 <= START < END <= 1")
    return start, end


@dataclass(frozen=True)
class ScrollWindow:
    crop_y: int
    crop_h: int
    source_w: int
    source_h: int
    cropped: bool
    viewport_heights: float
    viewports_per_sec: float
    region: tuple[float, float]
    can_scroll: bool
    scroll_s: float
    hold_s: float


@dataclass(frozen=True)
class PanPlan:
    """Describe the horizontal foreground size and bounded horizontal camera move."""

    foreground_w: int
    foreground_h: int
    travel: int
    viewport_widths: float
    viewports_per_sec: float
    zoom_factor: float
    detail_zoom: bool
    pan_s: float
    hold_s: float
    can_pan: bool
    direction: str = "right"
    y_offset: int = 0


def locked_scroll_pixels_per_sec(
    render_h: int,
    speed: float = DEFAULT_SCROLL_VIEWPORTS_PER_SEC,
) -> float:
    """Canvas pixels per second for every scroll clip. Height and duration do not change this."""
    if render_h <= 0 or speed <= 0:
        return 0.0
    return speed * render_h


def scroll_overlay_y(travel: int, pixels_per_sec: float) -> str:
    """Constant-speed overlay `y`. Motion stops at `-travel` so leftover time holds."""
    if travel < 1 or pixels_per_sec <= 0:
        return "0"
    return f"-min({travel}\\, {pixels_per_sec:.6f}*t)"


def locked_pan_pixels_per_sec(
    render_w: int,
    speed: float = DEFAULT_PAN_VIEWPORTS_PER_SEC,
) -> float:
    """Return the fixed horizontal crawl rate in canvas pixels per second."""
    if render_w <= 0 or speed <= 0:
        return 0.0
    return speed * render_w


def pan_crop_x(travel: int, pixels_per_sec: float, *, direction: str = "right") -> str:
    """Return a continuous crop x expression that scans left-to-right or right-to-left."""
    if travel < 1 or pixels_per_sec <= 0:
        return "0"
    if direction == "left":
        return f"max(0\\, {travel}-{pixels_per_sec:.6f}*t)"
    return f"min({travel}\\, {pixels_per_sec:.6f}*t)"


def pan_y_offset(foreground_h: int, render_h: int, *, anchor: str = "center", cy: float | None = None) -> int:
    """Compute the clamped vertical crop offset for horizontal pan shots."""
    max_y = max(0, foreground_h - render_h)
    if max_y == 0:
        return 0
    if cy is not None:
        if not 0.0 <= cy <= 1.0:
            raise ValueError("pan vertical center cy must be between 0 and 1")
        return max(0, min(even_coord(foreground_h * cy - render_h / 2), max_y))
    if anchor == "top":
        return 0
    if anchor == "bottom":
        return max_y
    return max_y // 2


def compute_pan_plan(
    source_w: int,
    source_h: int,
    render_w: int,
    render_h: int,
    duration: float,
    *,
    direction: str = "right",
    anchor: str = "center",
    cy: float | None = None,
    detail_target_viewports: float = DETAIL_PAN_TARGET_VIEWPORTS,
) -> PanPlan:
    """Plan a horizontal scan, using a restrained center/anchored zoom for detail images.

    Input: source dimensions, render canvas, shot duration, direction, and vertical anchor.
    Returns: scaled crop dimensions, available travel, selected fixed speed, motion/hold times,
    and suitability.
    """
    if min(source_w, source_h, render_w, render_h) <= 0 or duration <= 0:
        raise ValueError("sizes and duration must be positive")
    if direction not in {"right", "left"}:
        raise ValueError("direction must be right or left")
    if anchor not in {"top", "center", "bottom"}:
        raise ValueError("anchor must be top, center, or bottom")
    foreground_h = render_h
    foreground_w = even(source_w * foreground_h / source_h)
    travel = max(0, foreground_w - render_w)
    zoom_factor = 1.0
    detail_zoom = False
    speed_for_plan = DEFAULT_PAN_VIEWPORTS_PER_SEC
    min_travel_ratio = MIN_PAN_TRAVEL_VIEWPORTS

    # A near-output-aspect detail still has useful horizontal detail to reveal after a
    # restrained crop. Narrow/portrait compositions keep the safe push fallback.
    output_aspect = render_w / render_h
    source_aspect = source_w / source_h
    if (
        travel < render_w * MIN_PAN_TRAVEL_VIEWPORTS
        and source_aspect >= output_aspect * MIN_DETAIL_PAN_ASPECT_RATIO
    ):
        target_w = render_w * (1.0 + detail_target_viewports)
        if foreground_w < target_w:
            zoom_factor = target_w / foreground_w
            foreground_w = even(foreground_w * zoom_factor)
            foreground_h = even(foreground_h * zoom_factor)
            travel = max(0, foreground_w - render_w)
            detail_zoom = True
        speed_for_plan = DEFAULT_DETAIL_PAN_VIEWPORTS_PER_SEC
        min_travel_ratio = MIN_DETAIL_PAN_TRAVEL_VIEWPORTS

    can_pan = travel >= render_w * min_travel_ratio
    if not can_pan:
        return PanPlan(
            foreground_w=foreground_w,
            foreground_h=foreground_h,
            travel=travel,
            viewport_widths=foreground_w / render_w,
            viewports_per_sec=0.0,
            zoom_factor=1.0,
            detail_zoom=False,
            pan_s=0.0,
            hold_s=duration,
            can_pan=False,
            direction=direction,
            y_offset=0,
        )

    pixels_per_sec = locked_pan_pixels_per_sec(render_w, speed_for_plan)
    pan_s = min(duration, travel / pixels_per_sec)
    y_off = pan_y_offset(foreground_h, render_h, anchor=anchor, cy=cy)
    return PanPlan(
        foreground_w=foreground_w,
        foreground_h=foreground_h,
        travel=travel,
        viewport_widths=foreground_w / render_w,
        viewports_per_sec=speed_for_plan,
        zoom_factor=zoom_factor,
        detail_zoom=detail_zoom,
        pan_s=pan_s,
        hold_s=max(0.0, duration - pan_s),
        can_pan=True,
        direction=direction,
        y_offset=y_off,
    )


def has_meaningful_scroll(travel: float, render_h: int) -> bool:
    """Decide whether vertical overflow merits visible scrolling."""
    return travel >= render_h * MIN_SCROLL_TRAVEL_VIEWPORTS


def _hold_times(travel: float, render_h: int, duration: float, speed: float) -> tuple[float, float, float]:
    """Return (viewports_per_sec, scroll_s, hold_s) for a constant-speed crawl."""
    if travel <= 1 or speed <= 0 or render_h <= 0:
        return 0.0, 0.0, duration
    pixels_per_sec = speed * render_h
    scroll_s = min(duration, travel / pixels_per_sec)
    hold_s = max(0.0, duration - scroll_s)
    return speed, scroll_s, hold_s


def compute_scroll_window(
    source_w: int,
    source_h: int,
    render_w: int,
    render_h: int,
    duration: float,
    *,
    max_vps: float = DEFAULT_SCROLL_VIEWPORTS_PER_SEC,
    anchor: str = "top",
    region: tuple[float, float] | None = None,
) -> ScrollWindow:
    """Choose a vertical crop that can crawl at a fixed readable speed in `duration`."""
    if source_w <= 0 or source_h <= 0 or render_w <= 0 or render_h <= 0 or duration <= 0:
        raise ValueError("sizes and duration must be positive")
    if max_vps <= 0:
        raise ValueError("max viewports per second must be positive")
    if anchor not in {"top", "center", "bottom"}:
        raise ValueError("anchor must be top, center, or bottom")

    y0, y1 = region or (0.0, 1.0)
    band_y = even_coord(source_h * y0)
    band_h = even(source_h * (y1 - y0))
    band_h = max(2, min(band_h, source_h - band_y))
    fg_w = even(render_w * SCROLL_FOREGROUND_WIDTH_SCALE)
    viewport_src = max(2, even(render_h * source_w / fg_w))
    scaled_band_h = even(band_h * fg_w / source_w)
    full_viewports = max(0.0, (scaled_band_h - render_h) / render_h)
    band_viewports = scaled_band_h / render_h if render_h else 0.0

    full_travel = scaled_band_h - render_h
    if scaled_band_h <= render_h or not has_meaningful_scroll(full_travel, render_h):
        crop_h = min(source_h - band_y, max(band_h, viewport_src))
        return ScrollWindow(
            crop_y=band_y,
            crop_h=crop_h,
            source_w=source_w,
            source_h=source_h,
            cropped=region is not None or crop_h < source_h,
            viewport_heights=band_viewports,
            viewports_per_sec=0.0,
            region=(y0, y1),
            can_scroll=False,
            scroll_s=0.0,
            hold_s=duration,
        )

    max_travel = max_vps * duration * render_h
    if full_travel <= max_travel + 1:
        vps, scroll_s, hold_s = _hold_times(full_travel, render_h, duration, max_vps)
        return ScrollWindow(
            crop_y=band_y,
            crop_h=band_h,
            source_w=source_w,
            source_h=source_h,
            cropped=region is not None,
            viewport_heights=1.0 + full_viewports,
            viewports_per_sec=vps,
            region=(y0, y1),
            can_scroll=full_travel > 1,
            scroll_s=scroll_s,
            hold_s=hold_s,
        )

    target_scaled_h = even(render_h + max_travel)
    crop_h = even(target_scaled_h * source_w / fg_w)
    crop_h = max(viewport_src, min(crop_h, band_h))
    leftover = max(0, band_h - crop_h)
    if anchor == "bottom":
        crop_y = band_y + leftover
    elif anchor == "center":
        crop_y = band_y + leftover // 2
    else:
        crop_y = band_y
    crop_y = max(0, min(even_coord(crop_y), source_h - crop_h))
    crop_h = min(crop_h, source_h - crop_y)
    used_top = crop_y / source_h
    used_bot = (crop_y + crop_h) / source_h
    travel = max(0.0, even(crop_h * fg_w / source_w) - render_h)
    if not has_meaningful_scroll(travel, render_h):
        vps, scroll_s, hold_s = 0.0, 0.0, duration
    else:
        vps, scroll_s, hold_s = _hold_times(travel, render_h, duration, max_vps)
    return ScrollWindow(
        crop_y=crop_y,
        crop_h=crop_h,
        source_w=source_w,
        source_h=source_h,
        cropped=True,
        viewport_heights=1.0 + full_viewports,
        viewports_per_sec=vps,
        region=(used_top, used_bot),
        can_scroll=has_meaningful_scroll(travel, render_h),
        scroll_s=scroll_s,
        hold_s=hold_s,
    )


def make_blurred_background(source: Path, output: Path, width: int, height: int) -> None:
    """Create one static blurred background image."""
    filters = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},boxblur=20:5,eq=brightness=-0.16:saturation=0.85"
    )
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source), "-vf", filters, "-frames:v", "1", str(output)])


def crop_source(source: Path, output: Path, crop_y: int, crop_h: int, source_w: int) -> None:
    """Write one vertical crop of the source image."""
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
        "-vf", f"crop={source_w}:{crop_h}:0:{crop_y}", "-frames:v", "1", str(output),
    ])


def build_zoompan_expr(
    frames: int,
    start_zoom: float,
    end_zoom: float,
    *,
    cx: float = 0.5,
    cy: float = 0.5,
    easing: str = "ease",
) -> tuple[str, str, str]:
    """Build continuous float zoompan expressions (z, x, y) for smooth anti-jitter zoom motion.

    At zoom == 1.0 the viewport matches the full base canvas so there is never 4-sided shrinkage.
    When zoom > 1.0 the viewport centers near (cx, cy) and clamps smoothly inside [0, iw - iw/zoom].
    """
    if start_zoom < 1.0 or end_zoom < 1.0:
        raise ValueError("zoom factors must be >= 1.0")
    if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0):
        raise ValueError("focus center cx, cy must be between 0 and 1")
    if easing not in {"ease", "linear"}:
        raise ValueError("easing must be ease or linear")
    denom = max(1, frames - 1)
    progress = f"min(1\\,on/{denom})"
    if easing == "ease":
        # Cosine ease-in-out is smooth at both start and landing, fully continuous in float.
        factor = f"(0.5-0.5*cos(PI*{progress}))"
    else:
        factor = progress
    delta = end_zoom - start_zoom
    z_expr = f"{start_zoom:.6f}+({delta:.6f})*{factor}"
    x_expr = f"clip(iw*{cx:.6f}-iw/zoom/2\\,0\\,iw-iw/zoom)"
    y_expr = f"clip(ih*{cy:.6f}-ih/zoom/2\\,0\\,ih-ih/zoom)"
    return z_expr, x_expr, y_expr


def _render_zoom_motion(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    start_zoom: float,
    end_zoom: float,
    cx: float = 0.5,
    cy: float = 0.5,
    easing: str = "ease",
    profile: RenderProfile | None = None,
) -> None:
    """Render an anti-jitter zoom-in or zoom-out clip from a single supersampled static base.

    The foreground is fit to touch at least one full axis of the base canvas at zoom=1.0,
    so zooming out stops cleanly at full-axis fit and never leaves 4-sided blur borders.
    """
    profile = profile or render_profile()
    render_width, render_height = even(width * profile.supersample), even(height * profile.supersample)
    peak_zoom = max(start_zoom, end_zoom)
    # Keep a modest overscan buffer for gentle moves; expand cleanly for larger close-up pulls.
    base_scale = max(1.08, min(1.8, peak_zoom * 0.95))
    canvas_width, canvas_height = even(render_width * base_scale), even(render_height * base_scale)
    frames = max(2, round(duration * fps))
    z_expr, x_expr, y_expr = build_zoompan_expr(
        frames, start_zoom, end_zoom, cx=cx, cy=cy, easing=easing,
    )
    with tempfile.TemporaryDirectory(prefix="stable-motion-") as temp_dir:
        temp = Path(temp_dir)
        base = temp / "base.png"
        base_filter = (
            f"[0:v]split=2[bgsrc][fgsrc];"
            f"[bgsrc]scale={canvas_width}:{canvas_height}:force_original_aspect_ratio=increase,"
            f"crop={canvas_width}:{canvas_height},boxblur=20:5,eq=brightness=-0.16:saturation=0.85[bg];"
            f"[fgsrc]format=rgba,scale={canvas_width}:{canvas_height}:"
            f"force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=rgb24"
        )
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source), "-filter_complex", base_filter, "-frames:v", "1", str(base)])
        zoom_filter = (
            f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d=1:"
            f"s={render_width}x{render_height}:fps={fps},"
            f"scale={width}:{height}:flags=lanczos:out_color_matrix=bt709,format=yuv420p"
        )
        run_atomic_encode([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-framerate", str(fps), "-i", str(base),
            "-t", f"{duration:.6f}", "-vf", zoom_filter, "-an", *encoder_args(profile, crf),
            *BT709_COLOR_ARGS, "-movflags", "+faststart", str(output),
        ], output)


def render_push(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    focus: tuple[float, float, float] | None = None,
    easing: str = "ease",
    profile: RenderProfile | None = None,
) -> None:
    """Render a smooth push-in (1.0 -> zoom) without 4-sided shrinkage or jitter."""
    cx, cy, end_zoom = focus or (0.5, 0.5, PUSH_MAX_ZOOM)
    _render_zoom_motion(
        source, output, duration, fps, width, height, crf,
        start_zoom=1.0, end_zoom=end_zoom, cx=cx, cy=cy, easing=easing, profile=profile,
    )


def render_pull(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    focus: tuple[float, float, float] | None = None,
    easing: str = "ease",
    profile: RenderProfile | None = None,
) -> None:
    """Render a smooth close-up pull-out (zoom -> 1.0) that stops at full-axis fit.

    Ideal for large detail shots: reveals from a local area out to the whole frame
    without ever shrinking into a small centered box surrounded by 4-sided blur padding.
    """
    cx, cy, start_zoom = focus or (0.5, 0.5, PULL_MAX_ZOOM)
    _render_zoom_motion(
        source, output, duration, fps, width, height, crf,
        start_zoom=start_zoom, end_zoom=1.0, cx=cx, cy=cy, easing=easing, profile=profile,
    )


def render_scroll(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    max_vps: float = DEFAULT_SCROLL_VIEWPORTS_PER_SEC,
    anchor: str = "top",
    region: tuple[float, float] | None = None,
    profile: RenderProfile | None = None,
) -> ScrollWindow:
    """Render a top-to-bottom detail-image scroll at a fixed readable speed."""
    source_width, source_height = image_dimensions(source)
    profile = profile or render_profile()
    render_width, render_height = even(width * profile.supersample), even(height * profile.supersample)
    window = compute_scroll_window(
        source_width, source_height, render_width, render_height, duration,
        max_vps=max_vps, anchor=anchor, region=region,
    )
    with tempfile.TemporaryDirectory(prefix="stable-motion-") as temp_dir:
        cropped = Path(temp_dir) / "crop.png"
        need_crop = window.crop_y > 0 or window.crop_h < source_height
        plate = cropped if need_crop else source
        if need_crop:
            crop_source(source, cropped, window.crop_y, window.crop_h, source_width)
        if not window.can_scroll:
            render_push(plate, output, duration, fps, width, height, crf, profile=profile)
            return window
        crop_w, crop_h = image_dimensions(plate)
        foreground_width = even(render_width * SCROLL_FOREGROUND_WIDTH_SCALE)
        foreground_height = even(crop_h * foreground_width / crop_w)
        travel = max(1, foreground_height - render_height)
        pixels_per_sec = locked_scroll_pixels_per_sec(render_height, max_vps)
        background = Path(temp_dir) / "background.png"
        make_blurred_background(plate, background, render_width, render_height)
        filter_complex = (
            f"[1:v]format=rgba,scale={foreground_width}:{foreground_height}[fg];"
            f"[0:v][fg]overlay=x=(W-w)/2:y='{scroll_overlay_y(travel, pixels_per_sec)}':eval=frame,"
            f"scale={width}:{height}:flags=lanczos:out_color_matrix=bt709,format=yuv420p"
        )
        run_atomic_encode([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-loop", "1", "-framerate", str(fps), "-i", str(background),
            "-loop", "1", "-framerate", str(fps), "-i", str(plate), "-t", f"{duration:.6f}",
            "-filter_complex", filter_complex, "-r", str(fps), "-an", *encoder_args(profile, crf),
            *BT709_COLOR_ARGS, "-movflags", "+faststart", str(output),
        ], output)
    return window


def render_pan(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    direction: str = "right",
    anchor: str = "center",
    cy: float | None = None,
    profile: RenderProfile | None = None,
) -> PanPlan:
    """Render a horizontal camera scan over a wide or near-16:9 detail still image."""
    source_width, source_height = image_dimensions(source)
    profile = profile or render_profile()
    render_width = even(width * profile.supersample)
    render_height = even(height * profile.supersample)
    plan = compute_pan_plan(
        source_width, source_height, render_width, render_height, duration,
        direction=direction, anchor=anchor, cy=cy,
    )
    if not plan.can_pan:
        render_push(source, output, duration, fps, width, height, crf, profile=profile)
        return plan

    pixels_per_sec = locked_pan_pixels_per_sec(render_width, plan.viewports_per_sec)
    x_expression = pan_crop_x(plan.travel, pixels_per_sec, direction=plan.direction)
    video_filter = (
        f"scale={plan.foreground_w}:{plan.foreground_h}:flags=lanczos,"
        f"crop={render_width}:{render_height}:x='{x_expression}':y={plan.y_offset},"
        f"scale={width}:{height}:flags=lanczos:out_color_matrix=bt709,format=yuv420p"
    )
    run_atomic_encode([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(fps), "-i", str(source),
        "-t", f"{duration:.6f}", "-vf", video_filter,
        "-r", str(fps), "-an", *encoder_args(profile, crf),
        *BT709_COLOR_ARGS, "-movflags", "+faststart", str(output),
    ], output)
    return plan


def render_pan_right(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    anchor: str = "center",
    cy: float | None = None,
    profile: RenderProfile | None = None,
) -> PanPlan:
    """Render a left-to-right camera scan (backward-compatible wrapper)."""
    return render_pan(
        source, output, duration, fps, width, height, crf,
        direction="right", anchor=anchor, cy=cy, profile=profile,
    )


def render_pan_left(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    anchor: str = "center",
    cy: float | None = None,
    profile: RenderProfile | None = None,
) -> PanPlan:
    """Render a right-to-left camera scan."""
    return render_pan(
        source, output, duration, fps, width, height, crf,
        direction="left", anchor=anchor, cy=cy, profile=profile,
    )


def parse_focus(text: str | None, *, default_zoom: float = 1.4) -> tuple[float, float, float]:
    """Parse normalized focus spec `X,Y,ZOOM` (X,Y in 0-1, ZOOM >= 1.0)."""
    if not text:
        return (0.5, 0.5, default_zoom)
    parts = [part.strip() for part in text.split(",")]
    if len(parts) != 3:
        raise ValueError("focus must be X,Y,ZOOM (e.g. 0.5,0.3,1.6)")
    cx, cy, zoom = float(parts[0]), float(parts[1]), float(parts[2])
    if not (0.0 <= cx <= 1.0 and 0.0 <= cy <= 1.0):
        raise ValueError("focus X,Y must be between 0 and 1")
    if zoom < 1.0:
        raise ValueError("focus ZOOM must be >= 1.0")
    return cx, cy, zoom


def compute_focus_crop(
    source_w: int,
    source_h: int,
    output_w: int,
    output_h: int,
    cx: float,
    cy: float,
    zoom: float,
    *,
    preserve_source_aspect: bool = False,
) -> tuple[int, int, int, int]:
    """Compute a clamped source crop box (x, y, w, h) centered near (cx, cy) at `zoom`.

    When `preserve_source_aspect=False` (default), the base box is inscribed to the output
    aspect ratio before dividing by `zoom`. When `True`, it divides the full source size
    directly so portrait/square images don't lose extra top/bottom height unnecessarily.
    """
    if min(source_w, source_h, output_w, output_h) <= 0:
        raise ValueError("dimensions must be positive")
    if zoom < 1.0:
        raise ValueError("zoom must be >= 1.0")
    if preserve_source_aspect:
        base_w = float(source_w)
        base_h = float(source_h)
    else:
        target_aspect = output_w / output_h
        source_aspect = source_w / source_h
        if source_aspect >= target_aspect:
            base_h = source_h
            base_w = source_h * target_aspect
        else:
            base_w = source_w
            base_h = source_w / target_aspect
    crop_w = min(source_w, even(base_w / zoom))
    crop_h = min(source_h, even(base_h / zoom))
    x = even_coord(source_w * cx - crop_w / 2)
    y = even_coord(source_h * cy - crop_h / 2)
    x = max(0, min(x, source_w - crop_w))
    y = max(0, min(y, source_h - crop_h))
    return x, y, crop_w, crop_h


def render_static(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    profile: RenderProfile | None = None,
) -> None:
    """Render a still image scaled cleanly to canvas height with no zoom or motion."""
    profile = profile or render_profile()
    with tempfile.TemporaryDirectory(prefix="stable-motion-") as temp_dir:
        base = Path(temp_dir) / "base.png"
        base_filter = (
            f"[0:v]split=2[bgsrc][fgsrc];"
            f"[bgsrc]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=20:5,eq=brightness=-0.16:saturation=0.85[bg];"
            f"[fgsrc]format=rgba,scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=rgb24"
        )
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source), "-filter_complex", base_filter, "-frames:v", "1", str(base)])
        vf = f"scale={width}:{height}:flags=lanczos:out_color_matrix=bt709,format=yuv420p"
        run_atomic_encode([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-framerate", str(fps), "-i", str(base),
            "-t", f"{duration:.6f}", "-vf", vf, "-r", str(fps), "-an",
            *encoder_args(profile, crf), *BT709_COLOR_ARGS, "-movflags", "+faststart", str(output),
        ], output)


def render_focus(
    source: Path,
    output: Path,
    duration: float,
    fps: int,
    width: int,
    height: int,
    crf: int | None,
    *,
    focus: tuple[float, float, float] = (0.5, 0.5, 1.4),
    preserve_source_aspect: bool = False,
    profile: RenderProfile | None = None,
) -> tuple[int, int, int, int]:
    """Render a static close-up crop focused on normalized region (x, y, zoom).

    Always fits the cropped foreground to touch at least one full axis of the
    canvas (full height or full width) so there is never 4-sided blur padding.
    """
    source_w, source_h = image_dimensions(source)
    crop_x, crop_y, crop_w, crop_h = compute_focus_crop(
        source_w, source_h, width, height, focus[0], focus[1], focus[2],
        preserve_source_aspect=preserve_source_aspect,
    )
    profile = profile or render_profile()
    with tempfile.TemporaryDirectory(prefix="stable-motion-") as temp_dir:
        cropped = Path(temp_dir) / "focus.png"
        fg_filter = (
            f"[0:v]split=2[bgsrc][fgsrc];"
            f"[bgsrc]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},boxblur=20:5,eq=brightness=-0.16:saturation=0.85[bg];"
            f"[fgsrc]crop={crop_w}:{crop_h}:{crop_x}:{crop_y},"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,format=rgb24"
        )
        run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
            "-filter_complex", fg_filter, "-frames:v", "1", str(cropped),
        ])
        vf = f"scale={width}:{height}:flags=lanczos:out_color_matrix=bt709,format=yuv420p"
        run_atomic_encode([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-framerate", str(fps), "-i", str(cropped),
            "-t", f"{duration:.6f}", "-vf", vf, "-r", str(fps), "-an",
            *encoder_args(profile, crf), *BT709_COLOR_ARGS, "-movflags", "+faststart", str(output),
        ], output)
    return crop_x, crop_y, crop_w, crop_h


def main() -> None:
    """Parse CLI options and render one motion-stable product still clip."""
    parser = argparse.ArgumentParser(description="Render a motion-stable product still with FFmpeg.")
    parser.add_argument("source", type=Path, help="Input product/detail image")
    parser.add_argument("-o", "--output", type=Path, help="Output MP4 (omit with --probe)")
    parser.add_argument(
        "--mode",
        choices=("static", "focus", "push", "pull", "scroll", "pan-right", "pan-left"),
        default="push",
        help=(
            "Static height-fit, static close-up focus, push-in, pull-out (zoom -> 1.0), "
            "vertical scroll, left-to-right pan, or right-to-left pan"
        ),
    )
    parser.add_argument("--duration", type=float, required=True, help="Clip duration in seconds")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument(
        "--crf",
        type=int,
        default=None,
        help=(
            f"CRF for libx264 (default: {DEFAULT_X264_CRF} for explicit libx264, "
            f"{FALLBACK_X264_CRF} on auto fallback)"
        ),
    )
    parser.add_argument(
        "--encoder",
        choices=ENCODER_CHOICES,
        default="auto",
        help=(
            "Video encoder selection (auto runs a 1-frame h264_videotoolbox probe and "
            f"falls back to libx264 -preset {FALLBACK_X264_PRESET} -crf {FALLBACK_X264_CRF} on failure)"
        ),
    )
    parser.add_argument(
        "--focus",
        default=None,
        help="For focus/push/pull: normalized center and zoom X,Y,ZOOM (e.g. 0.5,0.28,1.45)",
    )
    parser.add_argument(
        "--easing",
        choices=("ease", "linear"),
        default="ease",
        help="Zoom curve for push/pull (default: ease, cosine ease-in-out)",
    )
    parser.add_argument(
        "--preserve-aspect",
        action="store_true",
        help="For --mode focus: crop directly from source aspect instead of forcing 16:9 first",
    )
    parser.add_argument(
        "--max-viewports-per-sec",
        type=float,
        default=DEFAULT_SCROLL_VIEWPORTS_PER_SEC,
        help="Locked vertical-scroll speed (default 0.18 screens/s); pan uses 0.12 wide or 0.04 detail.",
    )
    parser.add_argument(
        "--anchor",
        choices=("top", "center", "bottom"),
        default=None,
        help="Vertical anchor for scroll (default: top) or pan (default: center)",
    )
    parser.add_argument("--region", default=None, help="Vertical band START,END as 0–1 fractions of the source (e.g. 0.12,0.45)")
    parser.add_argument("--probe", action="store_true", help="Print the selected motion plan as JSON and exit")
    args = parser.parse_args()
    if not args.source.is_file():
        parser.error(f"source does not exist: {args.source}")
    if args.duration <= 0 or args.fps <= 0 or args.width <= 0 or args.height <= 0:
        parser.error("duration, fps, width and height must be positive")
    region = parse_region(args.region) if args.region else None
    default_zoom = PUSH_MAX_ZOOM if args.mode == "push" else (PULL_MAX_ZOOM if args.mode == "pull" else 1.4)
    focus = parse_focus(args.focus, default_zoom=default_zoom) if args.mode in {"focus", "push", "pull"} else (0.5, 0.5, 1.4)
    scroll_anchor = args.anchor or "top"
    pan_anchor = args.anchor or "center"
    profile = render_profile(encoder=args.encoder)
    active_encoder = resolve_encoder_name(profile)
    if profile.fallback_from and not args.probe:
        chosen_crf = profile.default_crf if args.crf is None else args.crf
        print(
            f"[stable_motion] {profile.fallback_from} probe failed; "
            f"falling back to {active_encoder} (-preset {profile.preset} -crf {chosen_crf})",
            file=sys.stderr,
        )

    if args.probe and args.mode == "focus":
        src_w, src_h = image_dimensions(args.source)
        cx, cy, cw, ch = compute_focus_crop(
            src_w, src_h, args.width, args.height, *focus,
            preserve_source_aspect=args.preserve_aspect,
        )
        print(json.dumps({
            "mode": "focus",
            "source_w": src_w,
            "source_h": src_h,
            "crop": [cx, cy, cw, ch],
            "focus": list(focus),
            "preserve_aspect": args.preserve_aspect,
            "encoder": active_encoder,
            "encoder_fallback_from": profile.fallback_from,
        }, ensure_ascii=False))
        return
    if args.probe and args.mode in {"push", "pull"}:
        src_w, src_h = image_dimensions(args.source)
        start_z, end_z = (1.0, focus[2]) if args.mode == "push" else (focus[2], 1.0)
        print(json.dumps({
            "mode": args.mode,
            "source_w": src_w,
            "source_h": src_h,
            "start_zoom": start_z,
            "end_zoom": end_z,
            "focus_center": [focus[0], focus[1]],
            "easing": args.easing,
            "encoder": active_encoder,
            "encoder_fallback_from": profile.fallback_from,
        }, ensure_ascii=False))
        return
    if args.probe and args.mode == "static":
        src_w, src_h = image_dimensions(args.source)
        print(json.dumps({
            "mode": "static",
            "source_w": src_w,
            "source_h": src_h,
            "encoder": active_encoder,
            "encoder_fallback_from": profile.fallback_from,
        }, ensure_ascii=False))
        return
    if args.probe and args.mode in {"pan-right", "pan-left"}:
        src_w, src_h = image_dimensions(args.source)
        render_w = even(args.width * profile.supersample)
        render_h = even(args.height * profile.supersample)
        direction = "left" if args.mode == "pan-left" else "right"
        plan = compute_pan_plan(
            src_w, src_h, render_w, render_h, args.duration,
            direction=direction, anchor=pan_anchor,
        )
        payload = asdict(plan)
        payload["locked_vps"] = plan.viewports_per_sec
        payload["encoder"] = active_encoder
        payload["encoder_fallback_from"] = profile.fallback_from
        print(json.dumps(payload, ensure_ascii=False))
        return
    if args.probe or args.mode == "scroll":
        src_w, src_h = image_dimensions(args.source)
        render_w, render_h = even(args.width * profile.supersample), even(args.height * profile.supersample)
        window = compute_scroll_window(
            src_w, src_h, render_w, render_h, args.duration,
            max_vps=args.max_viewports_per_sec, anchor=scroll_anchor, region=region,
        )
        if args.probe:
            payload = asdict(window)
            payload["region"] = list(window.region)
            payload["locked_vps"] = DEFAULT_SCROLL_VIEWPORTS_PER_SEC
            payload["encoder"] = active_encoder
            payload["encoder_fallback_from"] = profile.fallback_from
            print(json.dumps(payload, ensure_ascii=False))
            return
    if args.output is None:
        parser.error("--output is required unless --probe")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.mode == "static":
        render_static(
            args.source, args.output, args.duration, args.fps, args.width, args.height, args.crf,
            profile=profile,
        )
        print(f"stable motion → {args.output} (static, {args.duration:.2f}s, {active_encoder})")
        return
    if args.mode == "focus":
        cx, cy, cw, ch = render_focus(
            args.source, args.output, args.duration, args.fps, args.width, args.height, args.crf,
            focus=focus, preserve_source_aspect=args.preserve_aspect, profile=profile,
        )
        print(
            f"stable motion → {args.output} (focus, {args.duration:.2f}s, "
            f"crop={cw}x{ch}+{cx}+{cy}, zoom={focus[2]:.2f}x, {active_encoder})"
        )
        return
    if args.mode == "push":
        render_push(
            args.source, args.output, args.duration, args.fps, args.width, args.height, args.crf,
            focus=focus, easing=args.easing, profile=profile,
        )
        print(
            f"stable motion → {args.output} (push, {args.duration:.2f}s, "
            f"1.00x→{focus[2]:.3f}x, {args.easing}, {active_encoder})"
        )
        return
    if args.mode == "pull":
        render_pull(
            args.source, args.output, args.duration, args.fps, args.width, args.height, args.crf,
            focus=focus, easing=args.easing, profile=profile,
        )
        print(
            f"stable motion → {args.output} (pull, {args.duration:.2f}s, "
            f"{focus[2]:.3f}x→1.00x, {args.easing}, {active_encoder})"
        )
        return
    if args.mode in {"pan-right", "pan-left"}:
        direction = "left" if args.mode == "pan-left" else "right"
        plan = render_pan(
            args.source, args.output, args.duration, args.fps, args.width, args.height, args.crf,
            direction=direction, anchor=pan_anchor, profile=profile,
        )
        motion_kind = (
            f"detail pan-{direction}" if plan.detail_zoom else f"pan-{direction}"
        ) if plan.can_pan else "full-height push (not enough horizontal travel)"
        print(
            f"stable motion → {args.output} ({motion_kind}, {args.duration:.2f}s, "
            f"travel={plan.travel}px, zoom={plan.zoom_factor:.2f}x, y={plan.y_offset}, "
            f"{plan.viewports_per_sec:.2f} vp/s, hold {plan.hold_s:.2f}s, {active_encoder})"
        )
        return
    window = render_scroll(
        args.source, args.output, args.duration, args.fps, args.width, args.height, args.crf,
        max_vps=args.max_viewports_per_sec, anchor=scroll_anchor, region=region, profile=profile,
    )
    motion_kind = "scroll" if window.can_scroll else "full-height push"
    print(
        f"stable motion → {args.output} ({motion_kind}, {args.duration:.2f}s, "
        f"crop y={window.crop_y} h={window.crop_h}, "
        f"{window.viewports_per_sec:.2f} vp/s, hold {window.hold_s:.2f}s, {active_encoder})"
    )


if __name__ == "__main__":
    main()
