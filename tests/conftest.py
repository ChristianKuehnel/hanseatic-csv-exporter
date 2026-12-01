import base64
import json
import socket

import pytest
import responses
from responses import matchers

LOGIN = "https://meine.hanseaticbank.de/de/register/sign-in"
API = "https://connecthb.hanseaticbank.de"
TOKEN = API + "/token"
ACCOUNTS = API + "/customerportal/1.0/accounts"
PAGE = API + "/transaction/1.0/transactionsEnriched/123"
USER = "fake@example.test"
PASSWORD = "fake+&= secret"


@pytest.fixture(autouse=True)
def forbid_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("Live networking is forbidden in tests")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)


@pytest.fixture
def http():
    with responses.RequestsMock(registry=responses.registries.OrderedRegistry) as mocked:
        yield mocked


def portal(http, api=API):
    http.get(
        LOGIN,
        body=f'BASIC_AUTH:"Basic ZmFrZQ==" NORTHLAYER_BASE_URL:"{api}" '
        'NORTHLAYER_CLIENT_KEY:"fake-key" NORTHLAYER_CLIENT_SECRET:"fake&secret"',
    )


def generic_token(http, payload=None):
    http.post(
        TOKEN,
        json={"access_token": "generic-fake"} if payload is None else payload,
        match=[
            matchers.header_matcher({"Authorization": "Bearer undefined"}),
            matchers.urlencoded_params_matcher(
                {
                    "grant_type": "client_credentials",
                    "client_id": "fake-key",
                    "client_secret": "fake&secret",
                }
            ),
        ],
    )


def password_token(http, payload=None, *, extra=None):
    http.post(
        TOKEN,
        json={"access_token": "user-fake"} if payload is None else payload,
        match=[
            matchers.header_matcher({"Authorization": "Basic ZmFrZQ==", **(extra or {})}),
            matchers.urlencoded_params_matcher(
                {
                    "grant_type": "hbSCACustomPassword",
                    "loginId": USER,
                    "password": PASSWORD,
                }
            ),
        ],
    )


def challenge_token():
    payload = (
        base64.urlsafe_b64encode(json.dumps({"sca_id": "fake-sca"}).encode()).decode().rstrip("=")
    )
    return {"id_token": f"header.{payload}.signature"}


def login(http):
    portal(http)
    generic_token(http)
    password_token(http)


def accounts(http, ids=("123",)):
    http.get(
        ACCOUNTS,
        json=[{"customerNumber": USER, "accountNumber": account} for account in ids]
        + [{"customerNumber": "other", "accountNumber": "999"}],
        match=[
            matchers.header_matcher({"Authorization": "Bearer user-fake"}),
            matchers.query_param_matcher({"skipCache": "false"}),
        ],
    )


def page(http, number, records=None, *, status=200, headers=None, **fields):
    http.get(
        PAGE,
        json={"transactions": records if records is not None else [], **fields},
        status=status,
        headers=headers,
        match=[
            matchers.header_matcher({"Authorization": "Bearer user-fake"}),
            matchers.query_param_matcher(
                {"page": str(number), "withReservations": "true", "withEnrichments": "true"}
            ),
        ],
    )
