"""Read-only client for the unofficial banking protocol."""

import base64
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from math import isfinite
from typing import Literal
from urllib.parse import quote

import requests
import simplejson

LOGIN_URL = "https://meine.hanseaticbank.de/de/register/sign-in"
API = "https://connecthb.hanseaticbank.de"
ACCOUNTS = "/customerportal/1.0/accounts"
TRANSACTIONS = "/transaction/1.0/transactionsEnriched/"
PENDING = ("open", "accepted")


class ExportError(Exception):
    """A sanitized error suitable for display to the user."""


@dataclass(frozen=True)
class TransactionResult:
    pages: tuple[dict, ...]
    history_status: Literal["complete", "limited_by_sca"]


def _configuration(html):
    values = {}
    for key in (
        "BASIC_AUTH",
        "NORTHLAYER_BASE_URL",
        "NORTHLAYER_CLIENT_KEY",
        "NORTHLAYER_CLIENT_SECRET",
    ):
        matches = re.findall(rf'\b{key}["\']?\s*:\s*["\']([^"\'\r\n]+)["\']', html)
        if len(matches) != 1 or not matches[0].strip():
            raise ExportError(
                "Bank configuration missing or ambiguous; the portal may have changed."
            )
        values[key] = matches[0]
    if values["NORTHLAYER_BASE_URL"] not in (API, API + "/"):
        raise ExportError("Unexpected bank API URL; no credentials were sent.")
    if not re.fullmatch(r"Basic [A-Za-z0-9+/]+={0,2}", values["BASIC_AUTH"]):
        raise ExportError("Invalid bank authorization configuration.")
    return values


def _object(value):
    if not isinstance(value, dict):
        raise ExportError("Unexpected bank response structure.")
    return value


def _unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate JSON field.")
        result[key] = value
    return result


def _header_value(value):
    if not isinstance(value, str) or not re.fullmatch(r"[!-~]+", value):
        raise ExportError("Missing or invalid bank token.")
    return value


def _segment(value):
    if (
        not isinstance(value, str)
        or not value.strip()
        or value in (".", "..")
        or any(char in "/\\%" or ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise ExportError("Missing or invalid bank identifier.")
    return quote(value, safe="")


def _challenge_id(token):
    try:
        _, payload, _ = token.split(".")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", payload):
            raise ValueError
        claims = simplejson.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)),
            object_pairs_hook=_unique_keys,
        )
        return _object(claims).get("sca_id")
    except (AttributeError, ValueError, UnicodeError, RecursionError):
        raise ExportError("Missing or invalid login challenge metadata.") from None


def _retry_delay(header):
    if header is None:
        return 1
    try:
        if re.fullmatch(r"[0-9]+", header):
            return int(header)
        return max(0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return None


class Client:
    """Context-managed banking session; all user interaction is caller-supplied."""

    def __init__(
        self,
        *,
        session=None,
        timeout=20,
        sca_timeout=120,
        max_pages=100,
        clock=time.monotonic,
        sleep=time.sleep,
    ):
        if not (
            isfinite(timeout)
            and timeout > 0
            and isfinite(sca_timeout)
            and sca_timeout > 0
            and type(max_pages) is int
            and max_pages > 0
        ):
            raise ValueError("Timeouts and page limit must be finite and positive.")
        self._session = session if session is not None else requests.Session()
        self._session.trust_env = False
        self._timeout = timeout
        self._sca_timeout = sca_timeout
        self._max_pages = max_pages
        self._clock = clock
        self._sleep = sleep
        self._authorization = None
        self._login_id = None
        self._account_ids = ()
        self._closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        """Close the session and discard authorization and session cookies."""
        self._authorization = None
        self._login_id = None
        self._account_ids = ()
        self._closed = True
        self._session.cookies.clear()
        self._session.close()

    def _remaining(self, deadline):
        remaining = deadline - self._clock()
        if remaining <= 0:
            raise ExportError("Bank approval timed out.")
        return remaining

    def _request(
        self,
        method,
        path,
        *,
        authorization=None,
        deadline=None,
        read_retry=False,
        html=False,
        headers=None,
        **kwargs,
    ):
        if self._closed:
            raise ExportError("The bank session is closed.")
        target = LOGIN_URL if html else API + path
        request_headers = {
            "User-Agent": "hanseatic-export/0.1",
            "Accept-Language": "de-DE,de;q=0.9",
        }
        request_headers.update(headers or {})
        if authorization is not None:
            request_headers["Authorization"] = authorization
        attempts = 2 if method == "GET" and read_retry else 1
        for attempt in range(attempts):
            timeout = (
                self._timeout if deadline is None else min(self._timeout, self._remaining(deadline))
            )
            try:
                response = self._session.request(
                    method,
                    target,
                    headers=request_headers,
                    timeout=timeout,
                    allow_redirects=False,
                    verify=True,
                    **kwargs,
                )
            except (requests.Timeout, requests.ConnectionError) as error:
                if attempt + 1 < attempts and not isinstance(error, requests.exceptions.SSLError):
                    self._sleep(1)
                    continue
                message = (
                    "Bank request timed out."
                    if isinstance(error, requests.Timeout)
                    else ("Could not connect securely to the bank.")
                )
                raise ExportError(message) from None
            except requests.RequestException:
                raise ExportError("Bank request failed.") from None
            with response:
                if deadline is not None:
                    self._remaining(deadline)
                status = response.status_code
                if status == 200:
                    if html:
                        return response.text
                    try:
                        return simplejson.loads(
                            response.content,
                            use_decimal=True,
                            allow_nan=False,
                            object_pairs_hook=_unique_keys,
                        )
                    except (ValueError, ArithmeticError, RecursionError):
                        raise ExportError("Bank returned invalid JSON.") from None
                if attempt + 1 < attempts and (status == 429 or 500 <= status < 600):
                    delay = _retry_delay(response.headers.get("Retry-After"))
                    if delay is not None and delay <= 5:
                        self._sleep(max(1, delay))
                        continue
                if status in (401, 403):
                    raise ExportError(
                        f"Bank denied the request (HTTP {status}); check the official portal."
                    )
                if status == 429:
                    raise ExportError("Bank rate limit reached (HTTP 429); try again later.")
                if 300 <= status < 400:
                    raise ExportError("Unexpected redirect from the bank; request stopped.")
                raise ExportError(f"Bank request failed (HTTP {status}).")

    def _token(self, authorization, fields, *, headers=None, deadline=None):
        return _object(
            self._request(
                "POST",
                "/token",
                authorization=authorization,
                deadline=deadline,
                data=fields,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                    **(headers or {}),
                },
            )
        )

    def _pause(self, deadline):
        self._sleep(min(5, self._remaining(deadline)))

    def _tan(self, prompt, deadline):
        self._remaining(deadline)
        value = prompt("SMS TAN: ")
        self._remaining(deadline)
        if not isinstance(value, str) or not value.strip():
            raise ExportError("SMS approval cancelled.")
        return value.strip()

    def login(self, *, credentials, tan, notify):
        """Sign in using a `(login_id, password)` callback and SCA callbacks."""
        if self._authorization is not None:
            raise ExportError("Already signed in; open a new session to sign in again.")
        config = _configuration(self._request("GET", "", html=True, read_retry=True))
        user, password = credentials()
        if (
            not isinstance(user, str)
            or not user.strip()
            or not isinstance(password, str)
            or not password
        ):
            raise ExportError("Login ID and password are required.")
        user_path = _segment(user)
        generic = self._token(
            "Bearer undefined",
            {
                "grant_type": "client_credentials",
                "client_id": config["NORTHLAYER_CLIENT_KEY"],
                "client_secret": config["NORTHLAYER_CLIENT_SECRET"],
            },
        )
        generic_auth = "Bearer " + _header_value(generic.get("access_token"))
        basic = config["BASIC_AUTH"]
        grant = {"grant_type": "hbSCACustomPassword", "loginId": user}
        password_form = {**grant, "password": password}
        result = self._token(basic, password_form)
        if result.get("access_token") in (None, ""):
            sca_id = _challenge_id(result.get("id_token"))
            route = f"/openScaBroker/1.0/customer/{user_path}/status/{_segment(sca_id)}"
            deadline = self._clock() + self._sca_timeout
            app_notified = False
            while True:
                state = _object(
                    self._request("GET", route, authorization=generic_auth, deadline=deadline)
                )
                status = state.get("status")
                if status == "complete":
                    device = _object(state.get("resultData") or {}).get("DEVICETOKEN")
                    headers = {"DEVICETOKEN": _header_value(device)} if device else None
                    result = self._token(basic, password_form, headers=headers, deadline=deadline)
                    break
                if status not in PENDING:
                    raise ExportError(
                        "Login approval declined, expired, or returned an unknown status."
                    )
                kind = state.get("scaType")
                if kind == "SMS" and not app_notified:
                    code = self._tan(tan, deadline)
                    result = self._token(
                        basic, {**grant, "otp": code, "scaId": sca_id}, deadline=deadline
                    )
                    break
                if kind != "APP":
                    raise ExportError("Unsupported login approval method.")
                if not app_notified:
                    notify("Approve the login in the Hanseatic Bank app.")
                    app_notified = True
                self._pause(deadline)
        scheme = result.get("token_type", "Bearer")
        if not isinstance(scheme, str) or scheme.lower() != "bearer":
            raise ExportError("Unexpected bank token type.")
        self._authorization = scheme + " " + _header_value(result.get("access_token"))
        self._login_id = user

    def accounts(self):
        """Return the account IDs matching the authenticated login."""
        if self._authorization is None:
            raise ExportError("Sign in before discovering accounts.")
        data = self._request(
            "GET",
            ACCOUNTS,
            authorization=self._authorization,
            params={"skipCache": "false"},
            read_retry=True,
        )
        if not isinstance(data, list):
            raise ExportError("Unexpected bank account response.")
        ids = []
        for row in data:
            row = _object(row)
            number = row.get("customerNumber")
            if (str(number) if type(number) is int else number) == self._login_id:
                account = row.get("accountNumber")
                account = str(account) if type(account) is int else account
                _segment(account)
                if account not in ids:
                    ids.append(account)
        self._account_ids = tuple(ids)
        if not ids:
            raise ExportError(
                "No matching account found; check your account in the official portal."
            )
        return self._account_ids

    def _approve_history(self, tan, notify):
        deadline = self._clock() + self._sca_timeout
        auth = self._authorization
        challenge = _object(
            self._request(
                "POST",
                "/scaBroker/1.0/session",
                authorization=auth,
                deadline=deadline,
                json={"initiator": "ton-sca-fe", "lang": "de", "session": auth},
            )
        )
        route = "/scaBroker/1.0/status/" + _segment(challenge.get("scaUniqueId"))
        kind = challenge.get("scaType")
        if kind == "SMS":
            state = _object(
                self._request(
                    "PUT",
                    route,
                    authorization=auth,
                    deadline=deadline,
                    json={"otp": self._tan(tan, deadline)},
                )
            )
        elif kind == "APP":
            notify("Approve access to older transactions in the Hanseatic Bank app.")
            state = _object(self._request("GET", route, authorization=auth, deadline=deadline))
        else:
            raise ExportError("Unsupported history approval method.")
        while state.get("status") in PENDING:
            self._pause(deadline)
            state = _object(self._request("GET", route, authorization=auth, deadline=deadline))
        if state.get("status") != "complete" or state.get("resultCode") != 200:
            raise ExportError("History approval declined, expired, or returned an unknown status.")

    def transactions(self, account_id, *, all_history=False, tan, notify):
        """Retrieve pages for a discovered account, with optional history approval."""
        if account_id not in self._account_ids:
            raise ExportError("Select an account returned by account discovery.")
        route = TRANSACTIONS + _segment(account_id)
        pages = []
        seen = set()
        page_number = 1
        approved = False
        for attempt in range(self._max_pages):
            page = _object(
                self._request(
                    "GET",
                    route,
                    authorization=self._authorization,
                    read_retry=True,
                    params={
                        "page": page_number,
                        "withReservations": "true",
                        "withEnrichments": "true",
                    },
                )
            )
            records = page.get("transactions")
            more, gated = page.get("more", False), page.get("moreWithSCA", False)
            if (
                not isinstance(records, list)
                or not all(isinstance(row, dict) for row in records)
                or type(more) is not bool
                or type(gated) is not bool
            ):
                raise ExportError("Unexpected bank transaction response.")
            if records:
                identity = simplejson.dumps(records, use_decimal=True, sort_keys=True)
                if identity in seen:
                    raise ExportError("Bank repeated a transaction page; export stopped.")
                seen.add(identity)
            elif more or gated:
                raise ExportError("Bank returned an empty page with more history; export stopped.")
            pages.append(page)
            if more:
                page_number += 1
            elif not gated:
                return TransactionResult(tuple(pages), "complete")
            elif not all_history:
                return TransactionResult(tuple(pages), "limited_by_sca")
            elif approved:
                raise ExportError("Bank still requires history approval; export stopped.")
            elif attempt + 1 < self._max_pages:
                self._approve_history(tan, notify)
                approved = True
                page_number = 1
                pages.clear()
                seen.clear()
        raise ExportError("Transaction page limit reached; no export was written.")
