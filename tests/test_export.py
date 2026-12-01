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
                "booked": True,
            },
            {"transactionId": "0001", "amount": Decimal("0.000000000000001"), "booked": False},
            {"transactionId": "@example"},
        ],
    }
    raw = export_json([page])
    assert simplejson.loads(raw, use_decimal=True) == [page]
    assert b"-12.3400" in raw
    header, booked, pending, unknown = csv.reader(io.StringIO(export_csv([page]).decode()))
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
    ]
    assert pending[0] == booked[0]
    assert pending[4] == "0.000000000000001"
    assert pending[-1] == "pending"
    assert unknown == ["'@example", "", "", "", "", "", "", "", ""]
    assert list(csv.reader(io.StringIO(export_csv([page], booked_only=True).decode()))) == [
        header,
        booked,
    ]


def test_empty_csv_and_invalid_amount():
    assert export_csv([{"transactions": []}]).decode() == ",".join(CSV_COLUMNS) + "\r\n"
    with pytest.raises(ValueError, match="Invalid transaction amount"):
        export_csv([{"transactions": [{"amount": "=1+1"}]}])
