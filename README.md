# Hanseatic Credit Card CSV Exporter

**AI-generated, unofficial, and not affiliated with, endorsed by, or supported by Hanseatic Bank.**

This project is a planned workaround for the lack of a built-in CSV export for Hanseatic Bank credit card statements. The goal is to let account holders export their own credit card transactions without parsing statement PDFs.

## Planned interfaces and formats

- **Python library (`hanseatic_export`):** Retrieve and export transactions from another Python application without running a subprocess.
- **Command-line tool (`hanseatic-export`):** By default, write `transactions.csv` and `transactions.json` to the current directory from a single login and retrieval. Use `--csv` or `--json` to write just one format, or pass both flags to request both explicitly.
- **CSV:** Standard UTF-8, comma-separated CSV with decimal points and [stable columns and a synthetic example](doc/csv-format.md).
- **Raw JSON:** The bank's transaction response pages in order, wrapped only in a JSON array to fit in one file. The bank controls the fields and structure inside each page and may change them without notice.

## Status

Repository setup only. There is no working exporter to install or run. GenialCard is the intended target, but compatibility has not been verified. The planned tool would use an unofficial API that may change without notice.

The first release will focus on transaction export, without balance lookup, and will be installable from GitHub. PyPI publishing is deferred.

See the [implementation brief](doc/hanseatic-opencode-prompt.md) for the proposed behavior.

## Acknowledgments

Thanks to the maintainers and contributors of these projects for figuring out Hanseatic Bank’s unofficial protocol and sharing their work:

- [SyncusGnampfus](https://github.com/gnampf1/SyncusGnampfus), a Hibiscus plugin and our primary reference for authentication and transaction retrieval. Its README reports testing with AWA7, not GenialCard.
- [moneymoney-hanseaticbank](https://github.com/davyd15/moneymoney-hanseaticbank), David Lemke’s MoneyMoney extension and a secondary reference for the API host and approval flows.

## Privacy

**You are responsible for managing and protecting your own banking credentials.** Neither interface is a hosted service or saves credentials for later use. The CLI will prompt for credentials each run and for a TAN if the bank requires one; applications using the library supply their own prompts. The exporter will keep credentials and session tokens only in memory for the active session.

Never commit or share credentials, TANs, session tokens, logs containing account data, or financial exports. Use only synthetic data in tests, examples, and issue reports.

## License

[Apache License, Version 2.0](LICENSE).
