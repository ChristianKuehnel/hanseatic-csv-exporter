"""Serialize transaction pages without mutating the bank data."""

import csv
import re
from datetime import date, time
from decimal import Decimal
from io import StringIO

import simplejson

CSV_COLUMNS = (
    "transaction_id",
    "booking_date",
    "transaction_date",
    "transaction_time",
    "amount",
    "currency",
    "description",
    "recipient_name",
    "status",
    "credit_debit_key",
    "mcc",
    "foreign_amount",
    "transaction_type",
)


def _classify(row):
    """Derive a human-friendly transaction type from the bank's classification."""
    key = row.get("creditDebitKey") or ""
    if key == "LS-EINZUG":
        return "settlement"
    amount = row.get("amount")
    if amount is not None:
        try:
            numeric = float(amount) if not isinstance(amount, Decimal) else float(amount)
            if numeric > 0:
                return "card_refund"
            if numeric == 0:
                return "pending_authorisation"
        except (ValueError, OverflowError):
            pass
    return "card_transaction"


def export_json(pages):
    """Return UTF-8 bytes containing the unchanged page data in a JSON array."""
    return (
        simplejson.dumps(
            list(pages), use_decimal=True, ensure_ascii=False, allow_nan=False, indent=2
        )
        + "\n"
    ).encode("utf-8")


def _text(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str):
        return ""
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _date(value):
    if not isinstance(value, str):
        return ""
    try:
        if match := re.fullmatch(r"([0-9]{2})\.([0-9]{2})\.([0-9]{4})", value):
            day, month, year = map(int, match.groups())
            return date(year, month, day).isoformat()
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return date.fromisoformat(value).isoformat()
    except ValueError:
        pass
    return ""


def _time(value):
    if isinstance(value, str) and re.fullmatch(
        r"[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]+)?)?(?:Z|[+-][0-9]{2}:[0-9]{2})?", value
    ):
        try:
            time.fromisoformat(value)
        except ValueError:
            return ""
        return value
    return ""


def _amount(value):
    if value is None:
        return ""
    if isinstance(value, float):
        value = Decimal(str(value))
    if isinstance(value, str) and re.fullmatch(
        r"[+-]?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value
    ):
        value = Decimal(value)
    if type(value) is int:
        return str(value)
    if (
        isinstance(value, Decimal)
        and value.is_finite()
        and abs(value.adjusted()) <= 1000
        and abs(value.as_tuple().exponent) <= 1000
    ):
        return format(value, "f")
    raise ValueError("Invalid transaction amount.")


def export_csv(pages, *, booked_only=False):
    """Return UTF-8 CSV bytes; optionally keep only explicitly booked records."""
    out = StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    for page in pages:
        for row in page["transactions"]:
            booked = row.get("booked")
            if booked_only and booked is not True:
                continue
            writer.writerow(
                (
                    _text(row.get("transactionId")),
                    _date(row.get("date")),
                    _date(row.get("transactionDate")),
                    _time(row.get("transactionTime")),
                    _amount(row.get("amount")),
                    _text(row.get("currencyCode")),
                    _text(row.get("description")),
                    _text(row.get("recipientName")),
                    "booked" if booked is True else "pending" if booked is False else "",
                    _text(row.get("creditDebitKey")),
                    _text(row.get("mcc")),
                    _text(row.get("foreignAmount")),
                    _classify(row),
                )
            )
    return out.getvalue().encode("utf-8")
