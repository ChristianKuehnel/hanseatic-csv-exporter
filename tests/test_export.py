import csv
import io
from decimal import Decimal

import pytest
import simplejson

from hanseatic_export.export import CSV_COLUMNS, export_csv, export_json


def test_lossless_json_and_stable_csv():
    page = {
        "more": False,
        "future": {"number": Decimal("12.000000000000001")},
        "transactions": [
            {
                "transactionId": "0001",
                "date": "04.03.2026",
                "transactionDate": "03.03.2026",
                "transactionTime": "09:15:27.123456789",
                "amount": Decimal("-12.3400"),
                "description": 'Café, "Nord"\nnext',
                "recipientName": "  =1+1",
                "creditDebitKey": "KARTEN-UMS.",
                "mcc": "5999",
                "foreignAmount": "14,50 EUR",
                "booked": True,
            },
            {
                "transactionId": "0001",
                "amount": Decimal("5.000000000000001"),
                "booked": False,
                "creditDebitKey": "KARTEN-UMS.",
            },
            {"transactionId": "@example"},
        ],
    }
    raw = export_json([page])
    assert simplejson.loads(raw, use_decimal=True) == [page]
    assert b"-12.3400" in raw
    rows = list(csv.reader(io.StringIO(export_csv([page]).decode())))
    header = rows[0]
    booked, pending, unknown = rows[1], rows[2], rows[3]
    assert tuple(header) == CSV_COLUMNS
    assert booked == [
        "0001",
        "2026-03-04",
        "2026-03-03",
        "09:15:27.123456789",
        "-12.3400",
        "",
        'Café, "Nord"\nnext',
        "'  =1+1",
        "booked",
        "KARTEN-UMS.",
        "5999",
        "14,50 EUR",
        "card_transaction",
    ]
    assert pending[0] == booked[0]
    assert pending[4] == "5.000000000000001"
    assert pending[-1] == "card_refund"  # positive amount → refund
    assert unknown == ["'@example", "", "", "", "", "", "", "", "", "", "", "", "card_transaction"]
    # booked_only keeps settled rows only; pending and unknown (no booked flag) are excluded
    assert list(csv.reader(io.StringIO(export_csv([page], booked_only=True).decode()))) == [
        header,
        booked,
    ]


def test_empty_csv_and_invalid_amount():
    assert export_csv([{"transactions": []}]).decode() == ",".join(CSV_COLUMNS) + "\r\n"
    with pytest.raises(ValueError, match="Invalid transaction amount"):
        export_csv([{"transactions": [{"amount": "=1+1"}]}])


def test_settlement_row_classification():
    page = {
        "transactions": [
            {
                "transactionId": "",
                "date": "30.09.2026",
                "transactionDate": "30.09.2026",
                "amount": 146.53,
                "creditDebitKey": "LS-EINZUG",
                "description": "Kartenabrechnung 09/2026 Hanseatic Bank",
                "recipientName": "Mustermann Max",
                "recipientIban": "DE00000000000000000000",
                "creditorID": "DE00ZZZ0000000000000",
                "mandateReference": "HB-A-000000-000",
                "booked": True,
            },
        ],
    }
    rows = list(csv.reader(io.StringIO(export_csv([page]).decode())))
    header, row = rows[0], rows[1]
    assert tuple(header) == CSV_COLUMNS
    assert row[12] == "settlement"
    assert row[9] == "LS-EINZUG"  # credit_debit_key
    assert row[8] == "booked"


def test_pending_authorisation_classification():
    page = {
        "transactions": [
            {
                "transactionId": "111",
                "amount": 0,
                "creditDebitKey": "KARTEN-UMS.",
                "booked": False,
            },
        ],
    }
    rows = list(csv.reader(io.StringIO(export_csv([page]).decode())))
    assert rows[1][12] == "pending_authorisation"
