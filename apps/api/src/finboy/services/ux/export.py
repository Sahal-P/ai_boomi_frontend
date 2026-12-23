"""A household's records as an Excel or CSV file (SCRUM-32; docs/next-ad-round/contract.md).

The file is made on request and never stored. It follows the Transactions page's filters, oldest
first, and holds only the household's own records. Payee names come from messages and statements,
so nothing in the file may run as a formula.
"""

import csv
from dataclasses import dataclass
from datetime import date
from io import BytesIO, StringIO
from typing import Literal
from uuid import UUID

import xlsxwriter
from sqlalchemy import select
from sqlalchemy.orm import Session

from finboy.core.clock import IST, today_ist
from finboy.db.models.ledger import Transaction
from finboy.services.money.engine import TransactionView, period_dates, transaction_views
from finboy.services.ux.records import RecordFilters, conditions_for
from finboy.services.ux.state import TaskError, lock_snapshot
from finboy.services.whatsapp.english import CATEGORY

MAX_ROWS = 10_000
Format = Literal["xlsx", "csv"]
MEDIA_TYPES: dict[Format, str] = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
}
COLUMNS = ("Date", "Details", "Category", "Money in", "Money out", "Added from", "Status")
WIDTHS = (13, 30, 26, 13, 13, 22, 14)
SOURCES = {
    "whatsapp_voice": "WhatsApp",
    "whatsapp_image": "WhatsApp photo",
    "manual_entry": "Website",
    "gpay_statement": "Google Pay statement",
    "gmail": "Gmail",
    "eml_upload": "Email file",
    "demo_mailbox": "Sample mailbox",
}
STATUSES = {
    "confirmed": "Counted",
    "needs_review": "To review",
    "rejected": "Rejected",
    "merged": "Merged",
    "failed": "Failed",
}


class ExportQuery(RecordFilters):
    format: Format = "xlsx"


@dataclass(frozen=True)
class ExportFile:
    data: bytes
    filename: str
    media_type: str
    count: int


@dataclass(frozen=True)
class Line:
    day: date
    details: str
    category: str
    in_minor: int | None
    out_minor: int | None
    source: str
    status: str


def make(session: Session, *, user_id: UUID, query: ExportQuery) -> ExportFile:
    lines = _lines(session, user_id, query)
    build = _xlsx if query.format == "xlsx" else _csv
    return ExportFile(
        data=build(lines),
        filename=f"{_name(query)}.{query.format}",
        media_type=MEDIA_TYPES[query.format],
        count=len(lines),
    )


def _lines(session: Session, user_id: UUID, query: ExportQuery) -> list[Line]:
    lock_snapshot(session, user_id)
    conditions = conditions_for(user_id, query)
    if query.status is None and query.scope != "unresolved":
        # Rejected and merged records never count, so they are left out unless asked for.
        conditions.append(Transaction.status.in_(("confirmed", "needs_review")))
    rows = list(
        session.scalars(
            select(Transaction)
            .where(*conditions)
            .order_by(Transaction.occurred_at, Transaction.id)
            .limit(MAX_ROWS + 1)
        )
    )
    if len(rows) > MAX_ROWS:
        raise TaskError("export_too_large")
    return [_line(view) for view in transaction_views(session, rows, user_id=user_id)]


def _line(view: TransactionView) -> Line:
    group = CATEGORY[view.category]
    own = view.personal_category
    # An entry without a payee is kept as "Unknown"; an empty cell says the same.
    unknown = "[address]" in view.merchant or view.merchant.casefold().startswith("unknown")
    counted = view.status != "confirmed" or view.kind != "transfer"
    return Line(
        day=view.occurred_at.astimezone(IST).date(),
        details="" if unknown else view.merchant,
        category=f"{own.name} ({group})" if own is not None else group,
        in_minor=view.amount_minor if view.direction == "in" else None,
        out_minor=view.amount_minor if view.direction == "out" else None,
        source=", ".join(SOURCES[source] for source in view.source_modes),
        status=STATUSES[view.status] if counted else "Own transfer",
    )


def _name(query: ExportQuery) -> str:
    if query.scope == "unresolved":
        return "finboy-to-review"
    if query.scope == "all" and query.period not in {"month", "range"}:
        return "finboy-all"
    start, end = period_dates(query.to_period(), today_ist())
    if query.period == "range":
        return f"finboy-{start.isoformat()}-to-{end.isoformat()}"
    return f"finboy-{start:%Y-%m}"


def _xlsx(lines: list[Line]) -> bytes:
    buffer = BytesIO()
    book = xlsxwriter.Workbook(
        buffer,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_numbers": False,
            "strings_to_urls": False,
        },
    )
    book.set_properties({"title": "FinBoy entries", "author": "FinBoy"})
    head = book.add_format({"bold": True, "bottom": 1})
    day = book.add_format({"num_format": "dd mmm yyyy", "align": "left"})
    rupees = book.add_format({"num_format": "#,##0.00"})
    sheet = book.add_worksheet("Entries")
    for column, (title, width) in enumerate(zip(COLUMNS, WIDTHS, strict=True)):
        sheet.set_column(column, column, width)
        sheet.write_string(0, column, title, head)
    for row, line in enumerate(lines, start=1):
        sheet.write_datetime(row, 0, line.day, day)
        sheet.write_string(row, 1, line.details)
        sheet.write_string(row, 2, line.category)
        for column, minor in ((3, line.in_minor), (4, line.out_minor)):
            if minor is not None:
                sheet.write_number(row, column, minor / 100, rupees)
        sheet.write_string(row, 5, line.source)
        sheet.write_string(row, 6, line.status)
    sheet.freeze_panes(1, 0)
    sheet.autofilter(0, 0, max(1, len(lines)), len(COLUMNS) - 1)
    book.close()
    return buffer.getvalue()


def _csv(lines: list[Line]) -> bytes:
    text = StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(COLUMNS)
    for line in lines:
        writer.writerow(
            [
                line.day.isoformat(),
                _plain(line.details),
                _plain(line.category),
                _rupees(line.in_minor),
                _rupees(line.out_minor),
                line.source,
                line.status,
            ]
        )
    # Excel reads the mark at the start as UTF-8, so Hindi and Malayalam names stay readable.
    return text.getvalue().encode("utf-8-sig")


def _plain(value: str) -> str:
    """A spreadsheet runs a CSV cell that starts like a formula; an apostrophe keeps it text."""
    risky = value.startswith(("\t", "\r")) or value.lstrip().startswith(("=", "+", "-", "@"))
    return f"'{value}" if risky else value


def _rupees(minor: int | None) -> str:
    return "" if minor is None else f"{minor // 100}.{minor % 100:02}"
