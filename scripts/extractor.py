import re
from pathlib import Path


def _table_to_bullets(rows: list[list[str]]) -> str:
    bullets = []
    for row in rows:
        cleaned = [cell.strip() for cell in row if str(cell).strip()]
        if len(cleaned) >= 2:
            bullets.append("- " + " | ".join(cleaned))
    return "\n".join(bullets)


def extract_text_from_pdf(pdf_path: Path) -> str:
    try:
        import fitz

        doc = fitz.open(pdf_path)
        pages = []
        for index, page in enumerate(doc, start=1):
            try:
                text = (page.get_text("text") or "").strip()
                tables = []
                try:
                    found_tables = page.find_tables()
                    for table in found_tables.tables:
                        extracted = table.extract()
                        if extracted:
                            tables.append("Table summary:\n" + _table_to_bullets(extracted))
                except Exception:
                    pass
                combined = "\n\n".join([part for part in [text, *tables] if part.strip()])
                if combined:
                    pages.append(f"## Page {index}\n{combined}")
            except Exception:
                pages.append(f"## Page {index}\n[Skipped unreadable page]")
        if pages:
            return "\n\n".join(pages)
    except Exception:
        pass

    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    pages = []
    for index, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(f"## Page {index}\n{text}")
    return "\n\n".join(pages)


def extract_text_from_docx(docx_path: Path) -> str:
    from docx import Document

    doc = Document(str(docx_path))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        table_text = _table_to_bullets(rows)
        if table_text:
            parts.append("Table summary:\n" + table_text)
    return "\n".join(parts)


def normalize_text(raw_text: str) -> str:
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(?<=[a-zA-Z])-\n(?=[a-zA-Z])", "", text)
    text = re.sub(r" +\n", "\n", text)
    return text.strip()


def read_source_text(input_path: Path) -> str:
    suffix = input_path.suffix.lower()
    if suffix == ".pdf":
        return normalize_text(extract_text_from_pdf(input_path))
    if suffix == ".docx":
        return normalize_text(extract_text_from_docx(input_path))
    raise ValueError(f"Unsupported input type: {input_path.suffix}")
