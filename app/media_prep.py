"""Upload storage, EXIF-safe image preparation, and free local cutout helper (Coder Pavan Studio Mode A)."""

from __future__ import annotations

import io
import os
import secrets
import subprocess
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

BASE_DIR = Path(__file__).resolve().parent.parent
INPUTS_DIR = BASE_DIR / "inputs"
UPLOAD_DIR = INPUTS_DIR / "uploads"
HYPERFRAMES_CLI_JS = BASE_DIR / ".agents" / "skills" / "hyperframes" / "scripts" / "plugin-cli.mjs"

ALLOWED_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def save_uploaded_image(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """Validate an uploaded image, honor EXIF orientation, strip private EXIF metadata, and save safely."""
    if not raw_bytes or len(raw_bytes) > 25 * 1024 * 1024:
        raise ValueError("Image size must be between 1 byte and 25 MB.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    with Image.open(io.BytesIO(raw_bytes)) as im:
        im = ImageOps.exif_transpose(im)
        has_alpha = im.mode in ("RGBA", "LA") or ("transparency" in im.info)
        clean_mode = "RGBA" if has_alpha else "RGB"
        if im.mode != clean_mode:
            im = im.convert(clean_mode)

        # Preserve high resolution while capping oversized camera dumps for 7.7 GB RAM stability
        max_side = 1920
        if max(im.size) > max_side:
            im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)

        w, h = im.size
        ext = ".png" if has_alpha else ".jpg"
        safe_stem = "".join(ch if ch.isalnum() else "_" for ch in Path(filename or "photo").stem)[:24].strip("_") or "photo"
        out_name = f"img_{int(time.time())}_{secrets.token_hex(3)}_{safe_stem}{ext}"
        out_path = UPLOAD_DIR / out_name

        # Copy pixel data into a fresh image object so zero EXIF/GPS/camera metadata leaks
        stripped = Image.new(clean_mode, (w, h))
        stripped.paste(im)
        if ext == ".png":
            stripped.save(out_path, format="PNG", optimize=True)
        else:
            stripped.save(out_path, format="JPEG", quality=92, optimize=True)

    aspect = "portrait" if h > w * 1.05 else ("landscape" if w > h * 1.05 else "square")
    return {
        "id": out_name,
        "filename": Path(filename or out_name).name,
        "path": str(out_path),
        "url": f"/api/uploads/{out_name}",
        "width": w,
        "height": h,
        "aspect": aspect,
    }


def resolve_uploaded_images(image_ids: list[str] | None) -> list[dict[str, Any]]:
    """Resolve uploaded image IDs safely from inputs/uploads/."""
    items: list[dict[str, Any]] = []
    for raw_id in (image_ids or [])[:4]:
        safe_id = Path(str(raw_id or "")).name
        if not safe_id:
            continue
        p = UPLOAD_DIR / safe_id
        if not p.is_file() or p.suffix.lower() not in ALLOWED_EXTS:
            continue
        with Image.open(p) as im:
            w, h = im.size
        aspect = "portrait" if h > w * 1.05 else ("landscape" if w > h * 1.05 else "square")
        items.append({
            "id": safe_id,
            "path": str(p),
            "url": f"/api/uploads/{safe_id}",
            "width": w,
            "height": h,
            "aspect": aspect,
        })
    return items


def try_extract_foreground_cutout(src_path: Path, out_png: Path, env: dict[str, str]) -> bool:
    """Attempt free local AI background removal via HyperFrames CLI for portrait foreground separation."""
    if not HYPERFRAMES_CLI_JS.is_file() or not src_path.is_file():
        return False
    out_png.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            ["node", str(HYPERFRAMES_CLI_JS), "remove-background", str(src_path), "-o", str(out_png), "--device", "cpu"],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=90,
        )
        return proc.returncode == 0 and out_png.is_file() and out_png.stat().st_size > 8_000
    except Exception:
        return False
