"""The Home Fund as an Excel file (docs/home-fund-round/contract.md): one month, from the same view
as the page and the chat, so the totals are the same and nothing private is in it. Made on request
and never stored."""

from io import BytesIO

import xlsxwriter

from finboy.services.funds.views import FundView
from finboy.services.whatsapp.english import CATEGORY

MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def filename(view: FundView) -> str:
    assert view.period is not None
    return f"finboy-home-fund-{view.period.start:%Y-%m}.xlsx"


def make(view: FundView) -> bytes:
    """Sheets: the month's totals, the money added, and the entries when the family shares them."""
    assert view.period is not None and view.balance is not None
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
    book.set_properties({"title": "FinBoy Home Fund", "author": "FinBoy"})
    head = book.add_format({"bold": True, "bottom": 1})
    bold = book.add_format({"bold": True})
    day = book.add_format({"num_format": "dd mmm yyyy", "align": "left"})
    rupees = book.add_format({"num_format": "#,##0.00"})
    strong = book.add_format({"num_format": "#,##0.00", "bold": True})

    sheet = book.add_worksheet("Home Fund")
    sheet.set_column(0, 0, 34)
    sheet.set_column(1, 1, 16)
    sheet.write_string(0, 0, f"Home Fund, {view.period.start:%B %Y}", bold)
    totals = (
        ("Added this month", view.period.added_minor, rupees),
        ("Spent this month", view.period.spent_minor, rupees),
        ("Left now", view.balance.left_minor, strong),
    )
    for row, (title, minor, shape) in enumerate(totals, start=2):
        sheet.write_string(row, 0, title)
        sheet.write_number(row, 1, minor / 100, shape)
    row = 6
    if view.period.categories:
        sheet.write_string(row, 0, "Spent on", head)
        sheet.write_string(row, 1, "Rupees", head)
        for item in view.period.categories:
            row += 1
            sheet.write_string(row, 0, CATEGORY[item.category])
            sheet.write_number(row, 1, item.amount_minor / 100, rupees)

    added = [
        item
        for item in view.topups
        if not item.waiting and view.period.start <= item.day <= view.period.end
    ]
    sheet = book.add_worksheet("Money added")
    for column, (title, width) in enumerate(
        (("Date", 14), ("Rupees", 14), ("Sent as", 16), ("Added by", 22))
    ):
        sheet.set_column(column, column, width)
        sheet.write_string(0, column, title, head)
    names = {True: view.my_name or "You", False: view.other_name or "The other person"}
    for row, item in enumerate(sorted(added, key=lambda item: item.day), start=1):
        sheet.write_datetime(row, 0, item.day, day)
        sheet.write_number(row, 1, item.amount_minor / 100, rupees)
        sheet.write_string(row, 2, item.foreign or "")
        sheet.write_string(row, 3, names[item.mine])

    if view.entries is not None:
        sheet = book.add_worksheet("Spending")
        for column, (title, width) in enumerate(
            (("Date", 14), ("Details", 30), ("Category", 24), ("Rupees", 14))
        ):
            sheet.set_column(column, column, width)
            sheet.write_string(0, column, title, head)
        for row, entry in enumerate(reversed(view.entries), start=1):
            sheet.write_datetime(row, 0, entry.day, day)
            sheet.write_string(row, 1, entry.payee or "")
            sheet.write_string(row, 2, CATEGORY[entry.category])
            amount = -entry.amount_minor if entry.money_back else entry.amount_minor
            sheet.write_number(row, 3, amount / 100, rupees)
    book.close()
    return buffer.getvalue()
