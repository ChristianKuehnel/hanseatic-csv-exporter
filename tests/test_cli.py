import csv
import io
import json
import os
import stat
import sys

import pytest
from conftest import PAGE, PASSWORD, USER, accounts, login, page

from hanseatic_export.cli import main


class Terminal(io.StringIO):
    def isatty(self):
        return True


@pytest.fixture
def terminal(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", Terminal(USER + "\n2\n"))
    monkeypatch.setattr("getpass.getpass", lambda prompt, stream: PASSWORD)
    return tmp_path


def test_default_writes_both_from_one_retrieval(http, terminal, capsys):
    login(http)
    accounts(http, ("456", "123"))
    tx = {"transactionId": "example", "amount": -15, "booked": False, "future": {"key": None}}
    page(http, 1, [tx], moreWithSCA=True, unknown="kept")
    assert main([]) == 0
    with (terminal / "transactions.csv").open(newline="", encoding="utf-8") as file:
        assert list(csv.DictReader(file))[0]["amount"] == "-15"
    assert json.loads((terminal / "transactions.json").read_bytes()) == [
        {"transactions": [tx], "moreWithSCA": True, "unknown": "kept"}
    ]
    assert len(http.calls) == 5
    if os.name == "posix":
        for path in terminal.iterdir():
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
    out, err = capsys.readouterr()
    assert not out
    assert "Select account" in err and "History limited" in err
    assert PASSWORD not in err and "user-fake" not in err


def test_stdout_is_json_only(http, terminal, capsys):
    login(http)
    accounts(http)
    page(http, 1)
    assert main(["--json", "--output", "-"]) == 0
    out, err = capsys.readouterr()
    assert json.loads(out) == [{"transactions": []}]
    assert "Login ID" in err
    assert list(terminal.iterdir()) == []


def test_amount_precision_survives_http_and_both_exports(http, terminal):
    login(http)
    accounts(http)
    amount = "-12.340000000000000001"
    http.get(PAGE, body='{"transactions":[{"amount":' + amount + "}]}")
    assert main([]) == 0
    assert amount in (terminal / "transactions.json").read_text()
    assert (
        next(csv.DictReader((terminal / "transactions.csv").read_text().splitlines()))["amount"]
        == amount
    )


def test_existing_output_fails_before_login(http, terminal, capsys):
    existing = terminal / "transactions.json"
    existing.write_text("unchanged")
    assert main([]) == 1
    assert existing.read_text() == "unchanged"
    assert list(terminal.iterdir()) == [existing]
    assert "already exists" in capsys.readouterr().err
    assert not http.calls


def test_overwrite_and_csv_only(http, terminal):
    existing = terminal / "transactions.csv"
    existing.write_text("old")
    login(http)
    accounts(http)
    page(http, 1, [{"amount": 12, "booked": True}, {"amount": 13, "booked": False}])
    assert main(["--csv", "--booked-only", "--overwrite", "--account", "123"]) == 0
    assert [row["amount"] for row in csv.DictReader(existing.read_text().splitlines())] == ["12"]
    assert list(terminal.iterdir()) == [existing]


@pytest.mark.parametrize("failure", ["retrieval", "serialization"])
def test_no_files_on_failure(http, terminal, capsys, failure):
    login(http)
    accounts(http)
    if failure == "retrieval":
        page(http, 1, [{"amount": 1}], more=True)
        page(http, 2, status=403)
    else:
        page(http, 1, [{"amount": "=fake-secret"}])
    assert main([]) == 1
    assert not list(terminal.iterdir())
    assert "fake-secret" not in capsys.readouterr().err


def test_rejects_booked_filter_with_json(http, terminal):
    with pytest.raises(SystemExit) as caught:
        main(["--booked-only"])
    assert caught.value.code == 2
    assert not http.calls
