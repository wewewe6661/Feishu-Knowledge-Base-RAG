from __future__ import annotations

from pathlib import Path


def extract_text_from_bytes(file_name: str, content: bytes) -> str:
    suffix = Path(file_name).suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(content)
    if suffix in {".docx", ".doc"}:
        return _extract_docx(content)
    if suffix in {".txt", ".md", ".csv"}:
        return _decode_text(content)
    return _decode_text(content)


def _decode_text(content: bytes) -> str:
    for encoding in ("utf-8", "gb18030", "latin-1"):
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="ignore")


def _extract_pdf(content: bytes) -> str:
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("请先安装 PyMuPDF：pip install pymupdf") from exc

    text_parts: list[str] = []
    with fitz.open(stream=content, filetype="pdf") as doc:
        for page in doc:
            text_parts.append(page.get_text())
    return "\n".join(text_parts)


def _extract_docx(content: bytes) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise RuntimeError("请先安装 python-docx：pip install python-docx") from exc

    from io import BytesIO

    document = Document(BytesIO(content))
    return "\n".join(paragraph.text for paragraph in document.paragraphs)
