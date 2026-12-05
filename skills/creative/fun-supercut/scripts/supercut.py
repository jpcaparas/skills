#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=10.1"]
# ///
"""fun-supercut: turn phone videos and photos into a fun, shareable supercut from a JSON plan.

Subcommands
  doctor   check ffmpeg, filters, HDR and HEIC converters, transcribers, Pillow and fonts
  scan     inventory videos and photos: capture times, duplicates, screenshots, one contact sheet
  analyze  one video: HDR to SDR, contact sheets, word-timed transcript, quiet stretches
  frames   gridded stills from a video, or a gridded photo, for placing zooms, crops and text
  render   render a plan (see references/plan-format.md) into the finished video
  review   labelled contact sheet and loudness of a rendered video

Everything runs locally. Pillow is imported lazily so the planning logic stays testable
with the standard library alone.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import platform
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

FPS_DEFAULT = 30
RENDER_TAG = "made with fun-supercut"
MAX_SHORT_SIDE = 1080
CANVAS_PRESETS = {"portrait": (1080, 1920), "landscape": (1920, 1080), "square": (1080, 1080)}
VIDEO_EXTS = {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm", ".3gp", ".mts"}
IMAGE_EXTS = {".jpg", ".jpeg", ".heic", ".heif", ".png", ".webp", ".tif", ".tiff"}
CAPTION_STYLES = ("line", "pop", "title", "label")
BUILTIN_SOUNDS = ("whoosh", "pop", "shutter", "chime")
SOUND_VOLUME = {"whoosh": 0.55, "pop": 0.5, "shutter": 0.9, "chime": 0.6}
HDR_TRANSFERS = ("arib-std-b67", "smpte2084")
DEFAULT_LOOK = {"contrast": 1.06, "saturation": 1.18, "gamma": 0.97}
WHOOSH_LEAD = 0.28  # seconds of whoosh swell before the moment it announces
LINE_HOLD = 0.1  # dialogue captions linger this long after the last word
PHOTO_SECONDS = 2.5
COLOR_SECONDS = 2.0
FIT_MODES = ("auto", "cover", "blur", "polaroid")
KEN_BURNS = {"from": 1.0, "to": 1.08}
POLAROID_TILTS = (-5, 4, -3, 6, -6, 3)
MUSIC_TEMPO = 120
TRANSITIONS = {
    "fade": "fade", "flash": "fadewhite", "dip": "fadeblack", "dissolve": "dissolve",
    "slide": "slideleft", "slide-right": "slideright", "slide-up": "slideup", "slide-down": "slidedown",
    "wipe": "wipeleft", "smooth": "smoothleft", "whip": "hblur", "zoom": "zoomin", "circle": "circleopen",
    "pixel": "pixelize", "radial": "radial",
}
TRANSITION_SFX = {"slide": "whoosh", "slide-right": "whoosh", "slide-up": "whoosh", "slide-down": "whoosh",
                  "wipe": "whoosh", "smooth": "whoosh", "whip": "whoosh", "zoom": "whoosh", "flash": "shutter"}

FONT_CANDIDATES = {
    "bold": [
        ("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf", 0),
        ("/Library/Fonts/Arial Rounded Bold.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
        ("/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", 0),
        ("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", 0),
        ("C:/Windows/Fonts/arialbd.ttf", 0),
    ],
    "hand": [
        ("/System/Library/Fonts/Supplemental/ChalkboardSE.ttc", 2),
        ("/System/Library/Fonts/Supplemental/Chalkduster.ttf", 0),
        ("C:/Windows/Fonts/comicbd.ttf", 0),
    ],
}


# ----------------------------------------------------------------------------- shell helpers
def run(cmd: list[str], quiet: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or proc.stdout).strip().splitlines()[-12:])
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(cmd[:6])} ...\n{tail}")
    if not quiet and proc.stdout:
        print(proc.stdout, end="")
    return proc


def need(binary: str) -> str:
    path = shutil.which(binary)
    if not path:
        raise SystemExit(f"{binary} not found on PATH. Run `doctor` for install hints.")
    return path


def ffmpeg_filters() -> set[str]:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True)
    names = set()
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and re.fullmatch(r"[A-Z.|]{2,4}", parts[0]):
            names.add(parts[1])
    return names


def file_key(path: Path) -> str:
    st = path.stat()
    return hashlib.sha1(f"{path.resolve()}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:10]


def content_key(path: Path) -> str:
    """Cheap identity for duplicate detection: size plus a hash of the first and last MiB."""
    size = path.stat().st_size
    h = hashlib.sha1()
    with open(path, "rb") as f:
        h.update(f.read(1 << 20))
        if size > 2 << 20:
            f.seek(-(1 << 20), 2)
            h.update(f.read())
    return f"{size}:{h.hexdigest()}"


def media_kind(path: Path) -> str | None:
    ext = path.suffix.lower()
    return "video" if ext in VIDEO_EXTS else "photo" if ext in IMAGE_EXTS else None


# ----------------------------------------------------------------------------- probe
def ffprobe(path: Path) -> dict:
    need("ffprobe")
    proc = run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)])
    return json.loads(proc.stdout)


def summarize_probe(probe: dict) -> dict:
    """Display size (rotation applied), fps, HDR transfer, audio presence and capture time."""
    video = next((s for s in probe.get("streams", []) if s.get("codec_type") == "video"), None)
    if video is None:
        raise SystemExit("no video stream found")
    width, height = int(video["width"]), int(video["height"])
    rotation = 0
    for side in video.get("side_data_list", []) or []:
        if "rotation" in side:
            rotation = int(float(side["rotation"]))
    rotation = int(video.get("tags", {}).get("rotate", rotation) or rotation)
    if abs(rotation) % 180 == 90:
        width, height = height, width
    num, _, den = (video.get("avg_frame_rate") or video.get("r_frame_rate") or "30/1").partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 30.0
    fmt = probe.get("format", {})
    duration = float(fmt.get("duration") or video.get("duration") or 0)
    tags = fmt.get("tags", {}) or {}
    transfer = video.get("color_transfer", "")
    return {
        "width": width,
        "height": height,
        "rotation": rotation,
        "fps": round(fps, 3),
        "duration": duration,
        "transfer": transfer,
        "hdr": transfer in HDR_TRANSFERS,
        "has_audio": any(s.get("codec_type") == "audio" for s in probe.get("streams", [])),
        "codec": video.get("codec_name"),
        "created": tags.get("com.apple.quicktime.creationdate") or tags.get("creation_time"),
        "rendered": RENDER_TAG in str(tags.get("comment", "")),
    }


def canvas_size(width: int, height: int, max_short: int = MAX_SHORT_SIDE) -> tuple[int, int]:
    """Scale so the short side is at most max_short, keeping both sides even."""
    short = min(width, height)
    scale = min(1.0, max_short / short)
    return (int(round(width * scale / 2)) * 2, int(round(height * scale / 2)) * 2)


def decide_canvas(plan: dict, first_video: tuple[int, int] | None, first_photo: tuple[int, int] | None) -> tuple[int, int]:
    """Explicit `canvas`, else the first video's shape, else the first photo's orientation, else portrait."""
    value = plan.get("canvas")
    if isinstance(value, str):
        return CANVAS_PRESETS[value]
    if isinstance(value, list):
        return int(value[0]) // 2 * 2, int(value[1]) // 2 * 2
    if first_video:
        return canvas_size(*first_video)
    if first_photo:
        w, h = first_photo
        return CANVAS_PRESETS["square" if abs(w - h) < 0.05 * max(w, h) else "portrait" if h > w else "landscape"]
    return CANVAS_PRESETS["portrait"]


def parse_capture_time(value: str | None, offset: str | None = None) -> datetime | None:
    """EXIF or QuickTime time string to a naive local datetime (for sorting and display)."""
    if not value:
        return None
    v = str(value).strip().replace("Z", "+00:00")
    dt = None
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S"):
        try:
            dt = datetime.strptime(v, fmt)
            break
        except ValueError:
            continue
    if dt is None:
        return None
    if dt.tzinfo is None and offset:
        m = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", offset.strip())
        if m:
            delta = timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))
            dt = dt.replace(tzinfo=timezone(delta if m.group(1) == "+" else -delta))
    if dt.tzinfo is not None:
        dt = dt.astimezone().replace(tzinfo=None)
    return dt


# ----------------------------------------------------------------------------- HDR -> SDR
def sdr_cache_path(src: Path, work: Path) -> Path:
    return work / f"edit_source_{file_key(src)}.mp4"


def tonemap_chain(filters: set[str]) -> str | None:
    if "zscale" in filters and "tonemap" in filters:
        return ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
    if "libplacebo" in filters:
        return "libplacebo=tonemapping=auto:colorspace=bt709:color_primaries=bt709:color_trc=bt709:format=yuv420p"
    return None


def ensure_sdr(src: Path, info: dict, work: Path) -> tuple[Path, str]:
    """Return (path to edit from, how it was made). SDR sources are used as-is."""
    if not info["hdr"]:
        return src, "already SDR"
    work.mkdir(parents=True, exist_ok=True)
    out = sdr_cache_path(src, work)
    if out.exists():
        return out, "cached SDR conversion"
    if platform.system() == "Darwin" and shutil.which("avconvert"):
        tmp = out.with_suffix(".mov")
        run(["avconvert", "-s", str(src), "-p", "Preset1920x1080", "-o", str(tmp), "--replace"])
        tmp.rename(out)
        return out, "macOS avconvert (AVFoundation tone mapping)"
    chain = tonemap_chain(ffmpeg_filters())
    if chain:
        run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", chain, "-c:v", "libx264", "-crf", "14",
             "-preset", "fast", "-c:a", "aac", "-b:a", "256k", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-colorspace", "bt709", str(out)])
        return out, "ffmpeg tone mapping"
    print("WARNING: HDR source but no tone mapper (avconvert, zscale or libplacebo); colours will look "
          "washed out. See references/troubleshooting.md.", file=sys.stderr)
    return src, "HDR, NOT converted"


# ----------------------------------------------------------------------------- analysis helpers
def parse_silences(stderr: str) -> list[tuple[float, float]]:
    starts = [float(m) for m in re.findall(r"silence_start:\s*(-?[\d.]+)", stderr)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*(-?[\d.]+)", stderr)]
    return [(round(max(s, 0.0), 2), round(e, 2)) for s, e in zip(starts, ends)]


def normalize_transcript(raw: dict) -> list[dict]:
    out = []
    for seg in raw.get("segments", []):
        text = (seg.get("text") or "").strip()
        if not text:
            continue
        words = [
            {"w": (w.get("word") or "").strip(), "start": round(float(w["start"]), 2), "end": round(float(w["end"]), 2)}
            for w in seg.get("words", []) or []
            if "start" in w and "end" in w
        ]
        out.append({"start": round(float(seg["start"]), 2), "end": round(float(seg["end"]), 2), "text": text, "words": words})
    return out


def transcriber_commands(wav: Path, outdir: Path, model: str | None, language: str | None) -> list[tuple[str, list[str]]]:
    lang = ["--language", language] if language else []
    mlx = [str(wav), "--model", model or "mlx-community/whisper-large-v3-turbo", "--word-timestamps", "True",
           "--output-format", "json", "--output-dir", str(outdir), *lang]
    oai = [str(wav), "--model", model or "turbo", "--word_timestamps", "True", "--output_format", "json",
           "--output_dir", str(outdir), *lang]
    cmds = []
    if shutil.which("mlx_whisper"):
        cmds.append(("mlx-whisper", ["mlx_whisper", *mlx]))
    if shutil.which("whisper"):
        cmds.append(("openai-whisper", ["whisper", *oai]))
    if shutil.which("uvx") and platform.system() == "Darwin" and platform.machine() == "arm64":
        cmds.append(("mlx-whisper via uvx", ["uvx", "--from", "mlx-whisper", "mlx_whisper", *mlx]))
    return cmds


def transcribe(src: Path, work: Path, backend: str, model: str | None, language: str | None) -> tuple[list[dict] | None, str]:
    if backend == "none":
        return None, "skipped"
    wav = work / "audio16k.wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(wav)])
    cmds = transcriber_commands(wav, work, model, language)
    if backend != "auto":
        cmds = [c for c in cmds if c[0].startswith(backend)]
    errors = []
    for name, cmd in cmds:
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=1800)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
            errors.append(f"{name}: {exc}")
            continue
        produced = work / f"{wav.stem}.json"
        if produced.exists():
            return normalize_transcript(json.loads(produced.read_text())), name
    hint = "; ".join(errors) if errors else "no Whisper backend found (see `doctor`)"
    return None, f"unavailable ({hint})"


# ----------------------------------------------------------------------------- image helpers (Pillow)
def pil():
    try:
        import PIL.Image
        import PIL.ImageDraw
        import PIL.ImageEnhance
        import PIL.ImageFilter
        import PIL.ImageFont
        import PIL.ImageOps
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise SystemExit("Pillow is required. Run this script with `uv run` (it declares Pillow inline) "
                         "or install Pillow for your Python.") from exc
    return PIL


def find_font(kind: str, override: str | None = None) -> tuple[str, int] | None:
    if override:
        return (override, 0) if Path(override).exists() else None
    for path, index in FONT_CANDIDATES[kind]:
        if Path(path).exists():
            return path, index
    if kind == "hand":
        return find_font("bold")
    return None


def load_font(spec: tuple[str, int] | None, size: int):
    P = pil()
    if spec:
        return P.ImageFont.truetype(spec[0], size, index=spec[1])
    return P.ImageFont.load_default(size)


_HEIF_OPENER: bool | None = None


def heif_opener() -> bool:
    global _HEIF_OPENER
    if _HEIF_OPENER is None:
        try:
            import pillow_heif  # type: ignore

            pillow_heif.register_heif_opener()
            _HEIF_OPENER = True
        except Exception:
            _HEIF_OPENER = False
    return _HEIF_OPENER


def heic_decoders() -> list[str]:
    names = []
    if heif_opener():
        names.append("pillow-heif")
    if platform.system() == "Darwin" and shutil.which("sips"):
        names.append("sips")
    for tool in ("heif-convert", "magick"):
        if shutil.which(tool):
            names.append(tool)
    if shutil.which("ffmpeg"):
        names.append("ffmpeg (no EXIF)")
    return names


def readable_image(path: Path, cache: Path) -> Path:
    """Path Pillow can open. HEIC/HEIF goes through pillow-heif, sips, heif-convert, magick or ffmpeg."""
    if path.suffix.lower() not in (".heic", ".heif") or heif_opener():
        return path
    cache.mkdir(parents=True, exist_ok=True)
    out = cache / f"photo_{file_key(path)}.jpg"
    if out.exists():
        return out
    attempts = []
    if platform.system() == "Darwin" and shutil.which("sips"):
        attempts.append(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "95", str(path), "--out", str(out)])
    if shutil.which("heif-convert"):
        attempts.append(["heif-convert", "-q", "95", str(path), str(out)])
    if shutil.which("magick"):
        attempts.append(["magick", str(path), "-quality", "95", str(out)])
    if shutil.which("ffmpeg"):
        attempts.append(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-frames:v", "1", "-q:v", "2", str(out)])
    for cmd in attempts:
        try:
            run(cmd)
            if out.exists():
                return out
        except RuntimeError:
            continue
    raise SystemExit(f"cannot decode {path.name}: install pillow-heif (`uv run --with pillow-heif ...`), libheif "
                     "(heif-convert) or ImageMagick. See references/troubleshooting.md.")


_PHOTOS: dict[str, object] = {}


def load_photo(path: Path, cache: Path, keep: bool = True, max_side: int = 3200):
    """Upright RGB image in sRGB (EXIF orientation applied, Display P3 and other profiles converted),
    at most max_side pixels on its long side."""
    key = str(path.resolve())
    if key in _PHOTOS:
        return _PHOTOS[key]
    P = pil()
    im = P.Image.open(readable_image(path, cache))
    im.draft("RGB", (max_side, max_side))
    im = P.ImageOps.exif_transpose(im)
    icc = im.info.get("icc_profile")
    im = im.convert("RGB")
    if icc:
        try:
            from PIL import ImageCms

            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                                           ImageCms.createProfile("sRGB"), outputMode="RGB")
        except Exception:
            pass
    im.thumbnail((max_side, max_side), P.Image.LANCZOS)
    if keep:
        _PHOTOS[key] = im
    return im


def photo_metadata(path: Path, cache: Path) -> dict:
    P = pil()
    info = {"width": None, "height": None, "created": None, "camera": None}
    try:
        im = P.Image.open(readable_image(path, cache))
        exif = im.getexif()
        w, h = im.size
        if exif.get(274) in (5, 6, 7, 8):
            w, h = h, w
        sub = exif.get_ifd(0x8769)
        when = parse_capture_time(sub.get(36867) or exif.get(306), sub.get(36881))
        info.update(width=w, height=h, created=when.isoformat(sep=" ") if when else None,
                    camera=" ".join(str(v).strip() for v in (exif.get(271), exif.get(272)) if v) or None)
    except Exception as exc:  # unreadable or exotic files are reported, not fatal
        info["error"] = str(exc)[:120]
    return info


def cover(P, im, w: int, h: int, focus=(0.5, 0.5)):
    """Scale to cover w x h and crop around focus (fractions of the image)."""
    iw, ih = im.size
    s = max(w / iw, h / ih)
    rw, rh = max(w, math.ceil(iw * s)), max(h, math.ceil(ih * s))
    big = im.resize((rw, rh), P.Image.LANCZOS)
    x0 = int(min(max(focus[0] * rw - w / 2, 0), rw - w))
    y0 = int(min(max(focus[1] * rh - h / 2, 0), rh - h))
    return big.crop((x0, y0, x0 + w, y0 + h))


def backdrop(P, im, w: int, h: int, u: float):
    """Blurred, darkened cover of the image: the background for letterboxed photos and cards."""
    small = cover(P, im, max(2, w // 4), max(2, h // 4))
    blurred = small.filter(P.ImageFilter.GaussianBlur(9 * u)).resize((w, h), P.Image.BICUBIC)
    return P.ImageEnhance.Brightness(blurred).enhance(0.5)


def extract_frames(src: Path, times: list[float] | None, fps: float | None, width: int, outdir: Path) -> list[tuple[float, Path]]:
    outdir.mkdir(parents=True, exist_ok=True)
    frames = []
    if times is not None:
        for i, t in enumerate(times):
            p = outdir / f"at_{i:03d}.png"
            run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t}", "-i", str(src), "-frames:v", "1",
                 "-vf", f"scale={width}:-2", str(p)])
            frames.append((t, p))
        return frames
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", f"fps={fps},scale={width}:-2", str(outdir / "f_%04d.png")])
    for i, p in enumerate(sorted(outdir.glob("f_*.png"))):
        frames.append((round(i / fps, 2), p))
    return frames


def draw_grid(P, im, labels: bool = True):
    d = P.ImageDraw.Draw(im, "RGBA")
    small = load_font(find_font("bold"), max(10, im.width // 30))
    for k in range(1, 10):
        x, y = im.width * k / 10, im.height * k / 10
        d.line([(x, 0), (x, im.height)], fill=(255, 40, 40, 140), width=1)
        d.line([(0, y), (im.width, y)], fill=(255, 40, 40, 140), width=1)
        if labels:
            d.text((x + 2, 2), f"{k / 10:.1f}", font=small, fill=(255, 255, 0, 255))
            d.text((2, y + 1), f"{k / 10:.1f}", font=small, fill=(255, 255, 0, 255))
    return im


def contact_sheet(frames: list[tuple[float, Path]], out: Path, cols: int, grid: bool = False) -> Path:
    P = pil()
    font = load_font(find_font("bold"), 14)
    thumbs = [(t, P.Image.open(p).convert("RGB")) for t, p in frames]
    tw, th = thumbs[0][1].size
    label_h, gap = 20, 3
    cols = max(1, min(cols, len(thumbs)))
    rows = math.ceil(len(thumbs) / cols)
    sheet = P.Image.new("RGB", (cols * (tw + gap) + gap, rows * (th + label_h + gap) + gap), (0, 0, 0))
    for i, (t, im) in enumerate(thumbs):
        if grid:
            draw_grid(P, im)
        x = gap + (i % cols) * (tw + gap)
        y = gap + (i // cols) * (th + label_h + gap)
        sheet.paste(im, (x, y))
        P.ImageDraw.Draw(sheet).text((x + 4, y + th + 2), f"{t:.1f}s", font=font, fill=(255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return out


# ----------------------------------------------------------------------------- plan model
def frac_or_px(value: float, dim: int) -> float:
    return value * dim if 0 <= value <= 1 else value


def seg_kind(seg: dict) -> str:
    return "photo" if "image" in seg else "color" if "color" in seg else "video"


def seg_seconds(seg: dict) -> float:
    kind = seg_kind(seg)
    if kind == "video":
        return (float(seg["out"]) - float(seg["in"])) / float(seg.get("speed", 1.0))
    return float(seg.get("seconds", PHOTO_SECONDS if kind == "photo" else COLOR_SECONDS))


def transition_spec(value) -> tuple[str, str | None, float] | None:
    """(name, xfade transition or None if unknown, seconds) for a segment's `transition` field."""
    if not value or value == "cut":
        return None
    name, secs = (value, None) if isinstance(value, str) else (value.get("type", ""), value.get("seconds"))
    xfade = name[6:] if name.startswith("xfade:") else TRANSITIONS.get(name)
    default = 0.25 if name in ("flash", "dip") else 0.4
    return name, xfade, float(secs if secs is not None else default)


def resolve_fit(fit: str, image_size: tuple[int, int], canvas: tuple[int, int]) -> str:
    """`auto` fills the frame when cropping keeps at least 72% of the photo's width or height (a 3:4 photo
    on a 9:16 canvas, a 4:3 photo on 16:9), otherwise letterboxes it over a blurred copy of itself."""
    if fit != "auto":
        return fit
    ia, ca = image_size[0] / image_size[1], canvas[0] / canvas[1]
    return "cover" if min(ia, ca) / max(ia, ca) >= 0.72 else "blur"


def square_box(size: tuple[int, int], center, side) -> tuple[int, int, int, int]:
    """Square crop inside an image: center and side as fractions (of the image / its short side) or pixels."""
    iw, ih = size
    short = min(iw, ih)
    s = min(short, side * short if 0 < side <= 1 else side)
    cx, cy = frac_or_px(float(center[0]), iw), frac_or_px(float(center[1]), ih)
    x0 = min(max(cx - s / 2, 0), iw - s)
    y0 = min(max(cy - s / 2, 0), ih - s)
    return int(x0), int(y0), int(x0 + s), int(y0 + s)


@dataclass
class Placed:
    id: str
    kind: str
    src_in: float
    src_out: float
    speed: float
    frames: int
    start_frame: int
    fps: int
    seg: dict
    trans: tuple | None = None
    trans_frames: int = 0

    @property
    def start(self) -> float:
        return self.start_frame / self.fps

    @property
    def zoom(self):
        return self.seg.get("zoom")

    @property
    def source(self):
        return self.seg.get("source")


class Timeline:
    """Places segments on the output timeline. A transition overlaps a segment with the one before it.
    With `beat` (seconds), photo and colour segments end on the beat grid."""

    def __init__(self, segments: list[dict], fps: int, beat: float | None = None):
        self.fps = fps
        self.segs: list[Placed] = []
        cursor = 0
        for i, seg in enumerate(segments):
            kind = seg_kind(seg)
            trans = transition_spec(seg.get("transition")) if i else None
            tf = round(trans[2] * fps) if trans and trans[1] else 0
            start = max(0, cursor - tf)
            if kind == "video":
                speed, a, b = float(seg.get("speed", 1.0)), float(seg["in"]), float(seg["out"])
                n = max(1, round((b - a) / speed * fps))
            else:
                speed, a = 1.0, 0.0
                n = max(1, round(seg_seconds(seg) * fps))
                if beat:
                    bf = beat * fps
                    snapped = round((start + n) / bf) * bf
                    while snapped - start < 0.75 * bf:
                        snapped += bf
                    n = max(1, round(snapped - start))
                b = n / fps
            self.segs.append(Placed(seg["id"], kind, a, b, speed, n, start, fps, seg, trans, tf))
            cursor = start + n
        self.body_frames = cursor
        self.by_id = {s.id: s for s in self.segs}

    def map(self, seg_id: str, src_t: float) -> float:
        s = self.by_id[seg_id]
        src_t = min(max(float(src_t), s.src_in), s.src_out)
        return s.start + (src_t - s.src_in) / s.speed

    def end(self, seg_id: str) -> float:
        s = self.by_id[seg_id]
        return (s.start_frame + s.frames) / self.fps

    def visible_start(self, seg_id: str) -> float:
        """When the segment is fully on screen: after its incoming transition."""
        s = self.by_id[seg_id]
        return (s.start_frame + s.trans_frames) / self.fps

    def visible_end(self, seg_id: str) -> float:
        """When the segment starts to leave: where the next segment's transition begins."""
        i = self.segs.index(self.by_id[seg_id])
        nxt = self.segs[i + 1] if i + 1 < len(self.segs) else None
        return nxt.start if nxt is not None and nxt.trans_frames else self.end(seg_id)

    @property
    def body_seconds(self) -> float:
        return self.body_frames / self.fps


def music_spec(plan: dict) -> dict | None:
    m = plan.get("music")
    if not m:
        return None
    spec = {"volume": 0.3, "duck": True, "fade_in": 0.5, "fade_out": 2.0, "start": 0.0, "beat_sync": False, **m}
    if m.get("builtin") or m.get("source") == "builtin":
        spec["builtin"] = True
        spec.setdefault("tempo", MUSIC_TEMPO)
    return spec


def plan_beat(plan: dict) -> float | None:
    m = music_spec(plan)
    if m and m.get("beat_sync") and m.get("tempo"):
        return 60.0 / float(m["tempo"])
    return None


def _num(value, lo, hi) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and lo <= value <= hi


def validate_plan(plan: dict, duration: float | None = None, durations: dict | None = None) -> list[str]:
    """Check a plan. `duration` is the main source's length; `durations` maps each video source as written
    in the plan (the top-level one included) to its length, for plans that cut from several clips."""
    errors: list[str] = []

    def length_of(source):
        return durations.get(source or plan.get("source")) if durations else duration

    segs = plan.get("segments")
    if not isinstance(segs, list) or not segs:
        return ["plan needs a non-empty 'segments' list"]
    canvas = plan.get("canvas")
    if canvas is not None and not (canvas in CANVAS_PRESETS or (
            isinstance(canvas, list) and len(canvas) == 2 and all(_num(v, 64, 4096) for v in canvas))):
        errors.append(f"canvas must be one of {tuple(CANVAS_PRESETS)} or [width, height]")
    ids: set[str] = set()
    for i, seg in enumerate(segs):
        where = f"segments[{i}]"
        sid = seg.get("id")
        if not isinstance(sid, str) or not sid:
            errors.append(f"{where}: needs a string 'id'")
        elif sid in ids:
            errors.append(f"{where}: duplicate id {sid!r}")
        else:
            ids.add(sid)
        kind = seg_kind(seg)
        if kind == "video":
            try:
                a, b = float(seg["in"]), float(seg["out"])
            except (KeyError, TypeError, ValueError):
                errors.append(f"{where}: needs 'in' and 'out' (source seconds), 'image', or 'color'")
                continue
            if b <= a:
                errors.append(f"{where}: 'out' must be after 'in'")
            if "source" in seg and (not isinstance(seg["source"], str) or not seg["source"]):
                errors.append(f"{where}: 'source' must be a file path")
            elif not seg.get("source") and not plan.get("source"):
                errors.append(f"{where}: video segment needs 'source' (or a top-level 'source')")
            limit = length_of(seg.get("source"))
            if a < 0 or (limit and b > limit + 0.05):
                errors.append(f"{where}: {a}-{b} is outside the source (0-{limit})")
            speed = float(seg.get("speed", 1.0))
            if not 0.5 <= speed <= 4:
                errors.append(f"{where}: speed {speed} outside 0.5-4")
            if "volume" in seg and not _num(seg["volume"], 0, 3):
                errors.append(f"{where}: volume must be 0-3")
            zoom = seg.get("zoom")
            if zoom is not None:
                if not isinstance(zoom.get("focus"), list) or len(zoom["focus"]) != 2:
                    errors.append(f"{where}: zoom needs 'focus': [x, y]")
                scales = [zoom.get(k) for k in ("scale", "from", "to") if k in zoom]
                if "scale" not in zoom and not ("from" in zoom and "to" in zoom):
                    errors.append(f"{where}: zoom needs 'scale', or 'from' and 'to'")
                if any(not _num(z, 1, 3) for z in scales):
                    errors.append(f"{where}: zoom factors must be between 1 and 3")
        else:
            if kind == "photo" and (not isinstance(seg["image"], str) or not seg["image"]):
                errors.append(f"{where}: 'image' must be a file path")
            if kind == "color" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", str(seg["color"])):
                errors.append(f"{where}: color must look like #RRGGBB")
            if "seconds" in seg and not _num(seg["seconds"], 0.3, 20):
                errors.append(f"{where}: seconds must be 0.3-20")
            if seg.get("fit", "auto") not in FIT_MODES:
                errors.append(f"{where}: fit must be one of {FIT_MODES}")
            zoom = seg.get("zoom")
            if zoom not in (None, False):
                if not isinstance(zoom, dict) or not all(_num(zoom.get(k, 1.0), 1, 3) for k in ("from", "to")):
                    errors.append(f"{where}: photo zoom needs 'from' and 'to' between 1 and 3 (or false)")
                for key in ("focus", "focus_to"):
                    f = zoom.get(key) if isinstance(zoom, dict) else None
                    if f is not None and not (isinstance(f, list) and len(f) == 2 and all(_num(v, 0, 1) for v in f)):
                        errors.append(f"{where}: zoom {key} must be [x, y] fractions of the photo")
            crop = seg.get("crop")
            if crop is not None and not (isinstance(crop, dict) and _num(crop.get("size", 0.9), 0.1, 100000)):
                errors.append(f"{where}: crop needs 'center' [x, y] and 'size'")
        if "transition" in seg:
            spec = transition_spec(seg["transition"])
            if i == 0 and spec:
                errors.append(f"{where}: the first segment cannot have a transition")
            elif spec and not spec[1]:
                errors.append(f"{where}: unknown transition {spec[0]!r}; use one of {tuple(TRANSITIONS)} or 'xfade:<name>'")
            elif spec:
                d = spec[2]
                try:
                    room = min(seg_seconds(seg), seg_seconds(segs[i - 1])) - 0.1
                except (KeyError, TypeError, ValueError):
                    room = d
                if not 0.1 <= d <= 1.5 or d > room:
                    errors.append(f"{where}: transition of {d}s must be 0.1-1.5s and shorter than both segments")
    seg_by_id = {s.get("id"): s for s in segs}
    for i, cap in enumerate(plan.get("captions", [])):
        where = f"captions[{i}]"
        if cap.get("style") not in CAPTION_STYLES:
            errors.append(f"{where}: style must be one of {CAPTION_STYLES}")
        if not str(cap.get("text", "")).strip():
            errors.append(f"{where}: empty text")
        seg = seg_by_id.get(cap.get("seg"))
        if seg is None:
            errors.append(f"{where}: unknown seg {cap.get('seg')!r}")
            continue
        try:
            lo, hi = (float(seg["in"]), float(seg["out"])) if seg_kind(seg) == "video" else (0.0, seg_seconds(seg))
        except (KeyError, TypeError, ValueError):
            continue
        for key in ("from", "to"):
            if key in cap and not lo - 0.05 <= float(cap[key]) <= hi + 0.6:
                errors.append(f"{where}: '{key}' {cap[key]} is a source time outside segment {seg['id']!r}")
        if "until_seg" in cap and cap["until_seg"] not in seg_by_id:
            errors.append(f"{where}: unknown until_seg {cap['until_seg']!r}")
    for i, fx in enumerate(plan.get("sfx", [])):
        where = f"sfx[{i}]"
        sound = str(fx.get("sound", ""))
        if sound not in BUILTIN_SOUNDS and not sound.startswith("file:"):
            errors.append(f"{where}: sound must be one of {BUILTIN_SOUNDS} or 'file:<path>'")
        refs = [fx.get(k) for k in ("before", "at_start", "seg") if k in fx]
        if not refs and "end_card" not in fx:
            errors.append(f"{where}: needs one of before / at_start / seg+from / end_card")
        for ref in refs:
            if ref not in seg_by_id:
                errors.append(f"{where}: unknown segment {ref!r}")
    card = plan.get("end_card")
    if card:
        if "still" not in card and "image" not in card:
            errors.append("end_card: needs 'still' (source seconds of a video frame) or 'image'")
        elif "still" in card:
            limit = length_of(card.get("source"))
            if not (card.get("source") or plan.get("source")):
                errors.append("end_card: 'still' needs 'source' (or a top-level 'source')")
            elif limit and not 0 <= float(card["still"]) <= limit:
                errors.append("end_card: 'still' is outside the source")
        if not 1 <= float(card.get("seconds", 3.2)) <= 8:
            errors.append("end_card: seconds must be 1-8")
    m = plan.get("music")
    if m:
        builtin = m.get("builtin") or m.get("source") == "builtin"
        if not builtin and not m.get("file"):
            errors.append("music: needs 'builtin': true or 'file': <path>")
        if "volume" in m and not _num(m["volume"], 0, 1.5):
            errors.append("music: volume must be 0-1.5")
        if "tempo" in m and not _num(m["tempo"], 60, 200):
            errors.append("music: tempo must be 60-200 BPM")
        if m.get("beat_sync") and not builtin and "tempo" not in m:
            errors.append("music: beat_sync with a file needs its 'tempo'")
    return errors


def caption_windows(plan: dict, tl: Timeline) -> list[dict]:
    out = []
    for cap in plan.get("captions", []):
        seg = tl.by_id[cap["seg"]]
        t0 = tl.map(seg.id, cap["from"]) if "from" in cap else tl.visible_start(seg.id)
        if "until_seg" in cap:
            t1 = tl.visible_end(cap["until_seg"])
        elif "to" in cap:
            t1 = tl.map(seg.id, cap["to"]) + (LINE_HOLD if cap["style"] == "line" else 0)
            if tl.visible_end(seg.id) < tl.end(seg.id):
                t1 = min(t1, tl.visible_end(seg.id))
        else:
            t1 = tl.visible_end(seg.id)
        if "seconds" in cap:
            t1 = t0 + float(cap["seconds"])
        out.append({**cap, "t0": round(t0, 3), "t1": round(max(t1, t0 + 2 / tl.fps), 3)})
    return out


def sfx_events(plan: dict, tl: Timeline, windows: list[dict]) -> list[dict]:
    events = []
    anchored = set()
    for fx in plan.get("sfx", []):
        if "before" in fx:
            t = tl.by_id[fx["before"]].start - (WHOOSH_LEAD if fx["sound"] == "whoosh" else 0)
            anchored.add(fx["before"])
        elif "at_start" in fx:
            t = tl.by_id[fx["at_start"]].start
            anchored.add(fx["at_start"])
        elif "seg" in fx:
            t = tl.map(fx["seg"], fx.get("from", tl.by_id[fx["seg"]].src_in))
        else:
            t = tl.body_seconds + float(fx.get("end_card", 0))
        t += float(fx.get("offset", 0))
        events.append({"sound": fx["sound"], "t": round(max(0.0, t), 3),
                       "volume": float(fx.get("volume", SOUND_VOLUME.get(fx["sound"], 0.6)))})
    if plan.get("auto_pop", True):
        for w in windows:
            if w["style"] in ("pop", "title"):
                events.append({"sound": "pop", "t": w["t0"], "volume": SOUND_VOLUME["pop"]})
    if plan.get("auto_transition_sfx", True):
        for s in tl.segs:
            sound = TRANSITION_SFX.get(s.trans[0]) if s.trans and s.trans[1] else None
            if not sound or s.id in anchored:
                continue
            d = s.trans_frames / tl.fps
            t = s.start + d / 2 - WHOOSH_LEAD if sound == "whoosh" else s.start + d * 0.3
            events.append({"sound": sound, "t": round(max(0.0, t), 3), "volume": 0.45 if sound == "shutter" else 0.5})
    card = plan.get("end_card")
    if card and card.get("flash", True) and plan.get("auto_end_sfx", True):
        events.append({"sound": "shutter", "t": round(tl.body_seconds, 3), "volume": SOUND_VOLUME["shutter"]})
        events.append({"sound": "chime", "t": round(tl.body_seconds + 0.3, 3), "volume": SOUND_VOLUME["chime"]})
    return sorted(events, key=lambda e: e["t"])


def crop_box(z: float, fx: float, fy: float, w: int, h: int) -> tuple[int, int, int, int]:
    cw, ch = int(round(w / z / 2)) * 2, int(round(h / z / 2)) * 2
    x0 = int(min(max(fx - cw / 2, 0), w - cw))
    y0 = int(min(max(fy - ch * 0.40, 0), h - ch))
    return cw, ch, x0, y0


def look_filter(look: dict | None) -> str | None:
    if look is None:
        return None
    merged = {**DEFAULT_LOOK, **look}
    return f"eq=contrast={merged['contrast']}:saturation={merged['saturation']}:gamma={merged['gamma']}"


def segment_filtergraph(seg: Placed, canvas: tuple[int, int], fps: int, look: str | None, has_audio: bool) -> str:
    w, h = canvas
    vf = [f"trim=start={seg.src_in}:end={seg.src_out}", f"setpts=(PTS-STARTPTS)/{seg.speed}", f"fps={fps}",
          f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos", f"crop={w}:{h}"]
    zoom = seg.zoom
    if zoom:
        fx, fy = frac_or_px(float(zoom["focus"][0]), w), frac_or_px(float(zoom["focus"][1]), h)
        if "scale" in zoom:
            cw, ch, x0, y0 = crop_box(float(zoom["scale"]), fx, fy, w, h)
            vf += [f"crop={cw}:{ch}:{x0}:{y0}", f"scale={w}:{h}:flags=lanczos", "unsharp=5:5:0.45"]
        else:
            z0, z1 = float(zoom["from"]), float(zoom["to"])
            vf += [f"scale={w * 2}:{h * 2}:flags=lanczos",
                   f"zoompan=z='{z0}+({z1}-{z0})*on/{max(seg.frames - 1, 1)}'"
                   f":x='max(0,min(iw-iw/zoom,{fx * 2}-iw/zoom/2))'"
                   f":y='max(0,min(ih-ih/zoom,{fy * 2}-ih/zoom*0.40))':d=1:s={w}x{h}:fps={fps}",
                   "unsharp=5:5:0.45"]
    if look:
        vf.append(look)
    vf += ["tpad=stop_mode=clone:stop_duration=0.3", "setsar=1", "format=yuv420p"]
    dur = seg.frames / fps
    if has_audio:
        af = [f"atrim=start={seg.src_in}:end={seg.src_out}", "asetpts=PTS-STARTPTS"]
        if seg.speed != 1.0:
            af.append(f"atempo={seg.speed}")
        volume = float(seg.seg.get("volume", 1.0))
        if volume != 1.0:
            af.append(f"volume={volume}")
        a_in = "[0:a]"
    else:
        af, a_in = [], "[1:a]"
    af += ["aresample=48000", "aformat=sample_fmts=s16:channel_layouts=stereo", "apad", f"atrim=end={dur:.6f}",
           "afade=t=in:d=0.012", f"afade=t=out:st={max(dur - 0.015, 0):.6f}:d=0.015"]
    return f"[0:v]{','.join(vf)}[v];{a_in}{','.join(af)}[a]"


def join_chains(segs: list[Placed], fps: int, end_card: bool) -> tuple[list[str], str, str]:
    """Filter chains joining the rendered segment files (inputs 0..n-1, end card last) into one stream.
    Hard cuts use concat; transitions use xfade for video and acrossfade for audio."""
    n = len(segs) + (1 if end_card else 0)
    has_trans = any(s.trans_frames for s in segs)
    if not has_trans:
        return ["".join(f"[{k}:v][{k}:a]" for k in range(n)) + f"concat=n={n}:v=1:a=1[bv][ba]"], "bv", "ba"
    chains = [f"[{k}:v]settb=AVTB,setpts=PTS-STARTPTS[v{k}];[{k}:a]asetpts=PTS-STARTPTS[a{k}]" for k in range(n)]
    v, a = "v0", "a0"
    for k in range(1, n):
        s = segs[k] if k < len(segs) else None
        if s is not None and s.trans_frames:
            d, off = s.trans_frames / fps, s.start_frame / fps
            chains.append(f"[{v}][v{k}]xfade=transition={s.trans[1]}:duration={d:.6f}:offset={off:.6f}[vx{k}]")
            chains.append(f"[{a}][a{k}]acrossfade=d={d:.6f}:c1=tri:c2=tri[ax{k}]")
        else:
            chains.append(f"[{v}][v{k}]concat=n=2:v=1:a=0[vx{k}]")
            chains.append(f"[{a}][a{k}]concat=n=2:v=0:a=1[ax{k}]")
        v, a = f"vx{k}", f"ax{k}"
    return chains, v, a


SOUND_RECIPES = {
    "whoosh": ("anoisesrc=d=0.45:c=pink:a=0.9:r=48000",
               "highpass=f=350,lowpass=f=5000,afade=t=in:d=0.28:curve=exp,afade=t=out:st=0.28:d=0.17"),
    "pop": ("aevalsrc='0.9*sin(2*PI*t*(1300-4200*t))*exp(-26*t)':d=0.14:s=48000", "highpass=f=200"),
    "shutter": ("aevalsrc='(random(0)*2-1)*(exp(-180*t)+0.9*gte(t,0.085)*exp(-140*(t-0.085)))':d=0.25:s=48000",
                "highpass=f=1800,lowpass=f=9000"),
    "chime": ("aevalsrc='0.22*(sin(2*PI*1046.5*t)*exp(-3.5*t)+gte(t,0.09)*sin(2*PI*1318.5*t)*exp(-3.5*(t-0.09))"
              "+gte(t,0.18)*sin(2*PI*1568*t)*exp(-3.5*(t-0.18))+gte(t,0.27)*sin(2*PI*2093*t)*exp(-2.6*(t-0.27)))'"
              ":d=1.6:s=48000", "afade=t=out:st=1.3:d=0.3"),
}


# ----------------------------------------------------------------------------- built-in music bed
CHORDS = {"maj": (0, 4, 7, 12), "min": (0, 3, 7, 12)}
PROGRESSION = [(60, "maj"), (67, "maj"), (69, "min"), (65, "maj"), (60, "maj"), (67, "maj"), (65, "maj"), (67, "maj")]
ARPEGGIO = (0, 2, 1, 2, 3, 2, 1, 2)


def midi_hz(note: int) -> float:
    return 440.0 * 2 ** ((note - 69) / 12)


def music_notes(tempo: float = MUSIC_TEMPO, bars: int = 8) -> list[tuple[float, str, int, float, float]]:
    """Score for the built-in bed: (time, voice, midi note, left gain, right gain). I-V-vi-IV in C, 4/4."""
    beat = 60.0 / tempo
    notes = []
    for bar in range(bars):
        root, quality = PROGRESSION[bar % len(PROGRESSION)]
        tones = CHORDS[quality]
        t0 = bar * 4 * beat
        for k, idx in enumerate(ARPEGGIO):
            left = 0.8 if k % 2 == 0 else 0.55
            notes.append((t0 + k * beat / 2, "pluck", root + 12 + tones[idx], left, 1.35 - left))
        notes.append((t0, "bass", root - 24, 0.7, 0.7))
        notes.append((t0 + 2 * beat, "bass", root - 24 + (7 if bar % 2 else 0), 0.7, 0.7))
        notes.append((t0, "bell", root + 24 + tones[1], 0.5, 0.6))
        for b in range(4):
            notes.append((t0 + b * beat, "kick" if b % 2 == 0 else "clap", 0, 0.7, 0.7))
            notes.append((t0 + b * beat + beat / 2, "shaker", 0, 0.45, 0.75))
    return sorted(notes)


def voice_wave(voice: str, note: int, rate: int, rng: random.Random) -> list[float]:
    f = midi_hz(note) if note else 0.0
    two_pi = 2 * math.pi
    out = []
    if voice == "pluck":
        for i in range(int(0.9 * rate)):
            t = i / rate
            env = min(1.0, t / 0.004) * math.exp(-4.2 * t)
            out.append(0.2 * env * (math.sin(two_pi * f * t) + 0.32 * math.exp(-5 * t) * math.sin(2 * two_pi * f * t)
                                    + 0.1 * math.exp(-9 * t) * math.sin(3 * two_pi * f * t)))
    elif voice == "bass":
        for i in range(int(1.0 * rate)):
            t = i / rate
            env = min(1.0, t / 0.01) * math.exp(-2.6 * t)
            out.append(0.3 * env * (math.sin(two_pi * f * t) + 0.25 * math.sin(2 * two_pi * f * t)))
    elif voice == "bell":
        for i in range(int(1.6 * rate)):
            t = i / rate
            env = min(1.0, t / 0.003) * math.exp(-2.5 * t)
            out.append(0.06 * env * (math.sin(two_pi * f * t) + 0.35 * math.sin(two_pi * 2.76 * f * t)))
    elif voice == "kick":
        phase = 0.0
        for i in range(int(0.32 * rate)):
            t = i / rate
            phase += two_pi * (48 + 110 * math.exp(-28 * t)) / rate
            out.append(0.45 * math.exp(-8 * t) * math.sin(phase))
    elif voice in ("clap", "shaker"):
        dur, decay, amp = (0.22, 22, 0.13) if voice == "clap" else (0.08, 70, 0.05)
        prev = 0.0
        for i in range(int(dur * rate)):
            t = i / rate
            x = rng.uniform(-1, 1)
            out.append(amp * math.exp(-decay * t) * (x - prev))
            prev = x
    return out


def synth_music_loop(path: Path, tempo: float = MUSIC_TEMPO, bars: int = 8, rate: int = 32000, seed: int = 3) -> Path:
    """Write a seamless, royalty-free music-box loop (pluck arpeggio, bass, light drums) as 16-bit stereo WAV."""
    rng = random.Random(seed)
    n = int(round(bars * 4 * 60.0 / tempo * rate))
    left, right = [0.0] * n, [0.0] * n
    cache: dict[tuple[str, int], list[float]] = {}
    for t, voice, note, gl, gr in music_notes(tempo, bars):
        key = (voice, note)
        wav = cache.get(key) if voice not in ("clap", "shaker") else None
        if wav is None:
            wav = voice_wave(voice, note, rate, rng)
            if voice not in ("clap", "shaker"):
                cache[key] = wav
        start = int(t * rate)
        for j, v in enumerate(wav):
            k = (start + j) % n  # tails wrap so the loop repeats seamlessly
            left[k] += v * gl
            right[k] += v * gr
    peak = max(max(map(abs, left)), max(map(abs, right)), 1e-9)
    g = 0.85 / peak
    frames = bytearray()
    for lv, rv in zip(left, right):
        frames += struct.pack("<hh", int(lv * g * 32767), int(rv * g * 32767))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return path


# ----------------------------------------------------------------------------- rendering
def ease_out_back(x: float, s: float = 1.70158) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


def ease_out_cubic(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def smoothstep(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def hex_rgba(value: str, alpha: int = 255) -> tuple[int, int, int, int]:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), alpha)


class Painter:
    def __init__(self, canvas: tuple[int, int], plan: dict):
        self.P = pil()
        self.w, self.h = canvas
        self.u = min(canvas) / 1080
        fonts = plan.get("fonts", {})
        self.bold = find_font("bold", fonts.get("bold"))
        self.hand = find_font("hand", fonts.get("hand"))
        pal = plan.get("palette", {})
        self.accent = hex_rgba(pal.get("accent", "#FFD43B"))
        self.outline = hex_rgba(pal.get("outline", "#3A1F0B"))

    def text(self, text, size, fill, stroke, stroke_fill, max_w=None, shadow=True, font=None, absolute=False):
        """Render text to an RGBA image. Sizes are for a 1080px short side unless absolute=True."""
        P = self.P
        k = 1.0 if absolute else self.u
        fnt = load_font(font or self.bold, max(8, int(size * k)))
        stroke = int(stroke * k)
        lines = [text]
        if max_w:
            lines, cur = [], ""
            for word in text.split():
                cand = (cur + " " + word).strip()
                if not cur or fnt.getlength(cand) + 2 * stroke <= max_w:
                    cur = cand
                else:
                    lines.append(cur)
                    cur = word
            lines.append(cur)
        txt = "\n".join(lines)
        probe = P.ImageDraw.Draw(P.Image.new("RGBA", (8, 8)))
        bb = probe.multiline_textbbox((0, 0), txt, font=fnt, stroke_width=stroke, align="center", spacing=8)
        bb = (math.floor(bb[0]), math.floor(bb[1]), math.ceil(bb[2]), math.ceil(bb[3]))
        pad = 30
        im = P.Image.new("RGBA", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
        P.ImageDraw.Draw(im).multiline_text((pad - bb[0], pad - bb[1]), txt, font=fnt, fill=fill,
                                            stroke_width=stroke, stroke_fill=stroke_fill, align="center", spacing=8)
        if not shadow:
            return im
        alpha = im.getchannel("A").filter(P.ImageFilter.GaussianBlur(7)).point(lambda v: int(v * 0.45))
        sh = P.Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(alpha)
        base = P.Image.new("RGBA", (im.width + 12, im.height + 14), (0, 0, 0, 0))
        base.alpha_composite(sh, (12, 14))
        base.alpha_composite(im, (0, 0))
        return base

    def label(self, text):
        P = self.P
        fnt = load_font(self.bold, max(8, int(58 * self.u)))
        bb = [math.floor(v) for v in fnt.getbbox(text)]
        tw, th = math.ceil(fnt.getlength(text)), bb[3] - bb[1]
        padx, pady = int(34 * self.u), int(22 * self.u)
        im = P.Image.new("RGBA", (tw + 2 * padx, th + 2 * pady), (0, 0, 0, 0))
        d = P.ImageDraw.Draw(im)
        d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=im.height // 2, fill=(0, 0, 0, 120))
        d.text((padx, pady - bb[1]), text, font=fnt, fill=(255, 255, 255, 255))
        return im

    def styled(self, cap):
        style, text = cap["style"], cap["text"]
        if style == "line":
            return self.text(text, 86, (255, 255, 255, 255), 10, (0, 0, 0, 255), max_w=int(self.w * 0.86))
        if style == "label":
            return self.label(text)
        size = 150 if style == "title" else 172
        return self.text(text, size, self.accent, 14, self.outline, max_w=int(self.w * 0.92))

    def default_at(self, style):
        return {"line": (0.5, 0.79), "label": (0.5, 0.13), "title": (0.5, 0.22), "pop": (0.5, 0.36)}[style]


def comp(canvas, im, x, y):
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.width, x + im.width), min(canvas.height, y + im.height)
    if x1 > x0 and y1 > y0:
        canvas.alpha_composite(im.crop((x0 - x, y0 - y, x1 - x, y1 - y)), (x0, y0))


def place(P, canvas, im, cx, cy, scale=1.0, rot=0.0, alpha=1.0):
    if scale <= 0.02 or alpha <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), P.Image.BICUBIC)
    if abs(rot) > 0.05:
        im = im.rotate(rot, resample=P.Image.BICUBIC, expand=True)
    if alpha < 0.999:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    comp(canvas, im, int(cx - im.width / 2), int(cy - im.height / 2))


class Polaroid:
    """An instant-photo card: square photo, wide bottom margin, optional handwritten caption."""

    def __init__(self, painter: Painter, photo, side: int, caption: str | None):
        P = self.P = painter.P
        self.side, self.m = side, int(side * 0.053)
        self.w, self.h = side + 2 * self.m, int(side * 1.39)
        self.photo = photo.resize((side, side), P.Image.LANCZOS).convert("RGBA")
        self.blank = P.Image.new("RGBA", (side, side), (236, 232, 222, 255))
        self.base = P.Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        P.ImageDraw.Draw(self.base).rounded_rectangle((0, 0, self.w - 1, self.h - 1), radius=12, fill=(250, 248, 242, 255))
        self.cap = painter.text(caption, 74 * side / 760, (52, 46, 40, 255), 0, None, max_w=self.w - 2 * self.m,
                                shadow=False, font=painter.hand, absolute=True) if caption else None
        shadow = P.Image.new("RGBA", (self.w + 120, self.h + 120), (0, 0, 0, 0))
        P.ImageDraw.Draw(shadow).rounded_rectangle((60, 60, 60 + self.w, 60 + self.h), radius=16, fill=(0, 0, 0, 150))
        self.shadow = shadow.filter(P.ImageFilter.GaussianBlur(22))
        self._static = None

    def render(self, develop: float = 1.0, cap_alpha: float = 1.0):
        if develop >= 1 and cap_alpha >= 1 and self._static is not None:
            return self._static
        c = self.base.copy()
        ph = self.photo if develop >= 1 else self.P.Image.blend(self.blank, self.photo, 0.1 + 0.9 * max(0.0, develop))
        c.alpha_composite(ph, (self.m, self.m))
        if self.cap is not None and cap_alpha > 0:
            ci = self.cap
            if cap_alpha < 1:
                ci = ci.copy()
                ci.putalpha(ci.getchannel("A").point(lambda v: int(v * cap_alpha)))
            comp(c, ci, (self.w - ci.width) // 2, self.m + self.side + (self.h - self.m - self.side - ci.height) // 2)
        if develop >= 1 and cap_alpha >= 1:
            self._static = c
        return c


def encode_frames(frames, n: int, canvas: tuple[int, int], fps: int, out: Path) -> Path:
    """Pipe RGB frames into a segment file with silent audio, converting with BT.709 like the video segments."""
    w, h = canvas
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps),
           "-i", "-", "-f", "lavfi", "-t", f"{n / fps:.6f}", "-i", "anullsrc=r=48000:cl=stereo",
           "-map", "0:v", "-map", "1:a", "-frames:v", str(n),
           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1",
           "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-c:a", "pcm_s16le", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for frame in frames:
            proc.stdin.write(frame.convert("RGB").tobytes())
    except BrokenPipeError:
        pass
    proc.stdin.close()
    err = proc.stderr.read().decode(errors="replace")
    if proc.wait() != 0:
        raise RuntimeError(f"frame encode failed for {out.name}:\n{err[-800:]}")
    return out


def photo_frames(seg: Placed, im, canvas, painter: Painter, fit: str):
    """Ken Burns frames for a photo: `cover` fills the frame, `blur` letterboxes it over a blurred copy."""
    P = painter.P
    W, H = canvas
    zoom = seg.seg.get("zoom", KEN_BURNS)
    if zoom is False:
        zoom = {"from": 1.0, "to": 1.0}
    z0, z1 = float(zoom.get("from", 1.0)), float(zoom.get("to", zoom.get("from", 1.0)))
    f0 = zoom.get("focus", [0.5, 0.45])
    f1 = zoom.get("focus_to", f0)
    zmax = max(z0, z1, 1.0)
    CW, CH = round(W * zmax), round(H * zmax)
    iw, ih = im.size
    if fit == "cover":
        s = max(CW / iw, CH / ih)
        comp_im = im.resize((max(CW, math.ceil(iw * s)), max(CH, math.ceil(ih * s))), P.Image.LANCZOS)
        ox, oy, pw, ph = 0, 0, comp_im.width, comp_im.height
    else:
        comp_im = backdrop(P, im, CW, CH, painter.u * zmax).convert("RGBA")
        s = min(CW * 0.92 / iw, CH * 0.78 / ih)
        pw, ph = round(iw * s), round(ih * s)
        fg = im.resize((pw, ph), P.Image.LANCZOS).convert("RGBA")
        mask = P.Image.new("L", (pw, ph), 0)
        P.ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw - 1, ph - 1), radius=int(18 * painter.u * zmax), fill=255)
        fg.putalpha(mask)
        ox, oy = (CW - pw) // 2, int(CH * 0.47 - ph / 2)
        sh = P.Image.new("RGBA", (pw + 120, ph + 120), (0, 0, 0, 0))
        P.ImageDraw.Draw(sh).rounded_rectangle((60, 60, 60 + pw, 60 + ph), radius=24, fill=(0, 0, 0, 140))
        comp(comp_im, sh.filter(P.ImageFilter.GaussianBlur(20)), ox - 60 + 10, oy - 60 + 16)
        comp(comp_im, fg, ox, oy)
        comp_im = comp_im.convert("RGB")
    n = seg.frames
    for i in range(n):
        u = i / max(n - 1, 1)
        z = z0 + (z1 - z0) * u
        e = smoothstep(u)
        fx = ox + (f0[0] + (f1[0] - f0[0]) * e) * pw
        fy = oy + (f0[1] + (f1[1] - f0[1]) * e) * ph
        ww, wh = W * zmax / z, H * zmax / z
        x0 = min(max(fx - ww / 2, 0), comp_im.width - ww)
        y0 = min(max(fy - wh / 2, 0), comp_im.height - wh)
        yield comp_im.resize((W, H), P.Image.BICUBIC, box=(x0, y0, x0 + ww, y0 + wh))


def polaroid_frames(seg: Placed, im, canvas, painter: Painter, pile: dict, index: int):
    """A photo printed as an instant-photo card that drops onto the pile of earlier cards."""
    P = painter.P
    W, H = canvas
    s = seg.seg
    crop = s.get("crop", {})
    photo = im.crop(square_box(im.size, crop.get("center", [0.5, 0.45]), crop.get("size", 0.9)))
    side = int(min(0.66 * W, 0.5 * H))
    card = Polaroid(painter, photo, side, s.get("card_caption"))
    tilt = float(s.get("tilt", POLAROID_TILTS[index % len(POLAROID_TILTS)]))
    if pile.get("bg") is None or not s.get("pile", True):
        pile["bg"] = backdrop(P, im, W, H, painter.u).convert("RGBA")
        pile["cards"] = []
    rng = random.Random(index * 7 + 1)
    cx = W / 2 + (rng.uniform(-0.05, 0.05) * W if pile["cards"] else 0)
    cy = H * 0.46 + (rng.uniform(-0.03, 0.03) * H if pile["cards"] else 0)
    base = pile["bg"].copy()
    for c_im, c_sh, x, y, sc, rot in pile["cards"][-6:]:
        place(P, base, c_sh, x + 14, y + 22, sc, rot)
        place(P, base, c_im, x, y, sc, rot)
    zoom = s.get("zoom") or {}
    d0, d1 = (1.0, 1.04) if zoom in ({}, None) else (float(zoom.get("from", 1.0)), float(zoom.get("to", 1.0)))
    face = card.render()
    n = seg.frames
    sc = d1
    for i in range(n):
        t = i / seg.fps
        k = ease_out_back((t - 0.02) / 0.45, 1.3)
        drift = d0 + (d1 - d0) * (i / max(n - 1, 1))
        sc = (1.3 - 0.3 * k) * drift
        rot = tilt + 9 * (1 - k)
        frame = base.copy()
        place(P, frame, card.shadow, cx + 14, cy + 22, sc, rot, min(1.0, t / 0.15))
        place(P, frame, face, cx, cy, sc, rot)
        yield frame
    pile["cards"].append((face, card.shadow, cx, cy, sc, tilt))


def color_frames(seg: Placed, canvas, painter: Painter):
    P = painter.P
    W, H = canvas
    top = hex_rgba(seg.seg["color"])[:3]
    bottom = tuple(int(c * 0.78) for c in top)
    grad = P.Image.linear_gradient("L").resize((W, H))
    frame = P.Image.composite(P.Image.new("RGB", (W, H), bottom), P.Image.new("RGB", (W, H), top), grad)
    for _ in range(seg.frames):
        yield frame


def render_overlay(windows, painter: Painter, total_frames: int, fps: int, outdir: Path):
    P = painter.P
    shutil.rmtree(outdir, ignore_errors=True)
    outdir.mkdir(parents=True)
    items = []
    for cap in windows:
        ax, ay = cap.get("at", painter.default_at(cap["style"]))
        items.append((cap["t0"], cap["t1"], cap["style"], painter.styled(cap),
                      frac_or_px(float(ax), painter.w), frac_or_px(float(ay), painter.h), float(cap.get("tilt", 0))))
    blank = outdir / "blank.png"
    P.Image.new("RGBA", (painter.w, painter.h), (0, 0, 0, 0)).save(blank, compress_level=1)
    for fi in range(total_frames):
        t = fi / fps
        live = [it for it in items if it[0] <= t < it[1]]
        path = outdir / f"{fi:05d}.png"
        if not live:
            try:
                os.link(blank, path)
            except OSError:
                shutil.copyfile(blank, path)
            continue
        canvas = P.Image.new("RGBA", (painter.w, painter.h), (0, 0, 0, 0))
        for t0, t1, style, im, cx, cy, rot in live:
            u, dur = t - t0, t1 - t0
            fade = 1.0 if u < dur - 0.12 else max(0.0, (dur - u) / 0.12)
            if style in ("pop", "title"):
                sc = 0.2 + 0.8 * ease_out_back(u / 0.24, 2.4)
                place(P, canvas, im, cx, cy, sc, rot + 3.0 * math.sin(u * 14) * math.exp(-u * 3), fade)
            elif style == "line":
                place(P, canvas, im, cx, cy, 0.86 + 0.14 * ease_out_back(u / 0.14), rot, min(1.0, u / 0.06) * fade)
            else:
                place(P, canvas, im, cx - painter.w * 0.65 * (1 - ease_out_cubic(u / 0.3)), cy, 1.0, rot, fade)
        canvas.save(path, compress_level=1)


def end_card_frames(card: dict, still, painter: Painter, fps: int):
    P = painter.P
    w, h = painter.w, painter.h
    bg = backdrop(P, still, w, h, painter.u).convert("RGBA")
    photo = still.crop(square_box(still.size, card.get("center", [0.5, 0.45]), card.get("size", 0.9)))
    pol = Polaroid(painter, photo, int(min(0.70 * w, 0.55 * h)), card.get("caption"))
    rng = random.Random(7)
    colors = [(255, 212, 59), (77, 171, 247), (255, 107, 107), (105, 219, 124), (177, 151, 252), (255, 255, 255)]
    confetti = [dict(x=rng.uniform(-40, w + 40), y=rng.uniform(-1.4 * h, -40), v=rng.uniform(13, 24) * h / 1920,
                     amp=rng.uniform(10, 40), ph=rng.uniform(0, 6.28), fr=rng.uniform(2, 5), a0=rng.uniform(0, 360),
                     spin=rng.uniform(-400, 400), sw=rng.uniform(12, 20) * painter.u, sh=rng.uniform(22, 34) * painter.u,
                     c=rng.choice(colors)) for _ in range(110)] if card.get("confetti", True) else []
    white = P.Image.new("RGBA", (w, h), (255, 255, 255, 255))
    ccx, ccy = w / 2, h * 0.47
    for i in range(round(float(card.get("seconds", 3.2)) * fps)):
        t = i / fps
        frame = bg.copy()
        c = pol.render(ease_out_cubic((t - 0.25) / 1.2), ease_out_cubic((t - 0.9) / 0.4))
        k = ease_out_back((t - 0.04) / 0.5, 1.3)
        sc, rot = 1.35 - 0.35 * k, 10 - 14 * k
        if t >= 0.04:
            place(P, frame, pol.shadow, ccx + 14, ccy + 22, sc, rot, min(1.0, (t - 0.04) / 0.2))
            place(P, frame, c, ccx, ccy, sc, rot)
        tc = t - 0.35
        if tc > 0 and confetti:
            d = P.ImageDraw.Draw(frame)
            for q in confetti:
                y = q["y"] + q["v"] * tc * fps
                if -60 < y < h + 60:
                    x = q["x"] + q["amp"] * math.sin(q["ph"] + tc * q["fr"])
                    ang = math.radians(q["a0"] + q["spin"] * tc)
                    hw, hh = q["sw"] / 2, q["sh"] / 2 * abs(math.cos(ang * 1.7)) + 3
                    ca, sa = math.cos(ang), math.sin(ang)
                    d.polygon([(x + px * ca - py * sa, y + px * sa + py * ca)
                               for px, py in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))], fill=q["c"] + (255,))
        if card.get("flash", True):
            flash = max(0.0, 1 - t / 0.3)
            if flash > 0:
                frame = P.Image.blend(frame, white, flash)
        yield frame


def video_still(src: Path, t: float, canvas, look: str | None, work: Path):
    w, h = canvas
    p = work / "still.png"
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}" + (f",{look}" if look else "")
    run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", str(src), "-frames:v", "1", "-vf", vf, str(p)])
    return pil().Image.open(p).convert("RGB")


def synth_sounds(names: set[str], work: Path) -> dict[str, Path]:
    paths = {}
    for name in names:
        if name.startswith("file:"):
            p = Path(name[5:]).expanduser()
            if not p.exists():
                raise SystemExit(f"sound file not found: {p}")
            paths[name] = p
            continue
        src, flt = SOUND_RECIPES[name]
        p = work / f"sfx_{name}.wav"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, "-af",
             f"{flt},aformat=sample_fmts=s16:channel_layouts=stereo", str(p)])
        paths[name] = p
    return paths


def resolve(base: Path, value: str) -> Path:
    p = Path(value).expanduser()
    return p if p.is_absolute() else (base / p).resolve()


def default_output(plan: dict, base: Path, n_inputs: int) -> Path:
    """`<first source> fun cut.mp4` for one input, `<first source> supercut.mp4` for several, beside it."""
    first = plan.get("source") or next((s.get("source") or s.get("image") for s in plan["segments"]
                                        if s.get("source") or s.get("image")), None)
    if not first:
        return base / "supercut.mp4"
    src = resolve(base, first)
    return src.with_name(f"{src.stem} {'fun cut' if n_inputs <= 1 else 'supercut'}.mp4")


def cmd_render(args) -> int:
    need("ffmpeg")
    plan_path = Path(args.plan).resolve()
    plan = json.loads(plan_path.read_text())
    base = plan_path.parent
    work = Path(args.work).resolve() if args.work else plan_path.with_suffix(".work")
    work.mkdir(parents=True, exist_ok=True)

    segs = plan.get("segments") or []
    video_keys = [k for k in dict.fromkeys(
        ([plan["source"]] if plan.get("source") else [])
        + [s.get("source") for s in segs if seg_kind(s) == "video"]
        + [(plan.get("end_card") or {}).get("source")]) if k]
    sources = {}
    for key in video_keys:
        path = resolve(base, key)
        if not path.exists():
            raise SystemExit(f"source not found: {path}")
        sources[key] = {"path": path, "info": summarize_probe(ffprobe(path))}
    images = {s["image"]: resolve(base, s["image"]) for s in segs if seg_kind(s) == "photo"}
    if (plan.get("end_card") or {}).get("image"):
        images[plan["end_card"]["image"]] = resolve(base, plan["end_card"]["image"])
    for key, path in images.items():
        if not path.exists():
            raise SystemExit(f"image not found: {path}")
    inputs_used = [s["path"] for s in sources.values()] + list(images.values())
    out = resolve(base, plan["output"]) if plan.get("output") else default_output(plan, base, len(inputs_used))
    for p in inputs_used:
        if out.resolve() == p.resolve():
            raise SystemExit("output would overwrite an input; choose another name")
    errors = validate_plan(plan, durations={k: v["info"]["duration"] for k, v in sources.items()})
    if errors:
        print("plan errors:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 2
    for key, s_ in sources.items():
        s_["edit"], s_["how"] = ensure_sdr(s_["path"], s_["info"], work)
        s_["einfo"] = summarize_probe(ffprobe(s_["edit"])) if s_["edit"] != s_["path"] else s_["info"]
    first_video = next((s.get("source") or plan.get("source") for s in segs if seg_kind(s) == "video"), None)
    first_photo = next((s["image"] for s in segs if seg_kind(s) == "photo"), None)
    canvas = decide_canvas(
        plan,
        (sources[first_video]["einfo"]["width"], sources[first_video]["einfo"]["height"]) if first_video else None,
        load_photo(images[first_photo], work).size if first_photo else None)
    fps = int(plan.get("fps", FPS_DEFAULT))
    look = look_filter(plan.get("look", {}))
    tl = Timeline(segs, fps, plan_beat(plan))
    for key, s_ in sources.items():
        i_ = s_["info"]
        print(f"video {s_['path'].name}: {i_['width']}x{i_['height']} {'HDR ' + i_['transfer'] if i_['hdr'] else 'SDR'}"
              f" -> editing {s_['edit'].name} ({s_['how']})")
    print(f"photos: {len(images)}  canvas {canvas[0]}x{canvas[1]} @ {fps}fps")

    painter = Painter(canvas, plan)
    pile: dict = {"bg": None, "cards": []}
    polaroid_index = 0
    seg_files = []
    for i, seg in enumerate(tl.segs):
        f = work / f"seg_{i:02d}_{re.sub(r'[^A-Za-z0-9_-]', '_', seg.id)}.mov"
        note = ""
        if seg.kind == "video":
            s_ = sources[seg.source or plan["source"]]
            inputs = ["-i", str(s_["edit"])]
            if not s_["einfo"]["has_audio"]:
                inputs += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            run(["ffmpeg", "-v", "error", "-y", *inputs,
                 "-filter_complex", segment_filtergraph(seg, canvas, fps, look, s_["einfo"]["has_audio"]),
                 "-map", "[v]", "-map", "[a]", "-frames:v", str(seg.frames), "-c:v", "libx264", "-crf", "12",
                 "-preset", "fast", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(f)])
            label = f"{Path(seg.source or plan['source']).name[:16]} {seg.src_in:.2f}-{seg.src_out:.2f} x{seg.speed:g}"
            if seg.zoom:
                note = f" zoom {seg.zoom.get('scale') or str(seg.zoom.get('from')) + '->' + str(seg.zoom.get('to'))}"
        elif seg.kind == "photo":
            im = load_photo(images[seg.seg["image"]], work)
            fit = resolve_fit(seg.seg.get("fit", "auto"), im.size, canvas)
            if fit == "polaroid":
                frames = polaroid_frames(seg, im, canvas, painter, pile, polaroid_index)
                polaroid_index += 1
            else:
                pile.update(bg=None, cards=[])
                frames = photo_frames(seg, im, canvas, painter, fit)
            encode_frames(frames, seg.frames, canvas, fps, f)
            label = f"photo {Path(seg.seg['image']).name[:16]} ({fit})"
        else:
            pile.update(bg=None, cards=[])
            encode_frames(color_frames(seg, canvas, painter), seg.frames, canvas, fps, f)
            label = f"colour {seg.seg['color']}"
        seg_files.append(f)
        if seg.trans:
            note += f" [{seg.trans[0]} {seg.trans_frames / fps:.2f}s]"
        print(f"  {seg.id:<12} {label:<38} -> {seg.start:6.2f}s +{seg.frames / fps:5.2f}s{note}")

    card = plan.get("end_card")
    end_frames = 0
    if card:
        if card.get("image"):
            still = load_photo(images[card["image"]], work)
        else:
            still = video_still(sources[card.get("source") or plan["source"]]["edit"], float(card["still"]), canvas, look, work)
        end_frames = round(float(card.get("seconds", 3.2)) * fps)
        seg_files.append(encode_frames(end_card_frames(card, still, painter, fps), end_frames, canvas, fps,
                                       work / "seg_end.mov"))
        print(f"  {'end_card':<12} {'polaroid ' + str(card.get('image') or card['still']):<38} -> "
              f"{tl.body_seconds:6.2f}s +{end_frames / fps:5.2f}s")
    total = tl.body_frames + end_frames
    T = total / fps
    windows = caption_windows(plan, tl)
    render_overlay(windows, painter, total, fps, work / "overlay")
    events = sfx_events(plan, tl, windows)
    sounds = synth_sounds({e["sound"] for e in events}, work)

    inputs = []
    for f in seg_files:
        inputs += ["-i", str(f)]
    n = len(seg_files)
    chains, bv, ba = join_chains(tl.segs, fps, bool(card))
    inputs += ["-framerate", str(fps), "-i", str(work / "overlay" / "%05d.png")]
    chains.append(f"[{n}:v]format=rgba,scale=out_color_matrix=bt709:out_range=tv,format=yuva420p[ov];"
                  f"[{bv}][ov]overlay=0:0:format=auto,format=yuv420p,setsar=1,"
                  f"setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[v]")
    next_input = n + 1
    mix = []
    music = music_spec(plan)
    if music:
        if music.get("builtin"):
            bed = synth_music_loop(work / f"music_{int(float(music['tempo']))}.wav", float(music["tempo"]))
            inputs += ["-stream_loop", "-1", "-i", str(bed)]
        else:
            path = resolve(base, music["file"])
            if not path.exists():
                raise SystemExit(f"music file not found: {path}")
            inputs += ["-ss", str(float(music["start"])), "-stream_loop", "-1", "-i", str(path)]
        fo = min(float(music["fade_out"]), T / 2)
        chains.append(f"[{next_input}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                      f"atrim=end={T:.6f},asetpts=PTS-STARTPTS,volume={float(music['volume'])},"
                      f"afade=t=in:d={float(music['fade_in'])},afade=t=out:st={T - fo:.6f}:d={fo:.6f}[bed0]")
        next_input += 1
        if music.get("duck", True):
            chains.append(f"[{ba}]asplit=2[clip][sc];[bed0][sc]sidechaincompress=threshold=0.02:ratio=8:"
                          f"attack=20:release=400:makeup=1[bed]")
            mix += ["[clip]", "[bed]"]
        else:
            mix += [f"[{ba}]", "[bed0]"]
    else:
        mix.append(f"[{ba}]")
    for j, e in enumerate(events):
        inputs += ["-i", str(sounds[e["sound"]])]
        chains.append(f"[{next_input + j}:a]adelay={int(round(e['t'] * 1000))}:all=1,volume={e['volume']}[s{j}]")
        mix.append(f"[s{j}]")
    loud = float(plan.get("loudness", -14))
    chains.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first,"
                  f"loudnorm=I={loud}:TP=-1.5:LRA=11,aresample=48000,alimiter=limit=0.84:level=0:attack=4:release=60[a]")
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", ";".join(chains), "-map", "[v]", "-map", "[a]",
         "-t", f"{T:.6f}", "-c:v", "libx264", "-crf", str(plan.get("crf", 18)), "-preset", "slow", "-profile:v", "high",
         "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-metadata", f"comment={RENDER_TAG}", str(out)])
    used = sum(s["info"]["duration"] for s in sources.values())
    print(f"captions: {len(windows)}  sfx: {len(events)}  music: {'built-in' if music and music.get('builtin') else 'file' if music else 'none'}"
          f"  length {T:.2f}s (from {used:.1f}s of video and {len(images)} photos)")
    print(f"wrote {out}")
    print("next: run `review` on the output and look at the sheet before calling it done")
    return 0


# ----------------------------------------------------------------------------- other commands
def cmd_scan(args) -> int:
    P = pil()
    work = Path(args.work).resolve() if args.work else Path.cwd() / "supercut-scan"
    work.mkdir(parents=True, exist_ok=True)
    files: list[Path] = []
    for item in args.paths:
        p = Path(item).expanduser()
        if p.is_dir():
            it = p.rglob("*") if args.recursive else p.iterdir()
            files += [f for f in it if f.is_file() and not f.name.startswith(".") and media_kind(f)]
        elif p.is_file() and media_kind(p):
            files.append(p)
    if args.days:
        cutoff = datetime.now().timestamp() - args.days * 86400
        files = [f for f in files if f.stat().st_mtime >= cutoff]
    files.sort(key=lambda f: (len(f.name), f.name))
    seen: dict[str, Path] = {}
    items, dups = [], []
    for f in files:
        key = content_key(f)
        if key in seen:
            dups.append((f, seen[key]))
            continue
        seen[key] = f
        kind = media_kind(f)
        entry = {"path": str(f.resolve()), "name": f.name, "kind": kind,
                 "sort": datetime.fromtimestamp(f.stat().st_mtime).isoformat(sep=" ")}
        if kind == "video":
            try:
                info = summarize_probe(ffprobe(f))
            except (RuntimeError, SystemExit) as exc:
                entry.update(kind="unreadable", error=str(exc)[:120])
                items.append(entry)
                continue
            when = parse_capture_time(info["created"])
            if info["rendered"]:
                entry["kind"] = "earlier render"
            entry.update(duration=round(info["duration"], 2), width=info["width"], height=info["height"],
                         hdr=info["hdr"], audio=info["has_audio"], created=when.isoformat(sep=" ") if when else None)
        else:
            entry.update(photo_metadata(f, work))
            if not entry.get("camera") and (f.suffix.lower() in (".png", ".webp")
                                            or re.match(r"(?i)(screenshot|scr-|screen shot)", f.name)):
                entry["kind"] = "graphic"
        entry.setdefault("created", None)
        entry["sort"] = entry["created"] or entry["sort"]
        items.append(entry)
    items.sort(key=lambda e: e["sort"])
    keep = [e for e in items if e["kind"] in ("video", "photo") or args.include_graphics]
    for k, e in enumerate(keep, 1):
        e["index"] = k
    tile, label_h = 260, 34
    font = load_font(find_font("bold"), 15)
    cols = max(1, min(6, len(keep)))
    rows = max(1, math.ceil(len(keep) / cols))
    sheet = P.Image.new("RGB", (cols * (tile + 4) + 4, rows * (tile + label_h + 4) + 4), (20, 20, 20))
    for i, e in enumerate(keep):
        try:
            if e["kind"] == "video":
                thumb_path = work / f"thumb_{i:03d}.jpg"
                run(["ffmpeg", "-v", "error", "-y", "-ss", f"{e['duration'] * 0.4:.2f}", "-i", e["path"],
                     "-frames:v", "1", "-vf", f"scale={tile * 2}:-2", str(thumb_path)])
                im = P.Image.open(thumb_path).convert("RGB")
            else:
                im = load_photo(Path(e["path"]), work, keep=False, max_side=tile * 2)
            im.thumbnail((tile, tile))
        except Exception:
            im = P.Image.new("RGB", (tile, tile), (60, 0, 0))
        x = 4 + (i % cols) * (tile + 4)
        y = 4 + (i // cols) * (tile + label_h + 4)
        sheet.paste(im, (x + (tile - im.width) // 2, y + (tile - im.height) // 2))
        when = (e.get("created") or "")[5:16]
        meta = f"{e['duration']:.1f}s{' HDR' if e.get('hdr') else ''}" if e["kind"] == "video" else e["kind"]
        d = P.ImageDraw.Draw(sheet)
        d.text((x + 3, y + tile + 1), f"#{e['index']} {meta} {when}", font=font, fill=(255, 255, 255))
        d.text((x + 3, y + tile + 17), e["name"][:30], font=font, fill=(170, 170, 170))
    sheet_path = work / "scan.jpg"
    sheet.save(sheet_path, quality=88)
    (work / "media.json").write_text(json.dumps({"items": keep, "skipped": [e for e in items if e not in keep],
                                                  "duplicates": [[str(a), str(b)] for a, b in dups]}, indent=2))
    print(f"{len(keep)} usable items ({sum(e['kind'] == 'video' for e in keep)} videos, "
          f"{sum(e['kind'] == 'photo' for e in keep)} photos), in capture order:")
    prev = None
    for e in keep:
        when = datetime.fromisoformat(e["created"]) if e.get("created") else None
        if when and prev and when - prev > timedelta(hours=3):
            print(f"  -- {(when - prev).total_seconds() / 3600:.0f} h later --")
        prev = when or prev
        extra = (f"{e['duration']:6.1f}s {e['width']}x{e['height']}{' HDR' if e.get('hdr') else ''}"
                 f"{'' if e.get('audio') else ' no-audio'}") if e["kind"] == "video" else \
            f"{'':7} {e.get('width')}x{e.get('height')} {e.get('camera') or ''}"
        print(f"  #{e['index']:<3} {e['kind']:<6} {e.get('created') or 'time unknown':<19} {extra:<34} {e['name']}")
    for e in items:
        if e not in keep:
            print(f"  skipped {e['kind']}: {e['name']}")
    for dup, orig in dups:
        print(f"  duplicate: {dup.name} = {orig.name}")
    print(f"sheet: {sheet_path}\nmedia list: {work / 'media.json'}")
    return 0


def cmd_analyze(args) -> int:
    need("ffmpeg")
    src = Path(args.video).expanduser().resolve()
    if media_kind(src) == "photo":
        raise SystemExit("that is a photo: use `scan` for photos and `frames PHOTO --grid` to place crops")
    work = Path(args.work).resolve() if args.work else Path.cwd() / f"{src.stem}-supercut"
    work.mkdir(parents=True, exist_ok=True)
    info = summarize_probe(ffprobe(src))
    edit_src, how = ensure_sdr(src, info, work)
    duration = info["duration"]
    fps = args.fps or (2 if duration <= 45 else max(0.2, round(80 / duration, 2)))
    portrait = info["height"] >= info["width"]
    frames = extract_frames(edit_src, None, fps, 160 if portrait else 240, work / "sheet_frames")
    sheets = []
    per = 70
    for k in range(0, len(frames), per):
        sheets.append(str(contact_sheet(frames[k:k + per], work / f"sheet_{k // per + 1:02d}.jpg", 14 if portrait else 8)))
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(edit_src), "-af", "silencedetect=n=-35dB:d=0.6",
                           "-vn", "-f", "null", "-"], capture_output=True, text=True)
    quiet = parse_silences(proc.stderr) if info["has_audio"] else []
    transcript, backend = (None, "no audio")
    if info["has_audio"]:
        transcript, backend = transcribe(edit_src, work, args.transcriber, args.model, args.language)
    einfo = summarize_probe(ffprobe(edit_src)) if edit_src != src else info
    canvas = canvas_size(einfo["width"], einfo["height"])
    analysis = {"source": str(src), "edit_source": str(edit_src), "conversion": how, "info": info,
                "canvas": canvas, "sheet_fps": fps, "sheets": sheets, "quiet": quiet,
                "transcriber": backend, "transcript": transcript}
    (work / "analysis.json").write_text(json.dumps(analysis, indent=2))
    o = "portrait" if portrait else "landscape"
    print(f"{src.name}: {duration:.2f}s {info['width']}x{info['height']} {o} {info['fps']}fps "
          f"{'HDR ' + info['transfer'] if info['hdr'] else 'SDR'}; audio: {'yes' if info['has_audio'] else 'no'}")
    print(f"edit source: {edit_src} ({how}); render canvas {canvas[0]}x{canvas[1]}")
    print(f"transcript ({backend}):")
    for seg in transcript or []:
        print(f"  {seg['start']:7.2f}-{seg['end']:7.2f}  {seg['text']}")
    if quiet:
        print("quiet stretches: " + ", ".join(f"{a:.2f}-{b:.2f}" for a, b in quiet))
    print(f"contact sheets ({fps} fps, labelled with source seconds):")
    for s in sheets:
        print(f"  {s}")
    print(f"analysis: {work / 'analysis.json'}")
    return 0


def cmd_frames(args) -> int:
    src = Path(args.video).expanduser().resolve()
    out = Path(args.out).expanduser().resolve()
    work = Path(tempfile.mkdtemp(prefix="supercut-frames-"))
    if media_kind(src) == "photo":
        P = pil()
        im = load_photo(src, Path(args.work).resolve() if args.work else work).copy()
        im.thumbnail((args.width * 3, args.width * 3))
        out.parent.mkdir(parents=True, exist_ok=True)
        draw_grid(P, im).save(out, quality=90)
        shutil.rmtree(work, ignore_errors=True)
        print(f"wrote {out} ({im.width}x{im.height}; grid lines every 0.1 of width/height, for focus and crop center)")
        return 0
    if not args.at:
        raise SystemExit("--at is required for videos")
    info = summarize_probe(ffprobe(src))
    edit_src, _ = ensure_sdr(src, info, Path(args.work).resolve() if args.work else work)
    times = [float(t) for t in args.at.split(",") if t.strip()]
    frames = extract_frames(edit_src, times, None, args.width, work / "f")
    contact_sheet(frames, out, args.cols, grid=args.grid)
    shutil.rmtree(work, ignore_errors=True)
    print(f"wrote {out}" + ("  (grid lines every 0.1 of width/height; use those fractions for focus/at)" if args.grid else ""))
    return 0


def cmd_review(args) -> int:
    src = Path(args.video).expanduser().resolve()
    work = Path(tempfile.mkdtemp(prefix="supercut-review-"))
    info = summarize_probe(ffprobe(src))
    portrait = info["height"] >= info["width"]
    frames = extract_frames(src, None, args.fps, 180 if portrait else 270, work)
    out = Path(args.out).expanduser().resolve() if args.out else src.with_name(f"{src.stem}-review.jpg")
    contact_sheet(frames, out, 14 if portrait else 8)
    shutil.rmtree(work, ignore_errors=True)
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", "ebur128=peak=true", "-f", "null", "-"],
                          capture_output=True, text=True)
    loud = re.findall(r"I:\s+(-?[\d.]+) LUFS", proc.stderr)
    peak = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", proc.stderr)
    print(f"{src.name}: {info['duration']:.2f}s {info['width']}x{info['height']}"
          + (f", {loud[-1]} LUFS integrated" if loud else "") + (f", true peak {peak[-1]} dBFS" if peak else ""))
    print(f"review sheet: {out}")
    return 0


def cmd_doctor(_args) -> int:
    rows = []

    def row(name, ok, detail=""):
        rows.append((name, "ok" if ok else "MISSING", detail))

    ff = shutil.which("ffmpeg")
    version = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.split("\n")[0] if ff else ""
    row("ffmpeg/ffprobe", bool(ff and shutil.which("ffprobe")), version)
    filters = ffmpeg_filters() if ff else set()
    for f in ("zoompan", "atempo", "loudnorm", "silencedetect", "overlay", "tpad", "xfade", "acrossfade",
              "sidechaincompress"):
        row(f"filter {f}", f in filters)
    mapper = "avconvert" if platform.system() == "Darwin" and shutil.which("avconvert") else None
    mapper = mapper or ("ffmpeg zscale+tonemap" if {"zscale", "tonemap"} <= filters else None)
    mapper = mapper or ("ffmpeg libplacebo" if "libplacebo" in filters else None)
    row("HDR tone mapping", bool(mapper), mapper or "needed for iPhone/Android HDR clips")
    heic = heic_decoders()
    row("HEIC photos", bool(heic), ", ".join(heic) or "install pillow-heif, libheif or ImageMagick")
    backends = [n for n, _ in transcriber_commands(Path("x.wav"), Path("."), None, None)]
    row("Whisper transcriber", bool(backends), ", ".join(backends) or "optional; captions then need manual timing")
    try:
        pil()
        row("Pillow", True)
    except SystemExit:
        row("Pillow", False, "run with `uv run` or install Pillow")
    row("bold font", bool(find_font("bold")), str(find_font("bold") or "Pillow default font"))
    row("handwritten font", bool(find_font("hand")), str(find_font("hand") or "falls back to bold"))
    row("uv", bool(shutil.which("uv")), "recommended runner")
    width = max(len(r[0]) for r in rows)
    for name, status, detail in rows:
        print(f"{name:<{width}}  {status:<7}  {detail}")
    return 0 if all(s == "ok" for n, s, _ in rows if n.startswith(("ffmpeg", "filter", "Pillow"))) else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="supercut.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("doctor").set_defaults(fn=cmd_doctor)
    s = sub.add_parser("scan")
    s.add_argument("paths", nargs="+", help="folders and/or files")
    s.add_argument("--work", help="where to write scan.jpg, media.json and decoded photos")
    s.add_argument("--days", type=float, help="only files modified in the last N days")
    s.add_argument("--recursive", action="store_true")
    s.add_argument("--include-graphics", action="store_true", help="keep screenshots and other non-camera images")
    s.set_defaults(fn=cmd_scan)
    a = sub.add_parser("analyze")
    a.add_argument("video")
    a.add_argument("--work", help="scratch directory for sheets, transcript and the SDR edit source")
    a.add_argument("--fps", type=float, help="contact sheet frames per second (default 2, fewer for long clips)")
    a.add_argument("--transcriber", default="auto", choices=["auto", "mlx", "openai", "none"])
    a.add_argument("--model", help="Whisper model override")
    a.add_argument("--language", help="spoken language code, if detection guesses wrong")
    a.set_defaults(fn=cmd_analyze)
    f = sub.add_parser("frames")
    f.add_argument("video", help="a video, or a photo to grid")
    f.add_argument("--at", help="comma-separated source seconds (videos)")
    f.add_argument("--grid", action="store_true", help="draw 10%% grid lines with fraction labels")
    f.add_argument("--width", type=int, default=270)
    f.add_argument("--cols", type=int, default=8)
    f.add_argument("--work", help="reuse an analyze or render work dir so conversions are cached")
    f.add_argument("--out", required=True)
    f.set_defaults(fn=cmd_frames)
    r = sub.add_parser("render")
    r.add_argument("plan")
    r.add_argument("--work", help="scratch directory (default: <plan>.work beside the plan)")
    r.set_defaults(fn=cmd_render)
    v = sub.add_parser("review")
    v.add_argument("video")
    v.add_argument("--fps", type=float, default=2)
    v.add_argument("--out")
    v.set_defaults(fn=cmd_review)
    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except RuntimeError as exc:
        print(exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
