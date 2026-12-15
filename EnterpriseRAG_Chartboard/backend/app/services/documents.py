from io import BytesIO
from pathlib import PurePath

import fitz
import pandas as pd
from docx import Document as WordDocument
from fastapi import HTTPException, UploadFile


async def extract_text(upload: UploadFile) -> tuple[str, str]:
    filename = PurePath(upload.filename or "").name
    extension = PurePath(filename).suffix.lower()
    if extension not in {".pdf", ".docx", ".xlsx"}:
        raise HTTPException(status_code=415, detail="Only PDF, DOCX, and XLSX files are supported")
    raw = await upload.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    try:
        if extension == ".pdf":
            with fitz.open(stream=raw, filetype="pdf") as pdf:
                text = "\n".join(page.get_text() for page in pdf)
        elif extension == ".docx":
            document = WordDocument(BytesIO(raw))
            text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        else:
            workbook = pd.read_excel(BytesIO(raw), sheet_name=None, dtype=str)
            text = "\n\n".join(f"Sheet: {name}\n{frame.fillna('').to_csv(index=False)}" for name, frame in workbook.items())
    except Exception as exc:
        raise HTTPException(status_code=400, detail="File could not be parsed") from exc
    if not text.strip():
        raise HTTPException(status_code=422, detail="No extractable text found in file")
    return filename, text
