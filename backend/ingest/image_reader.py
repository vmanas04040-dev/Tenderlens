"""Image reader preparing PNG/JPG engineering drawings for Gemini Vision."""

from __future__ import annotations

import base64
from pathlib import Path

from core.schema import PageBlock

MIME_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def read_image(file_path: Path, filename: str) -> list[PageBlock]:
    """Load an engineering drawing or scanned image for two-step Vision transcription."""
    ext = file_path.suffix.lower()
    mime = MIME_MAP.get(ext, "image/png")
    img_b64 = base64.b64encode(file_path.read_bytes()).decode("ascii")
    return [
        PageBlock(
            block_id=f"{filename}::img1::vision",
            file=filename,
            page_or_sheet="Image 1",
            source_type="vision_only",
            text="",
            needs_vision=True,
            image_bytes_b64=img_b64,
            mime_type=mime,
        )
    ]
