# Python library guide

[Back to the README](../README.md)

With Python 3.11 or newer, run `python -m pip install hanseatic-export` in
your project's virtual environment to install from
[PyPI](https://pypi.org/project/hanseatic-export/). The distribution uses a
hyphen; the Python import is `hanseatic_export`.

## Try the serializers offline

Save the [synthetic sample](https://raw.githubusercontent.com/ChristianKuehnel/hanseatic-csv-exporter/v0.1.0/tests/fixtures/example-pages.json)
as `example-pages.json` and run the example from the directory containing it.
This prints CSV without contacting the bank. Use `Decimal` when reading saved
pages to avoid converting money to binary floating point.

```python
import json
from decimal import Decimal
from pathlib import Path

from hanseatic_export import export_csv

with Path("example-pages.json").open(encoding="utf-8") as file:
    pages = json.load(file, parse_float=Decimal)

print(export_csv(pages).decode("utf-8"), end="")
```

The sample shows a purchase, refund, zero-amount authorisation, and statement
settlement. To keep only booked rows, call `export_csv(pages, booked_only=True)`.
This still includes booked settlements.

## Retrieve and export transactions

The library is synchronous and does not prompt, read CLI environment variables,
or write files. Supply callbacks from your own UI and use `Client` as a context
manager to close the session even if retrieval fails:

```python
from hanseatic_export import Client, export_csv, export_json


def retrieve_exports(credentials, tan, notify, choose_account, *, all_history=False):
    with Client() as client:
        client.login(credentials=credentials, tan=tan, notify=notify)
        accounts = client.accounts()
        account_id = accounts[0] if len(accounts) == 1 else choose_account(accounts)
        result = client.transactions(
            account_id, tan=tan, notify=notify, all_history=all_history
        )

    return export_csv(result.pages), export_json(result.pages), result.history_status
```

Provide the callbacks below. They may wait for user input, so don’t call this
function on a GUI event loop or in an async task that must stay responsive.

| Callback | Contract |
|---|---|
| `credentials()` | Return `(login_id, password)` as strings. Collect the password without echoing or logging it. |
| `tan(prompt)` | Show the prompt with hidden input and return the SMS TAN as a string, preserving leading zeros. Called only when the bank requires it. |
| `notify(message)` | Show the user an approval instruction, such as a request to approve in the official app. No return value is used. |
| `choose_account(accounts)` | Application callback: return one of the discovered ID strings, not its index. |

Bank approval remains required when requested. Catch `ExportError` at the
application boundary and display its sanitized message. Handle UI cancellation
from your callbacks separately. Serializers can raise ordinary Python
exceptions for invalid or unsupported input, such as `ValueError` for an
invalid CSV amount. If writing the resulting bytes, choose private destinations
and implement your own overwrite policy; the CLI's file protections do not
apply to library callers.

## Public API reference

Import these names from `hanseatic_export`, not the implementation modules.

| API | Behavior |
|---|---|
| `Client(timeout=20, sca_timeout=120, max_pages=100)` | Opens a synchronous session. Timeouts are positive seconds and `max_pages` is a positive integer. Prefer `with Client() as client:`; otherwise call `close()` in `finally`. A closed client cannot be reused. |
| `client.login(*, credentials, tan, notify)` | Establishes an authenticated session; returns `None`. |
| `client.accounts()` | Returns a tuple of matching account ID strings after login. If there are no matches, raises `ExportError`. |
| `client.transactions(account_id, *, all_history=False, tan, notify)` | Retrieves pages for a discovered account ID and returns a `TransactionResult`. Set `all_history=True` to request older history when it needs separate approval. |
| `TransactionResult` | Has `pages`, a tuple of page dictionaries in retrieval order, and `history_status` (see below). |
| `ExportError` | Sanitized errors raised by the client, for example when login, approval, or retrieval fails. |
| `export_csv(pages, *, booked_only=False)` | Takes an iterable of page dictionaries with `transactions` lists and returns UTF-8 bytes with a header even if empty. |
| `export_json(pages)` | Returns UTF-8 bytes containing the supplied pages as a JSON array, preserving their data rather than the bank's original wire formatting. |
| `CSV_COLUMNS` | Tuple of column names in export order. |

Check `history_status` before treating an export as complete:

- `limited_by_sca`: available pages were returned, but older history requires
  separate bank approval that was not requested.
- `complete`: the bank indicated no further pages. This does not guarantee
  lifetime coverage. Timeouts, refused approvals and page-limit failures raise
  an error rather than returning a partial result.

See the [CSV format](csv-format.md) for field mappings and the
[bank API field reference](bank-api-fields.md) for observed JSON fields.
