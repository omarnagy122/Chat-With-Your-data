"""The SQL route: one guarded read-only statement against the corpus tables, and nothing else.

DuckDB with external access off is the engine. There is no second engine behind it: a deployment that
cannot run DuckDB fails loudly instead of quietly answering from a different database.
"""
import re
from typing import Any

from .constants import SQL_ROW_LIMIT
from .corpus import Corpus

FORBIDDEN_SQL = re.compile(r"\b(insert|update|delete|drop|alter|create|attach|detach|copy|pragma|install|"
                           r"load|export|import|truncate|grant)\b", re.I)


def build_db(corpus: Corpus) -> Any:
    """A connection holding every table the corpus loaded.

    Second layer, after guard_sql: the connection may not touch the file system or the network, so
    read_csv, read_text, glob and INSTALL are refused by DuckDB itself. Each table is registered from
    the DataFrame already in memory; no CSV file is written.
    """
    import duckdb
    con = duckdb.connect(config={"enable_external_access": False})
    for name, frame in corpus.tables.items():
        con.register("frame", frame)
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM frame")
        con.unregister("frame")
    # The setting cannot be changed while the database is running; lock it so no statement can try.
    con.execute("SET lock_configuration=true")
    return con


def schema_text(corpus: Corpus) -> str:
    """The table, its columns and their types, and a few sample rows: what the SQL writer is shown."""
    if not corpus.table_name:
        return ""
    frame = corpus.tables[corpus.table_name]
    columns = ", ".join(f"{column} {dtype}" for column, dtype in frame.dtypes.astype(str).items())
    return f"Table {corpus.table_name}: {columns}.\nSample rows:\n{corpus.sample_text}"


def guard_sql(sql: str) -> str:
    """One read-only statement, or a ValueError saying which rule it broke. Adds a row limit when the
    query has none, so a generated query cannot return the whole table."""
    s = (sql or "").strip().rstrip(";").strip()
    if not s:
        raise ValueError("empty query")
    if ";" in s:
        raise ValueError("one statement only")
    if not re.match(r"(?is)^(select|with)\b", s):
        raise ValueError("read-only queries only")
    if FORBIDDEN_SQL.search(s):
        raise ValueError("forbidden keyword in generated SQL")
    return s if re.search(r"(?i)\blimit\b", s) else f"{s} LIMIT {SQL_ROW_LIMIT}"


def exec_sql(con: Any, sql: str) -> tuple[list[str], list[tuple]]:
    """Run one guarded query: its column names and its rows. Raises whatever the engine raises."""
    cur = con.execute(guard_sql(sql))
    return [d[0] for d in cur.description], [tuple(r) for r in cur.fetchall()]
