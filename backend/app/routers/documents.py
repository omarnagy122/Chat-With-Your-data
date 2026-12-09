"""Uploading documents, the list of what one user has, and renaming or deleting one."""
import hashlib
import io
import uuid
from pathlib import Path
from typing import Optional

import openpyxl
import pdfplumber
import xlrd
from fastapi import APIRouter, Depends, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import rag_service
from ..config import ACCEPTED_UPLOAD_SUFFIXES, DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE, MAX_UPLOAD_BYTES
from ..deps import get_db, current_user
from ..models import Document, User
from ..schemas import DocumentOut, DocumentPatch, Page

router = APIRouter(prefix="/documents", tags=["documents"])


NO_TEXT_MESSAGE = ("that file has no readable text; if it is a scan, run OCR on it first and "
                   "upload the result")
UNREADABLE_MESSAGE = "that file could not be read; it may be corrupt or password protected"


def _has_text(name: str, payload: bytes) -> bool:
    """True when the file holds at least one non-whitespace character.

    This mirrors the text rule in rag/corpus.py (a PDF page counts when extract_text() is not
    blank; a spreadsheet counts when a cell is not blank) and must stay in step with it. It reads
    the bytes in memory, so it needs no rag package and writes nothing.
    """
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        with pdfplumber.open(io.BytesIO(payload)) as pdf:
            return any((page.extract_text() or "").strip() for page in pdf.pages)
    if suffix == ".xlsx":
        book = openpyxl.load_workbook(io.BytesIO(payload), read_only=True)
        try:
            return any(cell is not None and str(cell).strip()
                       for sheet in book.worksheets
                       for row in sheet.iter_rows(values_only=True) for cell in row)
        finally:
            book.close()
    book = xlrd.open_workbook(file_contents=payload)
    return any(str(cell).strip() for sheet in book.sheets()
               for index in range(sheet.nrows) for cell in sheet.row_values(index))


def _unusable(name: str, payload: bytes) -> Optional[str]:
    """The 422 message for a file with no text or one that cannot be opened, else None."""
    try:
        return None if _has_text(name, payload) else NO_TEXT_MESSAGE
    except Exception:  # corrupt, encrypted or not really that format
        return UNREADABLE_MESSAGE


def _owned(db: Session, user: User, document_id: uuid.UUID) -> Document:
    """The document, if it belongs to this user; 404 otherwise."""
    row = db.get(Document, document_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="no such document")
    return row


UPLOAD_DESCRIPTION = (
    "Upload one file as multipart form data in the field named `file`. Accepted types, matched "
    "on the lowercased file name suffix: " + ", ".join(ACCEPTED_UPLOAD_SUFFIXES) + ". Any other "
    "type is rejected with 415 before anything is read or stored. Largest file: "
    + str(MAX_UPLOAD_BYTES // (1024 * 1024)) + " MiB (413). The same file twice for one user is "
    "409. A file with no readable text (for example a scan: run OCR first) or one that cannot be "
    "opened is rejected with 422 and nothing is stored. The response is 201 with `status` set to "
    "`ingested`, or `failed` when the index could not be built (the file and row are kept)."
)

LIST_DESCRIPTION = (
    "One page of this user's files, newest first. `limit` is 1 to "
    + str(MAX_PAGE_SIZE) + " (default " + str(DEFAULT_PAGE_SIZE) + "), `offset` counts from 0. The "
    "answer carries `total`, the number of files the whole list holds, and `has_more`, so the next "
    "page is `offset + limit`."
)

RENAME_DESCRIPTION = (
    "Rename one stored file. The extension has to stay the same: the index decides what it can read "
    "by suffix, so changing it would quietly drop the file out of the index. A name that is empty, "
    "holds a path separator, or already belongs to another of this user's files is refused (422, "
    "409). The next question rebuilds the index, so citations carry the new name."
)

DELETE_DESCRIPTION = (
    "Delete one stored file: the row and the bytes on disk, and the cached index is dropped so the "
    "next question rebuilds without it. Answers already given keep their citations."
)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=DocumentOut,
             description=UPLOAD_DESCRIPTION,
             responses={409: {"description": "that file is already uploaded"},
                        413: {"description": "file is too large"},
                        415: {"description": "unsupported file type"},
                        422: {"description": "no readable text, or the file could not be read"}})
async def upload(file: UploadFile, user: User = Depends(current_user),
                 db: Session = Depends(get_db)) -> DocumentOut:
    """Store one file, then rebuild the user's index with it included."""
    name = Path(file.filename or "").name
    if not name.lower().endswith(ACCEPTED_UPLOAD_SUFFIXES):
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            detail="unsupported file type; accepted types are "
                                   + ", ".join(ACCEPTED_UPLOAD_SUFFIXES))
    payload = await file.read()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail="file is too large")
    digest = hashlib.sha256(payload).hexdigest()
    existing = db.execute(select(Document).where(Document.user_id == user.id,
                                                 Document.sha256 == digest)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="that file is already uploaded")
    problem = _unusable(name, payload)
    if problem is not None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=problem)
    target = rag_service.documents_dir(str(user.id)) / f"{digest[:12]}-{name}"
    target.write_bytes(payload)
    document = Document(user_id=user.id, filename=name,
                        mime=file.content_type or "application/octet-stream",
                        bytes=len(payload), sha256=digest, status="uploaded")
    db.add(document)
    db.commit()
    try:
        rag_service.ingest(str(user.id))
        document.status = "ingested"
    except Exception:  # the row stays visible with the status the index attempt ended in
        document.status = "failed"
    db.commit()
    return DocumentOut.model_validate(document)


@router.get("", response_model=Page[DocumentOut], description=LIST_DESCRIPTION)
def list_documents(limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE,
                                      description="how many files this page holds"),
                   offset: int = Query(default=0, ge=0,
                                       description="how many files to skip, counted from the newest"),
                   user: User = Depends(current_user),
                   db: Session = Depends(get_db)) -> Page[DocumentOut]:
    """One page of this user's documents, newest first, with the size of the whole list."""
    mine = Document.user_id == user.id
    total = db.execute(select(func.count()).select_from(Document).where(mine)).scalar_one()
    rows = db.execute(select(Document).where(mine)
                      .order_by(Document.created_at.desc(), Document.id.desc())
                      .limit(limit).offset(offset)).scalars().all()
    items = [DocumentOut.model_validate(row) for row in rows]
    return Page[DocumentOut](items=items, total=total, limit=limit, offset=offset,
                             has_more=offset + len(items) < total)


@router.patch("/{document_id}", response_model=DocumentOut, description=RENAME_DESCRIPTION,
              responses={409: {"description": "another file of this user has that name"},
                         422: {"description": "empty, a path, or a different extension"}})
def rename(document_id: uuid.UUID, body: DocumentPatch, user: User = Depends(current_user),
           db: Session = Depends(get_db)) -> DocumentOut:
    """Rename one stored file, on disk and in the row, and drop the cached index."""
    row = _owned(db, user, document_id)
    name = body.filename.strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="a file name cannot be empty or contain a path")
    old_suffix, new_suffix = Path(row.filename).suffix, Path(name).suffix
    if old_suffix.lower() != new_suffix.lower():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail=f"a rename keeps the file's extension ({old_suffix or 'none'})")
    if name == row.filename:
        return DocumentOut.model_validate(row)
    directory = rag_service.documents_dir(str(user.id))
    source = directory / f"{row.sha256[:12]}-{row.filename}"
    target = directory / f"{row.sha256[:12]}-{name}"
    if target.exists():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="a file with that name is already here")
    if source.exists():  # a row from an earlier build may have no file behind it
        source.rename(target)
    row.filename = name
    db.commit()
    # The index names every chunk after the file it came from, so the cached app has to go: the next
    # question rebuilds it, the same full rebuild an upload does.
    rag_service.forget(str(user.id))
    return DocumentOut.model_validate(row)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT,
               description=DELETE_DESCRIPTION,
               responses={204: {"description": "deleted"}})
def delete(document_id: uuid.UUID, user: User = Depends(current_user),
           db: Session = Depends(get_db)) -> Response:
    """Delete one stored file and its bytes, then drop the cached index."""
    row = _owned(db, user, document_id)
    for path in rag_service.documents_dir(str(user.id)).glob(f"{row.sha256[:12]}-*"):
        path.unlink()  # a failure here leaves the row alone: nothing half-deleted
    db.delete(row)
    db.commit()
    rag_service.forget(str(user.id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
