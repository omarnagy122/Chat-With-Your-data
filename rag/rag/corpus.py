"""Ingestion: read the files a caller points at, and describe what they contain.

Nothing here knows which corpus it is reading. The caller supplies a directory; every PDF becomes
page-located chunks, every spreadsheet sheet becomes a table, and the table names come from the
sheets themselves.
"""
import os
import re
from dataclasses import dataclass, field

import pandas as pd
import pdfplumber
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import Config
from .constants import CATALOG_SAMPLE_ROWS, CHUNK_OVERLAP, CHUNK_SIZE

SPREADSHEET_SUFFIXES = (".xlsx", ".xls")
CORPUS_SUFFIXES = (".pdf",) + SPREADSHEET_SUFFIXES

SPLITTER = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP,
                                          separators=["\n\n", "\n", ". ", " ", ""])


@dataclass(frozen=True)
class Corpus:
    """Everything ingestion produced, and the descriptions the prompts read."""
    paths: list[str]
    pages: list[Document]
    chunks: list[Document]
    tables: dict[str, pd.DataFrame]
    table_sheets: dict[str, str]
    table_name: str
    table_sheet: str
    table_source: str
    table_rows: int
    sample_text: str
    catalog: str
    skipped: list[str] = field(default_factory=list)


def discover(directory: str) -> list[str]:
    """Every PDF and spreadsheet in the directory, in name order. Nothing else is touched."""
    if not os.path.isdir(directory):
        raise FileNotFoundError(f"corpus directory not found: {directory}")
    names = sorted(n for n in os.listdir(directory) if n.lower().endswith(CORPUS_SUFFIXES))
    return [os.path.join(directory, n) for n in names]


def document_id(path: str) -> str:
    """A short stable id from the file name, used as the document_id filter value."""
    stem = os.path.splitext(os.path.basename(path))[0].lower()
    return re.sub(r"[^a-z0-9]+", "-", stem).strip("-")[:40]


def load_pdf(path: str, user_id: str) -> list[Document]:
    """One Document per page, so a chunk's location is the page it came from."""
    with pdfplumber.open(path) as pdf:
        pages = [(number, page.extract_text() or "") for number, page in enumerate(pdf.pages, start=1)]
    name, doc_id = os.path.basename(path), document_id(path)
    return [Document(page_content=text,
                     metadata={"user_id": user_id, "document_id": doc_id, "document_name": name,
                               "location_kind": "page", "location": str(number)})
            for number, text in pages if text.strip()]


def load_tables(paths: list[str]) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    """Every sheet of every spreadsheet, keyed by a table name derived from the sheet name. Returns the
    tables and, for each table, the sheet name as the file spells it."""
    tables: dict[str, pd.DataFrame] = {}
    sheets: dict[str, str] = {}
    for path in paths:
        if not path.lower().endswith(SPREADSHEET_SUFFIXES):
            continue
        for sheet, frame in pd.read_excel(path, sheet_name=None).items():
            table = re.sub(r"[^a-z0-9_]+", "_", str(sheet).strip().lower()).strip("_") or "sheet"
            tables[table], sheets[table] = frame, str(sheet)
    return tables, sheets


def split_pages(pages: list[Document]) -> list[Document]:
    """The one chunker: the configured window over each page, with a stable chunk id."""
    chunks = SPLITTER.split_documents(pages)
    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = index
        chunk.metadata["chunk_id"] = f"{chunk.metadata['document_id']}:{index}"
    return chunks


def build_catalog(paths: list[str], tables: dict[str, pd.DataFrame]) -> str:
    """The one-line-per-source description the router reads."""
    lines = []
    for path in paths:
        name = os.path.basename(path)
        if name.lower().endswith(".pdf"):
            lines.append(f"- {name} (pdf): document text, one chunk per page")
        elif name.lower().endswith(SPREADSHEET_SUFFIXES):
            for table, frame in tables.items():
                lines.append(f"- {table} (xlsx table from {name}): columns {', '.join(map(str, frame.columns))}")
    return "\n".join(lines)


def ingest_corpus(directory: str, config: Config) -> Corpus:
    """Read every supported file in the directory and return the corpus. No file name is assumed and
    no sheet name is hardcoded: an empty directory gives an empty corpus."""
    paths = discover(directory)
    pages = [page for path in paths if path.lower().endswith(".pdf")
             for page in load_pdf(path, config.user_id)]
    chunks = split_pages(pages)
    tables, table_sheets = load_tables(paths)
    table_name = next(iter(tables), "")                 # the table the SQL route answers from
    table_sheet = table_sheets.get(table_name, "")      # its sheet name as the file spells it
    table_source = next((os.path.basename(p) for p in paths if table_name and
                         p.lower().endswith(SPREADSHEET_SUFFIXES)), "")
    table_rows = len(tables[table_name]) if table_name else 0
    sample_text = (tables[table_name].head(CATALOG_SAMPLE_ROWS).to_string(index=False)
                   if table_name else "")
    return Corpus(paths=paths, pages=pages, chunks=chunks, tables=tables, table_sheets=table_sheets,
                  table_name=table_name, table_sheet=table_sheet, table_source=table_source,
                  table_rows=table_rows, sample_text=sample_text,
                  catalog=build_catalog(paths, tables),
                  skipped=[os.path.basename(p) for p in paths
                           if not p.lower().endswith(CORPUS_SUFFIXES)])
