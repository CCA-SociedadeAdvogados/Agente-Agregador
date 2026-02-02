from __future__ import annotations

from fastapi import UploadFile
from pypdf import PdfReader
from docx import Document
import io


async def extract_text_from_upload(file: UploadFile) -> str:
    content = await file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".txt"):
        return content.decode("utf-8", errors="ignore")

    if filename.endswith(".pdf"):
        return _extract_pdf(content)

    if filename.endswith(".docx"):
        return _extract_docx(content)

    # fallback: try utf-8 decode
    return content.decode("utf-8", errors="ignore")


def _extract_pdf(content: bytes) -> str:
    reader = PdfReader(io.BytesIO(content))
    parts = []
    for page in reader.pages:
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        if txt.strip():
            parts.append(txt)
    return "\n\n".join(parts)


def _extract_docx(content: bytes) -> str:
    doc = Document(io.BytesIO(content))
    parts = []
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text)
    return "\n".join(parts)
