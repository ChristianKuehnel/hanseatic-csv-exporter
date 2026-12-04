# Hanseatic Credit Card CSV Exporter

**AI-generated, unofficial, and not affiliated with, endorsed by, or supported by Hanseatic Bank.**

This project is a workaround for the lack of a built-in CSV export for Hanseatic Bank credit card statements. It is designed to let account holders export their own credit card transactions without parsing statement PDFs.

## Quickstart

The exporter was manually tested successfully with one Hanseatic Bank GenialCard account. Automated tests use mocked HTTP and do not contact the bank. The unofficial API may change without notice.

Install [`hanseatic-export` from PyPI](https://pypi.org/project/hanseatic-export/) with Python 3.11 or newer. On macOS or Linux:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install hanseatic-export
hanseatic-export --help
hanseatic-export
```

Enter your login ID and password in the terminal and follow any bank approval prompts. The command writes `transactions.csv` and `transactions.json` in the current directory without replacing existing files. The [CLI guide](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/cli.md) covers Windows setup, selecting formats, supplying credentials, and troubleshooting.

Use the [Python library guide](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/python-library.md) to start with a runnable offline example or integrate account discovery and exports into an application.

## Development

To run the same checks locally, run these commands from a clone of the repository:

```sh
python -m pip install -e '.[test,quality]'
python -m ruff format --check .
python -m ruff check .
python -m pytest -q
```

Run `python -m ruff format .` to fix formatting, or `python -m ruff check --fix .` to apply safe lint fixes. The [CI workflow](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/.github/workflows/ci.yml) checks formatting, lints Python, and runs offline tests on pull requests targeting `main`; tests cover Python 3.11–3.14. To enforce the merge gate, once the workflow has run on GitHub, configure a branch ruleset for `main` and add **PR gate** as a required status check. This single check requires formatting, linting, and every test job to pass.

Maintainers can follow the [release checklist](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/releasing.md) to rehearse on TestPyPI and publish to PyPI.

## Documentation

| File | Purpose |
|---|---|
| [Command-line guide](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/cli.md) | Installation, options, recipes, and troubleshooting. |
| [Python library guide](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/python-library.md) | Offline example, authentication callbacks, and public API reference. |
| [Transaction CSV format](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/csv-format.md) | Column contract, type, source JSON field, synthetic examples, and spreadsheet safety rules. |
| [Bank API JSON fields](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/bank-api-fields.md) | Observed fields in the enriched transaction response and their availability. |
| [Synthetic JSON example](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/tests/fixtures/example-pages.json) | Example response pages for trying the serializers without signing in. |
| [Protocol notes](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/docs/protocol.md) | Observed HTTP routes and request/response patterns from SyncusGnampfus, with uncertainties. |
| [Implementation brief](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/doc/hanseatic-opencode-prompt.md) | Original design specification for the exporter. |
| [Changelog](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/CHANGELOG.md) | Release notes. |

## Acknowledgments

Thanks to the maintainers and contributors of these projects for figuring out Hanseatic Bank's unofficial protocol and sharing their work:

- [SyncusGnampfus](https://github.com/gnampf1/SyncusGnampfus), a Hibiscus plugin and our primary reference for authentication and transaction retrieval. Its README reports testing with AWA7, not GenialCard.
- [moneymoney-hanseaticbank](https://github.com/davyd15/moneymoney-hanseaticbank), David Lemke's MoneyMoney extension and a secondary reference for the API host and approval flows.

## Privacy

**You are responsible for managing and protecting your own banking credentials and exports.** The CLI prompts for credentials by default; applications using the library provide their own callbacks. The exporter does not save credentials for later use, but both output formats can contain sensitive financial and personal information.

Never commit or share credentials, TANs, session tokens, logs containing account data, or financial exports. Use only synthetic data in tests, examples, and issue reports.

## License

[Apache License, Version 2.0](https://github.com/ChristianKuehnel/hanseatic-csv-exporter/blob/main/LICENSE).
