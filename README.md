# Hanseatic Credit Card CSV Exporter

**AI-generated, unofficial, and not affiliated with, endorsed by, or supported by Hanseatic Bank.**

This project is a workaround for the lack of a built-in CSV export for Hanseatic Bank credit card statements. It is designed to let account holders export their own credit card transactions without parsing statement PDFs.

## Interfaces and formats

- **Python library (`hanseatic_export`):** Retrieve and export transactions from another Python application without running a subprocess.
- **Command-line tool (`hanseatic-export`):** By default, write `transactions.csv` and `transactions.json` to the current directory from a single login and retrieval. Use `--csv` or `--json` to write just one format, or pass both flags to request both explicitly.
- **CSV:** Standard UTF-8, comma-separated CSV with a [stable 13-column contract and anonymized examples](doc/csv-format.md). Includes columns for `transaction_type` and `credit_debit_key` so spreadsheets can separate card purchases from bank settlement entries.
- **Raw JSON:** The bank's transaction response pages in order, wrapped only in a JSON array to fit in one file. The bank controls the fields and structure inside each page and may change them without notice. See [bank-api-fields.md](doc/bank-api-fields.md) for every JSON field and an [anonymized example](doc/anonymized-example.json).

## Status and installation

The exporter is implemented and tested with mocked HTTP only. GenialCard is the intended target, but compatibility has not been verified with a live account. The unofficial API may change without notice.

Requires Python 3.11 or later. Once the implementation is on GitHub, clone the repository and install it in a virtual environment:

```sh
git clone https://github.com/ChristianKuehnel/hanseatic-csv-exporter.git
cd hanseatic-csv-exporter
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
```

In an existing checkout, start with the virtual environment step. Balance lookup and PyPI publishing are out of scope for the first version.

## CLI usage

```sh
hanseatic-export                         # transactions.csv and transactions.json
hanseatic-export --csv --booked-only      # only explicitly booked transactions
hanseatic-export --all --json --output history.json
hanseatic-export --csv --json --output-dir ./exports  # existing directory
hanseatic-export --json --output -        # raw JSON on stdout
```

`python -m hanseatic_export` is equivalent. Use `--account` to select a discovered account or choose it when prompted. Existing files are protected unless you pass `--overwrite`.

Approve login in the official Hanseatic app when prompted, or enter the bank's SMS TAN at the hidden prompt. `--all` may require a separate approval to access older history. Otherwise, when the bank requires that approval the exporter writes the available history and warns on stderr. No-more-pages does not imply lifetime coverage. Timeouts default to 20 seconds for HTTP and 120 seconds for approval; the pagination limit is 100 pages total, including any pre-approval pass. See `--help` to override them.

For scripted or automated use, avoid `--password` flags (visible in process listings) and set `HANSEATIC_USER` and `HANSEATIC_PASSWORD` as environment variables instead. Both must be set or neither; otherwise the exporter falls back to interactive prompts.

```sh
HANSEATIC_USER="user@example.test" HANSEATIC_PASSWORD="secret" hanseatic-export
```

## Python integration

The public API is `Client`, `TransactionResult`, `ExportError`, `export_csv`, `export_json`, and `CSV_COLUMNS`. The serializers return UTF-8 bytes and do not write files. A calling application provides its own callbacks and account selection:

```python
from hanseatic_export import Client, export_csv, export_json


def retrieve(prompt_credentials, prompt_tan, show_notice, choose_account):
    with Client() as client:
        client.login(credentials=prompt_credentials, tan=prompt_tan, notify=show_notice)
        account_id = choose_account(client.accounts())
        result = client.transactions(account_id, tan=prompt_tan, notify=show_notice)
    return export_csv(result.pages), export_json(result.pages), result.history_status
```

The credentials callback returns `(login_id, password)`; the TAN callback receives a prompt and returns the TAN. The notice callback receives an instruction to show the user. Callers handle `ExportError` and UI cancellation. Library integration still requires attended login and normal bank approval.

## Troubleshooting and tests

If configuration, login, or reads fail, verify account access in the official portal. The exporter won't activate cards, enroll devices, follow unexpected redirects, or bypass approval. If the bank changes its API, consult the [protocol notes](docs/protocol.md) and report the sanitized error only. Don't attach raw responses.

To run the same checks locally:

```sh
python -m pip install -e '.[test,quality]'
python -m ruff format --check .
python -m ruff check .
python -m pytest -q
```

Run `python -m ruff format .` to fix formatting, or `python -m ruff check --fix .` to apply safe lint fixes. The [CI workflow](.github/workflows/ci.yml) checks formatting, lints Python, and runs offline tests on pull requests targeting `main`; tests cover Python 3.11–3.14. To enforce the merge gate, once the workflow has run on GitHub, configure a branch ruleset for `main` and add **PR gate** as a required status check. This single check requires formatting, linting, and every test job to pass.

## Documentation

| File | Purpose |
|---|---|
| [Transaction CSV format](doc/csv-format.md) | Column contract, type, source JSON field, synthetic examples, and spreadsheet safety rules. |
| [Bank API JSON fields](doc/bank-api-fields.md) | Every field the bank returns in the enriched transaction response, its type, and notes on availability per row type. |
| [Anonymized example](doc/anonymized-example.json) | Made-up but structurally identical example covering all transaction types. |
| [Protocol notes](docs/protocol.md) | Observed HTTP routes and request/response patterns from SyncusGnampfus, with uncertainties. |
| [Implementation brief](doc/hanseatic-opencode-prompt.md) | Original design specification for the exporter. |

## Acknowledgments

Thanks to the maintainers and contributors of these projects for figuring out Hanseatic Bank's unofficial protocol and sharing their work:

- [SyncusGnampfus](https://github.com/gnampf1/SyncusGnampfus), a Hibiscus plugin and our primary reference for authentication and transaction retrieval. Its README reports testing with AWA7, not GenialCard.
- [moneymoney-hanseaticbank](https://github.com/davyd15/moneymoney-hanseaticbank), David Lemke's MoneyMoney extension and a secondary reference for the API host and approval flows.

## Privacy

**You are responsible for managing and protecting your own banking credentials.** Neither interface is a hosted service or saves credentials for later use. The CLI prompts for credentials each run and for a TAN if the bank requires one; applications using the library supply their own prompts. The exporter keeps credentials and session tokens only in memory for the active session.

Never commit or share credentials, TANs, session tokens, logs containing account data, or financial exports. Use only synthetic data in tests, examples, and issue reports.

## License

[Apache License, Version 2.0](LICENSE).
