"""The Excel and CSV files themselves, and the route's contract (SCRUM-32)."""

import csv
import io
import json
import logging
from datetime import date
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from finboy.api.v1 import exports
from finboy.core.logging import JsonFormatter
from finboy.services.ux import export
from finboy.services.ux.state import TaskError
from sqlalchemy.exc import OperationalError

LINES = [
    export.Line(
        date(2026, 12, 1), "രമേശ്", "kuri (Investments)", None, 50000, "WhatsApp", "Counted"
    ),
    export.Line(
        date(2026, 12, 2), "=1+1", "Other income", 123456, None, "Google Pay statement", "To review"
    ),
    export.Line(date(2026, 12, 3), "", "Food & dining", None, 2000, "Website", "Own transfer"),
]
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheet(data: bytes) -> list[list[tuple[str, str]]]:
    """Every row's cells as (type, value); text cells point into the shared strings."""
    with ZipFile(io.BytesIO(data)) as book:
        assert not any("externalLink" in name for name in book.namelist())
        shared = [
            "".join(part.text or "" for part in item.iter(f"{MAIN}t"))
            for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))
        ]
        rows = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml")).iter(f"{MAIN}row")
        return [
            [
                (
                    "formula"
                    if cell.find(f"{MAIN}f") is not None
                    else "text"
                    if cell.get("t") == "s"
                    else "number",
                    shared[int(cell.findtext(f"{MAIN}v"))]
                    if cell.get("t") == "s"
                    else cell.findtext(f"{MAIN}v"),
                )
                for cell in row
            ]
            for row in rows
        ]


def test_the_excel_file_has_real_dates_and_numbers_and_no_formulas() -> None:
    head, first, second, third = sheet(export._xlsx(LINES))
    assert [value for _, value in head] == list(export.COLUMNS)
    # 1 December 2026 as Excel counts days; an empty side of the entry has no cell.
    assert first[0] == ("number", "46357")
    assert first[1:4] == [("text", "രമേശ്"), ("text", "kuri (Investments)"), ("number", "500")]
    assert second[1] == ("text", "=1+1") and second[3] == ("number", "1234.56")
    assert third[1] == ("text", "") and third[-1] == ("text", "Own transfer")
    assert all(kind != "formula" for row in (first, second, third) for kind, _ in row)


def test_the_csv_file_reads_as_utf8_and_keeps_formulas_as_text() -> None:
    data = export._csv(LINES)
    assert data.startswith(b"\xef\xbb\xbf")  # Excel needs the mark to read Malayalam and Hindi
    rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    assert rows[0] == list(export.COLUMNS)
    assert rows[1] == [
        "2026-12-01", "രമേശ്", "kuri (Investments)", "", "500.00", "WhatsApp", "Counted"
    ]  # fmt: skip
    assert rows[2][1] == "'=1+1" and rows[2][3] == "1234.56"
    assert rows[3][1] == ""  # no payee is an empty cell, not an apostrophe


@pytest.mark.parametrize("name", ["=A1", "+91 shop", "-shop", "@shop", "\tshop", "\rshop", " =A1"])
def test_a_name_that_starts_like_a_formula_is_kept_as_text(name) -> None:
    assert export._plain(name) == f"'{name}"
    assert export._plain("Shop = 1") == "Shop = 1" and export._plain("") == ""


@pytest.mark.parametrize(
    ("query", "name"),
    [
        ({"period": "month", "year": 2026, "month": 11}, "finboy-2026-11"),
        (
            {"period": "range", "start": "2026-11-05", "end": "2026-12-04"},
            "finboy-2026-11-05-to-2026-12-04",
        ),
        ({"scope": "all"}, "finboy-all"),
        ({"scope": "all", "period": "month", "year": 2026, "month": 11}, "finboy-2026-11"),
        ({"scope": "unresolved"}, "finboy-to-review"),
    ],
)
def test_the_file_is_named_for_its_time(query, name) -> None:
    assert export._name(export.ExportQuery(**query)) == name


@pytest.mark.anyio
async def test_the_route_sends_a_private_download_and_logs_only_a_count(
    client, monkeypatch, caplog
) -> None:
    asked = []

    def make(_session, *, user_id, query):
        asked.append((user_id, query))
        return export.ExportFile(b"PK synthetic", "finboy-2026-12.xlsx", "application/test", 24)

    monkeypatch.setattr(exports.export, "make", make)
    with caplog.at_level(logging.INFO, logger=exports.__name__):
        response = await client.get("/api/v1/exports?q=Ramesh&category=groceries")
    assert response.status_code == 200 and response.content == b"PK synthetic"
    assert response.headers["content-disposition"] == 'attachment; filename="finboy-2026-12.xlsx"'
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    ((_, query),) = asked
    assert (query.format, query.q, query.category) == ("xlsx", "Ramesh", "groceries")
    (event,) = [record for record in caplog.records if record.msg == "records.exported"]
    logged = json.loads(JsonFormatter().format(event))
    assert (logged["stage"], logged["count"]) == ("xlsx", 24)
    assert "Ramesh" not in json.dumps(logged)


@pytest.mark.anyio
@pytest.mark.parametrize(
    "path",
    [
        "/exports?format=pdf",
        "/exports?limit=50",
        "/exports?user_id=private-input",
        "/exports?category=unknown",
        "/exports?period=range&start=2020-01-01&end=2026-01-01",
    ],
)
async def test_bad_requests_are_refused_without_reading_records(client, session, path) -> None:
    response = await client.get("/api/v1" + path)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "private" not in response.text
    session.scalars.assert_not_called()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("failure", "status", "code"),
    [
        (TaskError("export_too_large"), 413, "export_too_large"),
        (OperationalError("private-sql", {}, Exception("private")), 503, "database_unavailable"),
    ],
)
async def test_failures_are_plain_and_redacted(client, monkeypatch, failure, status, code) -> None:
    def fail(*_args, **_kwargs):
        raise failure

    monkeypatch.setattr(exports.export, "make", fail)
    response = await client.get("/api/v1/exports")
    assert (response.status_code, response.json()["error"]["code"]) == (status, code)
    assert response.headers["cache-control"] == "no-store" and "private" not in response.text
