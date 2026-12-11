#!/usr/bin/env python3
"""Generate and edit images with Gemini Nano Banana 3 through the Gemini API.

The model is pinned; do not silently substitute another model.

Routes (see references/api.md):
- Interactions API (`POST /v1beta/interactions`) for generation, editing, references and
  multi-turn `--continue`, native formats, hard masks and direct upscale.
- generateContent for `--search` / `--image-search`. Live tests on 2026-10-18 showed Google
  Search grounding there searched reliably and returned grounding metadata, while the
  Interactions API often skipped the search or stopped with a client-side function call.

Python 3.11+. Local hard-mask and upscale preflight uses Pillow.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import mimetypes
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

MODEL = "gemini-nano-banana-3"
API_ROOT = os.environ.get("NANOBANANA_API_ROOT", "https://generativelanguage.googleapis.com").rstrip("/")

ASPECT_RATIOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9", "1:4", "4:1", "1:8", "8:1")
IMAGE_SIZES = ("1K", "2K", "4K", "8K")
BACKGROUNDS = ("auto", "transparent", "opaque")
EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/svg+xml": ".svg"}
THINKING_LEVELS = ("minimal", "medium", "high")
MAX_REFERENCES = 14
# Inline requests are limited to about 100 MB; larger single files go through the Files API.
INLINE_FILE_LIMIT_BYTES = 20 * 1024 * 1024
REQUEST_TIMEOUT_SECONDS = 300
RETRY_DELAYS_SECONDS = (5, 15)
RETRYABLE_STATUSES = {429, 500, 503, 504}

# https://ai.google.dev/gemini-api/docs/pricing (checked 2026-12-11). Batch is half.
PRICE_INPUT = 1.50 / 1_000_000
PRICE_TEXT_AND_THINKING = 7.50 / 1_000_000
PRICE_IMAGE_OUTPUT = 30.00 / 1_000_000

Route = Literal["interactions", "generateContent"]


class UsageError(Exception):
    """Invalid input detected before any request; exit code 2."""


class ApiError(Exception):
    """The API rejected the request or returned no image; exit code 1."""


@dataclass(frozen=True)
class Reference:
    path: Path
    mime_type: str

    @property
    def kind(self) -> Literal["image", "video", "document"]:
        if self.mime_type.startswith("image/"):
            return "image"
        if self.mime_type.startswith("video/"):
            return "video"
        return "document"


@dataclass(frozen=True)
class GenerateOptions:
    prompt: str
    references: tuple[Reference, ...]
    aspect_ratio: str | None
    image_size: str
    thinking: str
    web_search: bool
    image_search: bool
    continue_from: str | None
    store: bool
    system: str | None
    out: Path
    dry_run: bool
    task: str
    mime_type: str | None
    background: str | None
    mask: Reference | None

    @property
    def route(self) -> Route:
        return "generateContent" if (self.web_search or self.image_search) else "interactions"


@dataclass
class Usage:
    input_tokens: int = 0
    image_output_tokens: int = 0
    non_image_output_tokens: int = 0
    thought_tokens: int = 0
    has_image_breakdown: bool = True

    def cost_usd(self, batch: bool = False) -> float | None:
        # Some tasks (notably SVG layering) omit the output modality breakdown.
        if not self.has_image_breakdown:
            return None
        cost = (self.input_tokens * PRICE_INPUT
                + self.image_output_tokens * PRICE_IMAGE_OUTPUT
                + (self.non_image_output_tokens + self.thought_tokens) * PRICE_TEXT_AND_THINKING)
        return round(cost / 2 if batch else cost, 4)


@dataclass
class OutputImage:
    mime_type: str
    data: bytes


@dataclass
class Result:
    route: Route
    images: list[OutputImage]
    text: list[str]
    usage: Usage
    interaction_id: str | None = None
    status: str | None = None
    search_queries: list[str] = field(default_factory=list)
    sources: list[dict[str, str]] = field(default_factory=list)
    search_suggestions_html: str | None = None


# --------------------------------------------------------------------------- HTTP


def api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        raise UsageError("GEMINI_API_KEY (or GOOGLE_API_KEY) is not set.")
    return key


def request_json(method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Only reads are replayable. A failed POST may already have incurred charges."""
    data = json.dumps(body).encode() if body is not None else None
    delays = RETRY_DELAYS_SECONDS if method == "GET" else ()
    for attempt in range(len(delays) + 1):
        request = urllib.request.Request(
            f"{API_ROOT}/{path}", data=data, method=method,
            headers={"x-goog-api-key": api_key(), "Content-Type": "application/json",
                     **({"Api-Revision": "2026-05-20"} if path.startswith("v1beta/interactions") else {})},
        )
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                text = response.read().decode()
                return json.loads(text) if text else {}
        except urllib.error.HTTPError as error:
            text = error.read().decode(errors="replace")
            if error.code in RETRYABLE_STATUSES and attempt < len(delays):
                delay = delays[attempt]
                print(f"HTTP {error.code}; retrying in {delay}s...", file=sys.stderr)
                time.sleep(delay)
                continue
            raise ApiError(describe_http_error(error.code, text)) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            raise ApiError(f"No complete API response ({error}); outcome unknown. The request was not replayed.") from None
    raise AssertionError("unreachable")


def describe_http_error(status: int, text: str) -> str:
    try:
        message = json.loads(text).get("error", {}).get("message", text)
    except json.JSONDecodeError:
        message = text[:300]
    hint = ""
    if "safety" in message.lower() or "prohibited use" in message.lower():
        hint = "\nHint: the request was blocked by Google's safety filters. Rephrase the prompt; retrying unchanged will fail again."
    elif status in (401, 403):
        hint = "\nHint: check GEMINI_API_KEY and that its project has billing enabled (this model has no free tier)."
    elif status == 404:
        hint = f"\nHint: {MODEL} was not found. Report it; do not substitute another model."
    return f"Gemini API HTTP {status}: {message}{hint}"


def upload_file(reference: Reference) -> str:
    """Upload a large file with the Files API resumable protocol and return its URI."""
    size = reference.path.stat().st_size
    start = urllib.request.Request(
        f"{API_ROOT}/upload/v1beta/files", method="POST",
        data=json.dumps({"file": {"display_name": reference.path.name}}).encode(),
        headers={"x-goog-api-key": api_key(), "Content-Type": "application/json",
                 "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                 "X-Goog-Upload-Header-Content-Length": str(size),
                 "X-Goog-Upload-Header-Content-Type": reference.mime_type},
    )
    try:
        with urllib.request.urlopen(start, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            upload_url = response.headers["X-Goog-Upload-URL"]
        finish = urllib.request.Request(
            upload_url, method="POST", data=reference.path.read_bytes(),
            headers={"Content-Length": str(size), "X-Goog-Upload-Offset": "0",
                     "X-Goog-Upload-Command": "upload, finalize"},
        )
        with urllib.request.urlopen(finish, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            return json.load(response)["file"]["uri"]
    except urllib.error.HTTPError as error:
        raise ApiError(describe_http_error(error.code, error.read().decode(errors="replace"))) from None


# --------------------------------------------------------------------------- request building


def reference_payload(reference: Reference, route: Route, dry_run: bool) -> dict[str, Any]:
    large = reference.path.stat().st_size > INLINE_FILE_LIMIT_BYTES
    if large:
        uri = "<files-api-upload>" if dry_run else upload_file(reference)
        if route == "interactions":
            return {"type": reference.kind, "uri": uri, "mime_type": reference.mime_type}
        return {"fileData": {"fileUri": uri, "mimeType": reference.mime_type}}
    data = "<base64>" if dry_run else base64.b64encode(reference.path.read_bytes()).decode()
    if route == "interactions":
        return {"type": reference.kind, "mime_type": reference.mime_type, "data": data}
    return {"inlineData": {"mimeType": reference.mime_type, "data": data}}


def build_interactions_body(options: GenerateOptions) -> dict[str, Any]:
    image_format: dict[str, str] = {"type": "image", "image_size": options.image_size}
    if options.aspect_ratio:
        image_format["aspect_ratio"] = options.aspect_ratio
    if options.mime_type:
        image_format["mime_type"] = options.mime_type
    if options.background:
        image_format["background"] = options.background
    content = [reference_payload(r, "interactions", options.dry_run) for r in options.references]
    if options.mask:
        content[0]["annotations"] = [{"type": "image_metadata", "reference_type": "base_image"}]
        mask = reference_payload(options.mask, "interactions", options.dry_run)
        mask["annotations"] = [{"type": "image_metadata", "reference_type": "mask"}]
        content.append(mask)
    if options.prompt:
        content.append({"type": "text", "text": options.prompt})
    body: dict[str, Any] = {
        "model": MODEL,
        "input": content,
        # response_format and generation_config are interaction-scoped: resend them every turn.
        # An image-only format skips the conversational caption, which only adds text tokens.
        "response_format": image_format,
        "generation_config": {"thinking_level": options.thinking},
        "store": options.store,
    }
    if options.task == "upscale":
        body["generation_config"] = {"image_config": {"task": "upscale"}}
    elif options.task == "svg":
        body["generation_config"]["image_config"] = {"task": "svg_layering"}
        body["response_modalities"] = ["text", "image"]
    if options.continue_from:
        body["previous_interaction_id"] = options.continue_from
    if options.system:
        body["system_instruction"] = options.system
    return body


def build_generate_content_body(options: GenerateOptions) -> dict[str, Any]:
    image_config: dict[str, str] = {"imageSize": options.image_size}
    if options.aspect_ratio:
        image_config["aspectRatio"] = options.aspect_ratio
    if options.background:
        image_config["background"] = options.background.upper()
    search_types: dict[str, dict[str, Any]] = {}
    if options.web_search:
        search_types["webSearch"] = {}
    if options.image_search:
        search_types["imageSearch"] = {}
    parts = [reference_payload(r, "generateContent", options.dry_run) for r in options.references]
    body: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [*parts, {"text": options.prompt}]}],
        "tools": [{"googleSearch": {"searchTypes": search_types}}],
        "generationConfig": {
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": image_config,
            "thinkingConfig": {"thinkingLevel": options.thinking},
        },
    }
    if options.system:
        body["systemInstruction"] = {"parts": [{"text": options.system}]}
    return body


# --------------------------------------------------------------------------- response parsing


def decode_image(mime: str | None, encoded: str) -> OutputImage:
    if mime not in EXTENSIONS:
        raise ApiError(f"Unexpected image MIME type: {mime!r}.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as error:
        raise ApiError("Invalid base64 in image response.") from error
    if mime == "image/svg+xml":
        try:
            root = ET.fromstring(data)
        except ET.ParseError as error:
            raise ApiError("Invalid XML in SVG response.") from error
        if root.tag not in ("svg", "{http://www.w3.org/2000/svg}svg"):
            raise ApiError("Image declared as SVG has no SVG root element.")
    else:
        signature = b"\xff\xd8" if mime == "image/jpeg" else b"\x89PNG\r\n\x1a\n"
        if not data.startswith(signature) or not image_dimensions(data):
            raise ApiError(f"Image bytes do not match the declared MIME type {mime}.")
    return OutputImage(mime, data)


def parse_interaction(data: dict[str, Any]) -> Result:
    usage = data.get("usage") or {}
    image_tokens = sum(m.get("tokens", 0) for m in usage.get("output_tokens_by_modality") or [] if m.get("modality") == "image")
    result = Result(
        route="interactions", images=[], text=[], interaction_id=data.get("id"), status=data.get("status"),
        usage=Usage(
            input_tokens=usage.get("total_input_tokens", 0),
            image_output_tokens=image_tokens,
            non_image_output_tokens=max(usage.get("total_output_tokens", 0) - image_tokens, 0),
            thought_tokens=usage.get("total_thought_tokens", 0),
            has_image_breakdown=image_tokens > 0,
        ),
    )
    for step in data.get("steps") or []:
        if step.get("type") != "model_output":
            continue
        for block in step.get("content") or []:
            if block.get("type") == "image" and block.get("data"):
                result.images.append(decode_image(block.get("mime_type"), block["data"]))
            elif block.get("type") == "text" and block.get("text", "").strip():
                result.text.append(block["text"].strip())
    return result


def parse_generate_content(data: dict[str, Any]) -> Result:
    meta = data.get("usageMetadata") or {}
    image_tokens = sum(d.get("tokenCount", 0) for d in meta.get("candidatesTokensDetails") or [] if d.get("modality") == "IMAGE")
    candidate = (data.get("candidates") or [{}])[0]
    grounding = candidate.get("groundingMetadata") or {}
    result = Result(
        route="generateContent", images=[], text=[], status=candidate.get("finishReason"),
        usage=Usage(
            input_tokens=meta.get("promptTokenCount", 0),
            image_output_tokens=image_tokens,
            non_image_output_tokens=max(meta.get("candidatesTokenCount", 0) - image_tokens, 0),
            thought_tokens=meta.get("thoughtsTokenCount", 0),
            has_image_breakdown=image_tokens > 0,
        ),
        search_queries=[*(grounding.get("webSearchQueries") or []), *(grounding.get("imageSearchQueries") or [])],
        search_suggestions_html=(grounding.get("searchEntryPoint") or {}).get("renderedContent"),
    )
    for chunk in grounding.get("groundingChunks") or []:
        source = chunk.get("web") or chunk.get("image") or {}
        uri = source.get("uri") or source.get("sourceUri")
        if uri:
            result.sources.append({"kind": "web" if "web" in chunk else "image", "title": source.get("title", ""), "uri": uri})
    for part in (candidate.get("content") or {}).get("parts") or []:
        if part.get("thought"):
            continue
        if "inlineData" in part:
            result.images.append(decode_image(part["inlineData"].get("mimeType"), part["inlineData"]["data"]))
        elif part.get("text", "").strip():
            result.text.append(part["text"].strip())
    return result


def image_dimensions(data: bytes) -> tuple[int, int] | None:
    """Read width and height from a JPEG or PNG without decoding the pixels."""
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return width, height
    index = 2
    while data[:2] == b"\xff\xd8" and index + 9 < len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height, width = struct.unpack(">HH", data[index + 5:index + 9])
            return width, height
        index += 2 + struct.unpack(">H", data[index + 2:index + 4])[0]
    return None


# --------------------------------------------------------------------------- commands


def parse_references(paths: list[str]) -> tuple[Reference, ...]:
    if len(paths) > MAX_REFERENCES:
        raise UsageError(f"{len(paths)} references given; the documented maximum is {MAX_REFERENCES} (up to 4 characters and 10 objects).")
    references = []
    for raw in paths:
        path = Path(raw).expanduser()
        if not path.is_file():
            raise UsageError(f"Reference not found: {raw}")
        mime_type = mimetypes.guess_type(path.name)[0] or ""
        if not re.match(r"^(image/(png|jpeg|webp|heic|heif)|video/.+|application/pdf)$", mime_type):
            raise UsageError(f"Unsupported reference type for {raw} ({mime_type or 'unknown'}). Use PNG, JPEG, WebP, HEIC, a video, or a PDF.")
        references.append(Reference(path=path, mime_type=mime_type))
    return tuple(references)


def inspect_source(reference: Reference, *, binary_mask: bool = False) -> tuple[int, int]:
    """Inspect real pixels and EXIF orientation, not a guessed MIME or raw sensor size."""
    try:
        from PIL import Image
    except ImportError:
        raise UsageError("Local mask/upscale preflight requires Pillow. Install Pillow for this Python interpreter.") from None
    try:
        with Image.open(reference.path) as image:
            if Image.MIME.get(image.format) != reference.mime_type:
                raise UsageError(f"File type does not match extension: {reference.path}")
            w, h = image.size
            if image.getexif().get(274) in (5, 6, 7, 8):
                w, h = h, w
            if binary_mask:
                if image.format != "PNG" or w * h > 2048**2:
                    raise UsageError("--mask must be a matching-size lossless PNG within the 2K patch budget.")
                # Fully opaque black/white RGB, gray, bilevel, or indexed PNGs are equivalent.
                if image.convert("RGBA").getchannel("A").getextrema() != (255, 255):
                    raise UsageError("--mask must be opaque; use white for edits, black for protection.")
                colors = image.convert("RGB").getcolors(2)
                if not colors or (255, 255, 255) not in [c for _, c in colors] or any(
                    c not in ((0, 0, 0), (255, 255, 255)) for _, c in colors
                ):
                    raise UsageError("--mask requires only black and white pixels, including at least one editable white pixel.")
            return w, h
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise UsageError(f"Cannot inspect {reference.path}: {error}") from error


def build_options(args: argparse.Namespace) -> GenerateOptions:
    prompt = Path(args.prompt_file).read_text(encoding="utf-8") if args.prompt_file else " ".join(args.prompt)
    task, refs = args.task, parse_references(args.ref)
    prompt = prompt.strip()
    grounded = args.search or args.image_search
    if task != "upscale" and not prompt:
        raise UsageError("A prompt is required (positional text or --prompt-file).")
    if grounded and (task != "generate" or args.mask or args.continue_from):
        raise UsageError("Search grounding requires ordinary generation without --continue, --mask or a special task.")
    if task == "svg" and (args.background or args.continue_from):
        raise UsageError("SVG layering is single-turn and supplies its own PNG preview; omit --background and --continue.")
    size = args.size or ("2K" if task == "upscale" else "1K")
    if task == "upscale":
        if (bool(refs) == bool(args.continue_from) or any(r.kind != "image" for r in refs)
                or prompt or args.prompt_file or args.ratio or args.system or args.thinking or args.background or size == "1K"):
            raise UsageError("Upscale needs 1–14 images or --continue and a 2K/4K/8K target; omit text, ratio, system, thinking and background.")
        for ref in refs:
            w, h = inspect_source(ref)
            if min(w, h) < 16 or max(w, h) > 16384 or w * h > 8192**2 or max(w, h) > 8 * min(w, h):
                raise UsageError(f"Outside upscale input size limits: {ref.path} ({w}x{h}).")
            patches = ((w + 31) // 32) * ((h + 31) // 32)
            if size == "8K" and patches <= 2048 and max(w, h) < 4096:
                raise UsageError("8K requires a 2K-tier input; upscale to 2K first.")
    mask = None
    if args.mask:
        if task != "generate" or len(refs) != 1 or refs[0].kind != "image" or args.continue_from:
            raise UsageError("--mask requires exactly one base image (--ref) in a new ordinary edit.")
        mask, = parse_references([args.mask])
        w, h = inspect_source(refs[0])
        if not 512**2 <= w * h <= 2048**2 or max(w, h) > 8 * min(w, h):
            raise UsageError("Hard-mask base must be 512–2K tier and no wider or taller than 8:1.")
        if inspect_source(mask, binary_mask=True) != (w, h):
            raise UsageError("--mask dimensions must match the EXIF-oriented base image.")
    if task == "decompose":
        if len(refs) != 1 or refs[0].kind != "image" or args.background not in (None, "auto") or args.continue_from:
            raise UsageError("Decomposition needs one source image and an auto background.")
        prompt = ("Decompose this image into 3 to 6 registered full-canvas PNG layers in z-order. "
                  "First return the inpainted background; isolate each remaining group on transparency "
                  "at its original position and scale. " + prompt)
    needs_png = task == "decompose" or args.background == "transparent" or mask is not None
    default_suffix = ".svg" if task == "svg" else ".png" if needs_png else ".jpg"
    out = Path(args.out) if args.out else Path(f"nanobanana-{time.strftime('%Y%m%d-%H%M%S')}{default_suffix}")
    suffix = out.suffix.lower()
    if (suffix not in (".png", ".jpg", ".jpeg", ".svg") or (suffix == ".svg") != (task == "svg")
            or (needs_png and suffix != ".png")):
        raise UsageError("--out format conflicts with this task: use .svg for SVG, .png for masks/layers/transparency, otherwise .jpg or .png.")
    if grounded and suffix == ".png" and args.background != "transparent":
        raise UsageError("Grounding can force PNG only with --background transparent. Use Interactions (no search) for opaque lossless PNG.")
    mime = mimetypes.guess_type(out.name)[0] if (args.out or needs_png) and task != "svg" else None
    return GenerateOptions(
        prompt=prompt, references=refs, aspect_ratio=args.ratio, task=task, mime_type=mime, mask=mask,
        background=args.background, image_size=size, thinking=args.thinking or ("high" if task == "decompose" else "medium"),
        web_search=args.search, image_search=args.image_search,
        continue_from=args.continue_from, store=not args.no_store, system=args.system, out=out, dry_run=args.dry_run,
    )


def output_paths(base: Path, images: list[OutputImage], task: str = "generate") -> list[Path]:
    types = [image.mime_type for image in images]
    if task == "svg" and sorted(types) != ["image/png", "image/svg+xml"]:
        raise ApiError("Expected both a layered SVG and one PNG preview.")
    if task == "decompose" and (not 3 <= len(images) <= 6 or set(types) != {"image/png"}):
        raise ApiError(f"Expected 3–6 registered PNG layers; received {types}.")
    if task == "decompose" and len({image_dimensions(image.data) for image in images}) != 1:
        raise ApiError("Layer dimensions differ; the returned layers cannot share one canvas.")
    paths = []
    for index, image in enumerate(images):
        ext = EXTENSIONS[image.mime_type]
        if task == "svg":
            paths.append(base if ext == ".svg" else base.with_name(base.stem + "-preview.png"))
            continue
        if mimetypes.guess_type(base.name)[0] == image.mime_type:
            ext = base.suffix
        label = f"-layer-{index}" if task == "decompose" else f"-{index+1}" if len(images) > 1 else ""
        paths.append(base.with_name(base.stem + label + ext))
    return paths


def run_generate(args: argparse.Namespace) -> int:
    options = build_options(args)
    body = build_interactions_body(options) if options.route == "interactions" else build_generate_content_body(options)
    if options.dry_run:
        print(json.dumps({"route": options.route, "model": MODEL, "request": body}, indent=2, ensure_ascii=False))
        return 0
    started = time.monotonic()
    if options.route == "interactions":
        result = parse_interaction(request_json("POST", "v1beta/interactions", body))
    else:
        result = parse_generate_content(request_json("POST", f"v1beta/models/{MODEL}:generateContent", body))
    seconds = round(time.monotonic() - started, 1)

    if result.status == "requires_action":
        raise ApiError("The model stopped with a client-side tool call instead of an image (status requires_action). No retry was sent.")
    if options.task == "upscale" and options.references and len(result.images) != len(options.references):
        raise ApiError(f"Expected {len(options.references)} upscale outputs, received {len(result.images)}; no files written.")
    if not result.images:
        said = f" The model replied: {' '.join(result.text)[:400]}" if result.text else ""
        raise ApiError(f"No image was returned (status {result.status}).{said} Rephrase the request as an explicit image description.")

    options.out.parent.mkdir(parents=True, exist_ok=True)
    saved = []
    paths = output_paths(options.out, result.images, options.task)
    if options.mime_type and (options.route == "interactions" or options.background == "transparent") and any(
        i.mime_type != options.mime_type for i in result.images
    ):
        raise ApiError(f"Requested {options.mime_type} but received a different MIME type; no files written.")
    if options.background == "transparent" and any(image.data[25:26] != b"\x06" for image in result.images):
        # PNG IHDR color type 6 is RGBA. Do not mistake an opaque RGB PNG for native alpha.
        raise ApiError("Transparent generation did not return an RGBA PNG; no files written.")
    for path, image in zip(paths, result.images):
        path.write_bytes(image.data)
        size = image_dimensions(image.data)
        saved.append({"path": str(path), "mime_type": image.mime_type, "width": size[0] if size else None,
                      "height": size[1] if size else None, "bytes": len(image.data)})
    suggestions_path = None
    if result.search_suggestions_html:
        suggestions_path = options.out.with_suffix(".search.html")
        suggestions_path.write_text(result.search_suggestions_html, encoding="utf-8")

    summary: dict[str, Any] = {
        "model": MODEL, "route": result.route, "seconds": seconds, "images": saved,
        "settings": {"task": options.task, "aspect_ratio": options.aspect_ratio, "image_size": options.image_size,
                     "thinking": options.thinking if options.task != "upscale" else None, "background": options.background},
        "usage": vars(result.usage), "estimated_cost_usd": result.usage.cost_usd(),
    }
    if result.interaction_id:
        summary["interaction_id"] = result.interaction_id if options.store else None
        if not options.store:
            summary["note"] = "store=false: this turn cannot be continued with --continue."
    if result.text:
        summary["model_text"] = result.text
    if options.route == "generateContent":
        summary["search"] = {"queries": result.search_queries, "sources": result.sources,
                             "suggestions_html": str(suggestions_path) if suggestions_path else None}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def run_batch_submit(args: argparse.Namespace) -> int:
    requests = []
    for number, line in enumerate(Path(args.jobs).read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        job = json.loads(line)
        key, prompt = str(job.get("key") or number), str(job.get("prompt") or "").strip()
        ratio, size, thinking = job.get("ratio"), job.get("size", "1K"), job.get("thinking", "medium")
        if not prompt:
            raise UsageError(f"Line {number}: prompt is required.")
        if ratio is not None and ratio not in ASPECT_RATIOS:
            raise UsageError(f"Line {number}: unsupported ratio {ratio!r}.")
        if size not in IMAGE_SIZES:
            raise UsageError(f"Line {number}: size must be one of {', '.join(IMAGE_SIZES)} (got {size!r}).")
        if thinking not in THINKING_LEVELS:
            raise UsageError(f"Line {number}: thinking must be one of {', '.join(THINKING_LEVELS)}.")
        image_config = {"imageSize": size, **({"aspectRatio": ratio} if ratio else {})}
        requests.append({"metadata": {"key": key}, "request": {
            "contents": [{"parts": [{"text": prompt}]}],
            "generation_config": {"responseModalities": ["IMAGE"], "imageConfig": image_config, "thinkingConfig": {"thinkingLevel": thinking}},
        }})
    if not requests:
        raise UsageError("The jobs file has no requests.")
    body = {"batch": {"display_name": args.name, "input_config": {"requests": {"requests": requests}}}}
    if args.dry_run:
        print(json.dumps(body, indent=2, ensure_ascii=False))
        return 0
    data = request_json("POST", f"v1beta/models/{MODEL}:batchGenerateContent", body)
    print(json.dumps({"batch": data.get("name"), "state": (data.get("metadata") or {}).get("state"), "requests": len(requests)}, indent=2))
    return 0


def run_batch_fetch(args: argparse.Namespace) -> int:
    name = args.batch if args.batch.startswith("batches/") else f"batches/{args.batch}"
    deadline = time.monotonic() + args.wait
    while True:
        data = request_json("GET", f"v1beta/{name}")
        metadata = data.get("metadata") or {}
        state = metadata.get("state", "")
        if data.get("done") or state in ("BATCH_STATE_SUCCEEDED", "BATCH_STATE_FAILED", "BATCH_STATE_CANCELLED", "BATCH_STATE_EXPIRED"):
            break
        if time.monotonic() >= deadline:
            print(json.dumps({"batch": name, "state": state, "done": False}, indent=2))
            return 3
        time.sleep(30)
    if state != "BATCH_STATE_SUCCEEDED":
        raise ApiError(f"Batch {name} finished with state {state}.")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    responses = ((metadata.get("output") or {}).get("inlinedResponses") or {}).get("inlinedResponses") or []
    for entry in responses:
        key = str((entry.get("metadata") or {}).get("key", len(items) + 1))
        if entry.get("error"):
            items.append({"key": key, "error": entry["error"].get("message")})
            continue
        result = parse_generate_content(entry.get("response") or {})
        if key != Path(key).name or "\\" in key:
            raise ApiError(f"Unsafe filename in batch key: {key!r}.")
        paths = output_paths(out_dir / f"{key}.jpg", result.images)
        for path, image in zip(paths, result.images):
            path.write_bytes(image.data)
        items.append({"key": key, "images": [str(p) for p in paths], "estimated_cost_usd": result.usage.cost_usd(batch=True)})
    print(json.dumps({"batch": name, "state": state, "stats": metadata.get("batchStats"), "items": items}, indent=2))
    return 0


def run_delete(args: argparse.Namespace) -> int:
    request_json("DELETE", f"v1beta/interactions/{args.interaction_id}")
    print(json.dumps({"deleted": args.interaction_id}))
    return 0


SUPPORTED_VALUES = re.compile(r"Supported values: (.+?)\.?$")


def run_contract(_: argparse.Namespace) -> int:
    """Free contract check: invalid values are rejected with HTTP 400 before any generation."""
    probes = {
        "aspect_ratio": {"response_format": {"type": "image", "aspect_ratio": "0:0"}},
        "image_size": {"response_format": {"type": "image", "image_size": "0K"}},
        "thinking_level": {"generation_config": {"thinking_level": "invalid"}},
        "mime_type": {"response_format": {"type": "image", "mime_type": "image/invalid"}},
        "background": {"response_format": {"type": "image", "background": "invalid"}},
        "task": {"generation_config": {"image_config": {"task": "invalid"}}},
    }
    # These error messages enumerate API-wide schema values, not model support.
    expected = {"aspect_ratio": set(ASPECT_RATIOS), "image_size": {*IMAGE_SIZES, "512"}, "mime_type": {"image/jpeg", "image/png"},
                "thinking_level": {*THINKING_LEVELS, "low", "xhigh"}, "background": set(BACKGROUNDS), "task": {"upscale", "svg_layering"}}
    report: dict[str, Any] = {"model": MODEL}
    model = request_json("GET", f"v1beta/models/{MODEL}")
    report["metadata"] = {k: model.get(k) for k in ("displayName", "inputTokenLimit", "outputTokenLimit", "supportedGenerationMethods")}
    drift = False
    for name, extra in probes.items():
        try:
            request_json("POST", "v1beta/interactions", {"model": MODEL, "input": "contract probe", **extra})
            report[name] = {"error": "request unexpectedly succeeded"}
            drift = True
            continue
        except ApiError as error:
            match = SUPPORTED_VALUES.search(str(error).splitlines()[0])
        live = {v.strip().strip("'") for v in match.group(1).split(",")} if match else set()
        report[name] = {"live": sorted(live), "matches_helper": live == expected[name]}
        drift |= live != expected[name]
    report["drift"] = drift
    print(json.dumps(report, indent=2))
    return 4 if drift else 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=f"Nano Banana helper pinned to {MODEL}.")
    commands = parser.add_subparsers(dest="command", required=True)

    generate = commands.add_parser("generate", help="Generate or edit one image.")
    generate.add_argument("prompt", nargs="*", help="Prompt text (or use --prompt-file).")
    generate.add_argument("--prompt-file", help="Read the prompt from a UTF-8 file.")
    generate.add_argument("--ref", action="append", default=[], help="Reference image, video, or PDF (repeatable, up to 14).")
    generate.add_argument("--ratio", choices=ASPECT_RATIOS, help="Aspect ratio. Omit to match the first reference image (or the model's default).")
    generate.add_argument("--size", choices=IMAGE_SIZES, help="Output tier (default 1K; upscale defaults to 2K).")
    generate.add_argument("--thinking", choices=THINKING_LEVELS, help="Thinking level (default medium; decomposition defaults to high).")
    generate.add_argument("--task", choices=("generate", "decompose", "svg", "upscale"), default="generate")
    generate.add_argument("--background", choices=BACKGROUNDS, help="Native output background; transparent forces PNG.")
    generate.add_argument("--mask", help="Binary PNG to constrain edits to a single --ref base image (white edits, black protects).")
    generate.add_argument("--search", action="store_true", help="Ground with Google web search (uses generateContent).")
    generate.add_argument("--image-search", action="store_true", help="Ground with Google image search (uses generateContent).")
    generate.add_argument("--continue", dest="continue_from", metavar="INTERACTION_ID", help="Continue a stored conversation.")
    generate.add_argument("--no-store", action="store_true", help="Do not store the interaction (cannot be continued).")
    generate.add_argument("--system", help="System instruction, such as a house style.")
    generate.add_argument("--out", help="Output .jpg, .png (lossless), or --task svg .svg path. Multi-image outputs get distinct suffixes.")
    generate.add_argument("--dry-run", action="store_true", help="Print the request without sending it.")
    generate.set_defaults(handler=run_generate)

    submit = commands.add_parser("batch-submit", help="Submit a JSONL file of prompts as a half-price batch job.")
    submit.add_argument("jobs", help="JSONL: one {\"key\", \"prompt\", \"ratio\", \"size\", \"thinking\"} object per line.")
    submit.add_argument("--name", default="nanobanana-batch", help="Batch display name.")
    submit.add_argument("--dry-run", action="store_true")
    submit.set_defaults(handler=run_batch_submit)

    fetch = commands.add_parser("batch-fetch", help="Check a batch and save its images when done.")
    fetch.add_argument("batch", help="Batch name (batches/...).")
    fetch.add_argument("--out-dir", default="nanobanana-batch")
    fetch.add_argument("--wait", type=int, default=0, help="Seconds to keep polling (default: check once).")
    fetch.set_defaults(handler=run_batch_fetch)

    delete = commands.add_parser("delete", help="Delete a stored interaction.")
    delete.add_argument("interaction_id")
    delete.set_defaults(handler=run_delete)

    contract = commands.add_parser("contract", help="Free check that the live API still matches this helper's limits.")
    contract.set_defaults(handler=run_contract)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if not getattr(args, "dry_run", False):
            api_key()
        return args.handler(args)
    except UsageError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except ApiError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
