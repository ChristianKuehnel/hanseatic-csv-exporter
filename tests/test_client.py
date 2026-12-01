import pytest
from conftest import (
    API,
    LOGIN,
    PASSWORD,
    TOKEN,
    USER,
    accounts,
    challenge_token,
    generic_token,
    login,
    page,
    password_token,
    portal,
)
from responses import matchers

from hanseatic_export import Client, ExportError

LOGIN_STATUS = API + "/openScaBroker/1.0/customer/fake%40example.test/status/fake-sca"
HISTORY_STATUS = API + "/scaBroker/1.0/status/fake-history"


def unexpected(*args):
    pytest.fail("Unexpected callback")


def sign_in(client, *, tan=unexpected, notify=unexpected):
    client.login(credentials=lambda: (USER, PASSWORD), tan=tan, notify=notify)


def fetch(client, **kwargs):
    return client.transactions(
        "123", tan=kwargs.pop("tan", unexpected), notify=kwargs.pop("notify", unexpected), **kwargs
    )


def login_status(http, payload):
    http.get(
        LOGIN_STATUS,
        json=payload,
        match=[
            matchers.header_matcher({"Authorization": "Bearer generic-fake"}),
        ],
    )


def test_login_discovery_and_pages(http, capsys):
    login(http)
    accounts(http, ("123", "456"))
    pending = {"transactionId": "same", "booked": False, "future": {"nested": None}}
    booked = {"transactionId": "same", "booked": True}
    page(http, 1, [pending], more=True)
    page(http, 2, [booked], more=False, moreWithSCA=False, bank_field=[1])
    with Client() as client:
        sign_in(client)
        assert client.accounts() == ("123", "456")
        with pytest.raises(ExportError, match="discovery"):
            client.transactions("999", tan=unexpected, notify=unexpected)
        result = fetch(client)
    assert result.history_status == "complete"
    assert result.pages[0]["transactions"] == [pending]
    assert result.pages[1]["transactions"] == [booked]
    assert result.pages[1]["bank_field"] == [1]
    assert capsys.readouterr() == ("", "")
    assert all("activateCreditCards" not in call.request.url for call in http.calls)


@pytest.mark.parametrize(
    "body",
    [
        "changed config",
        'BASIC_AUTH:"Basic ZmFrZQ==" BASIC_AUTH:"Basic ZmFrZQ=="',
    ],
)
def test_missing_or_ambiguous_config(http, body):
    http.get(LOGIN, body=body)
    with Client() as client, pytest.raises(ExportError, match="configuration"):
        client.login(credentials=unexpected, tan=unexpected, notify=unexpected)


def test_rejects_unexpected_host(http):
    portal(http, "https://connecthb.hanseaticbank.de.example.test")
    with Client() as client, pytest.raises(ExportError, match="Unexpected bank API URL"):
        client.login(credentials=unexpected, tan=unexpected, notify=unexpected)


@pytest.mark.parametrize("method", ["SMS", "APP"])
def test_login_with_sca(http, method):
    portal(http)
    generic_token(http)
    password_token(http, challenge_token())
    login_status(http, {"status": "open", "scaType": method})
    notices = []
    if method == "SMS":
        http.post(
            TOKEN,
            json={"access_token": "user-fake"},
            match=[
                matchers.header_matcher({"Authorization": "Basic ZmFrZQ=="}),
                matchers.urlencoded_params_matcher(
                    {
                        "grant_type": "hbSCACustomPassword",
                        "loginId": USER,
                        "otp": "000123",
                        "scaId": "fake-sca",
                    }
                ),
            ],
        )
    else:
        login_status(http, {"status": "complete", "resultData": {"DEVICETOKEN": "device-fake"}})
        password_token(http, extra={"DEVICETOKEN": "device-fake"})
    accounts(http)
    with Client(sleep=lambda _: None) as client:
        sign_in(
            client,
            tan=(lambda _: "000123") if method == "SMS" else unexpected,
            notify=notices.append,
        )
        assert client.accounts() == ("123",)
    assert bool(notices) == (method == "APP")


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        ({"status": "denied"}, "declined"),
        ({"status": "expired"}, "expired"),
        ({"status": "mystery-secret"}, "unknown status"),
        ({"status": "open", "scaType": "mystery-secret"}, "Unsupported"),
    ],
)
def test_login_sca_failures(http, payload, error):
    portal(http)
    generic_token(http)
    password_token(http, challenge_token())
    login_status(http, payload)
    with Client() as client, pytest.raises(ExportError, match=error) as caught:
        sign_in(client)
    assert "mystery-secret" not in str(caught.value)


def test_approval_deadline(http):
    portal(http)
    generic_token(http)
    password_token(http, challenge_token())
    login_status(http, {"status": "open", "scaType": "APP"})
    clock = [0]
    with Client(
        sca_timeout=2,
        clock=lambda: clock[0],
        sleep=lambda delay: clock.__setitem__(0, clock[0] + delay),
    ) as client:
        with pytest.raises(ExportError, match="timed out"):
            sign_in(client, notify=lambda _: None)
    assert clock[0] == 2


@pytest.mark.parametrize("payload", [{}, {"access_token": "bad\nheader"}])
def test_invalid_generic_token(http, payload):
    portal(http)
    generic_token(http, payload)
    with Client() as client, pytest.raises(ExportError, match="invalid bank token"):
        sign_in(client)


@pytest.mark.parametrize("status", [302, 401, 403, 429, 500])
def test_login_post_not_retried_or_redirected(http, status):
    portal(http)
    http.post(
        TOKEN,
        body="secret response",
        status=status,
        headers={"Location": "https://other.example.test"},
    )
    with Client() as client, pytest.raises(ExportError) as caught:
        sign_in(client)
    assert "secret response" not in str(caught.value)
    assert len(http.calls) == 2


@pytest.mark.parametrize("body", ["not JSON", '{"access_token":"fake","access_token":"other"}'])
def test_invalid_json(http, body):
    portal(http)
    http.post(TOKEN, body=body)
    with Client() as client, pytest.raises(ExportError, match="invalid JSON"):
        sign_in(client)


def test_no_matching_account(http):
    login(http)
    accounts(http, ())
    with Client() as client:
        sign_in(client)
        with pytest.raises(ExportError, match="No matching account"):
            client.accounts()


@pytest.mark.parametrize("all_history", [False, True])
@pytest.mark.parametrize("kind", ["APP", "SMS"])
def test_history_gate_and_restart(http, all_history, kind):
    login(http)
    accounts(http)
    page(http, 1, [{"transactionId": "before"}], moreWithSCA=True)
    if all_history:
        http.post(
            API + "/scaBroker/1.0/session",
            json={"scaUniqueId": "fake-history", "scaType": kind},
            match=[
                matchers.header_matcher({"Authorization": "Bearer user-fake"}),
                matchers.json_params_matcher(
                    {"initiator": "ton-sca-fe", "lang": "de", "session": "Bearer user-fake"}
                ),
            ],
        )
        if kind == "SMS":
            http.put(
                HISTORY_STATUS,
                json={"status": "accepted"},
                match=[
                    matchers.json_params_matcher({"otp": "000123"}),
                    matchers.header_matcher({"Authorization": "Bearer user-fake"}),
                ],
            )
        http.get(HISTORY_STATUS, json={"status": "complete", "resultCode": 200})
        page(http, 1, [{"transactionId": "after"}], more=True)
        page(http, 2, [{"transactionId": "older"}])
    with Client(sleep=lambda _: None) as client:
        sign_in(client)
        client.accounts()
        result = fetch(
            client, all_history=all_history, tan=lambda _: "000123", notify=lambda _: None
        )
    assert result.history_status == ("complete" if all_history else "limited_by_sca")
    assert [tx["transactionId"] for p in result.pages for tx in p["transactions"]] == (
        ["after", "older"] if all_history else ["before"]
    )


@pytest.mark.parametrize(("limit", "error"), [(1, "page limit"), (2, "repeated")])
def test_pagination_fails_instead_of_truncating(http, limit, error):
    login(http)
    accounts(http)
    for number in range(1, limit + 1):
        page(http, number, [{"amount": 1}], more=True)
    with Client(max_pages=limit) as client:
        sign_in(client)
        client.accounts()
        with pytest.raises(ExportError, match=error):
            fetch(client)


def test_read_retry_honors_retry_after(http):
    login(http)
    accounts(http)
    page(http, 1, status=429, headers={"Retry-After": "3"})
    page(http, 1)
    waits = []
    with Client(sleep=waits.append) as client:
        sign_in(client)
        client.accounts()
        assert fetch(client).pages == ({"transactions": []},)
    assert waits == [3]


def test_long_retry_after_fails_without_retry(http):
    login(http)
    accounts(http)
    page(http, 1, status=429, headers={"Retry-After": "60"})
    with Client(sleep=unexpected) as client:
        sign_in(client)
        client.accounts()
        with pytest.raises(ExportError, match="rate limit"):
            fetch(client)


@pytest.mark.parametrize("fields", [{"more": True}, {"more": "true"}, {"moreWithSCA": None}])
def test_invalid_continuation_fails_closed(http, fields):
    login(http)
    accounts(http)
    page(http, 1, **fields)
    with Client() as client:
        sign_in(client)
        client.accounts()
        with pytest.raises(ExportError):
            fetch(client)
