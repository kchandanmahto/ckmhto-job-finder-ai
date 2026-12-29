from pathlib import Path
from pypdf import PdfReader
from docx import Document


MAX_RESUME_BYTES=10*1024*1024


def extract_resume_text(file_name,file_bytes):
    if len(file_bytes)>MAX_RESUME_BYTES:
        raise ValueError("Resume exceeds the 10 MB limit")
    suffix=Path(file_name).suffix.lower()
    if suffix==".pdf":
        import io
        reader=PdfReader(io.BytesIO(file_bytes))
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if suffix==".docx":
        import io
        document=Document(io.BytesIO(file_bytes))
        parts=[p.text for p in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(parts).strip()
    if suffix in {".txt",".md"}:
        return file_bytes.decode("utf-8",errors="replace").strip()
    raise ValueError("Unsupported resume format. Use PDF, DOCX, TXT, or MD.")
