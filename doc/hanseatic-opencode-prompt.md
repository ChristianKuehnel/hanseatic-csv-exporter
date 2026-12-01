# Implement a Hanseatic GenialCard transaction exporter

## Role and objective

When implementation is authorized, build a Python library that downloads transactions belonging to the authenticated user's own Hanseatic Bank GenialCard account and exports them as stable, spreadsheet-friendly CSV or raw bank JSON. Provide a command-line tool built on the same library. Use the existing SyncusGnampfus implementation as the protocol reference.

Work in small sequential steps. Read the relevant source before writing code. Do not invent API parameters, response fields, status values, or authentication behavior. Keep the implementation simple enough to review and maintain. Do not add a GUI, web server, browser automation, database, Docker setup, or scheduling in the first version.

## 1. Inspect the reference implementation

Repository: https://github.com/gnampf1/SyncusGnampfus

If network access is available, clone it into a temporary directory outside the target project:

```sh
git clone --depth 1 https://github.com/gnampf1/SyncusGnampfus.git /tmp/syncus-reference
git -C /tmp/syncus-reference rev-parse HEAD
```

Read these files under `src/de/gnampf/syncusgnampfus/`:

- `hanseatic/HanseaticSynchronizeJobKontoauszug.java` (primary reference)
- `hanseatic/HanseaticSynchronizeBackend.java`
- `SyncusGnampfusSynchronizeJobKontoauszug.java`
- Any shared HTTP/request helpers called by the above.
- Repository README and both license files.

Primary source: https://github.com/gnampf1/SyncusGnampfus/blob/master/src/de/gnampf/syncusgnampfus/hanseatic/HanseaticSynchronizeJobKontoauszug.java

The upstream README reports testing with the AWA7 credit card, not specifically the GenialCard. Do not claim verified GenialCard compatibility until a real user has tested it. The API is unofficial and may change.

Create `docs/protocol.md` with the upstream commit hash, relevant source file names and line ranges, HTTP methods, request paths, required headers, body formats, response shapes, and authentication/pagination state transitions. Decode any Base64-encoded endpoint strings locally for understanding. Record uncertainties explicitly. Check applicable upstream licensing before copying or adapting code; preserve required notices and license terms. Prefer an independent implementation based on protocol behavior rather than copying Java code verbatim.

If the source cannot be accessed, do not fabricate missing protocol details. Implement and test the parts of the library and CLI that do not depend on unknown protocol details, document the blocker, and clearly mark incomplete integration.

## 2. Scope and technical decisions

- Python 3.11+; use `requests` for HTTPS and standard-library modules for everything else where practical.
- Use `pytest` and a mock HTTP transport (e.g. `responses`) for development tests.
- Direct HTTP requests, without JavaScript execution or PDF parsing.
- Read-only user-facing functionality: account discovery and transaction retrieval. Balance lookup is out of scope for the first release.
- Support normal bank-required authentication, including interactive SMS TAN or app approval where supported by the reference. Never bypass SCA, device enrollment, access controls, or bank rate limits.
- Do not automatically activate cards or change account settings. The upstream implementation includes a card activation request: investigate and document its purpose, but omit it from the exporter. If the read-only flow cannot proceed without it, stop with an actionable error instead of silently sending it.
- No real banking requests during development or automated tests. Real use must be explicitly initiated by the account owner.

## 3. Project structure

Inspect the existing working directory first. Preserve existing user files and conventions. For an empty project use:

```text
pyproject.toml
README.md
.gitignore
docs/protocol.md
src/hanseatic_export/__init__.py
src/hanseatic_export/__main__.py
src/hanseatic_export/client.py
src/hanseatic_export/export.py
src/hanseatic_export/cli.py
tests/test_client.py
tests/test_export.py
tests/test_cli.py
```

Ship one installable package with an importable library (`hanseatic_export`), an installed `hanseatic-export` command, and support for `python -m hanseatic_export`. The CLI is a thin wrapper over the library; do not duplicate retrieval or export logic. Document installation from GitHub for the first release; defer publishing to PyPI.

### Python library contract

- Expose a documented public API for authentication and session cleanup, account discovery and selection, transaction retrieval, and CSV and raw JSON serialization. Applications must not need to invoke the CLI or write temporary files to get data.
- Return the original transaction response pages and a separate `history_status` (`complete` or `limited_by_sca`) from retrieval. `complete` means no more pages were reported, not lifetime account coverage. Raise sanitized exceptions for failures instead of returning partial data as success or terminating the caller's process.
- Use caller-supplied callbacks for credentials, TANs, and approval notifications. Do not read stdin, print to stdout or stderr, or persist credentials in the library. Callers handle interaction and are responsible for protecting their credentials; normal bank-required approval still applies.
- Document which names are public and include a minimal Python integration example. Raw bank fields are not part of the library's compatibility contract.

## 4. CLI contract

```sh
python -m pip install -e '.[test]'
hanseatic-export --help
hanseatic-export
hanseatic-export --csv --json --output-dir ./exports
hanseatic-export --csv
hanseatic-export --all --json --output history.json
hanseatic-export --account ACCOUNT_ID --csv --output -
```

- Prompt for login ID and use `getpass` for the password. Never accept passwords or TANs as command-line arguments. Never echo secrets.
- With neither format flag, write both `transactions.csv` and `transactions.json` to the current directory. `--csv` alone or `--json` alone selects one format; using both flags explicitly selects both. Authenticate and retrieve transactions once, then serialize the same result into the selected formats.
- Use `--output-dir` to choose a directory for the default filenames. With exactly one format selected, `--output PATH` overrides the filename and `--output -` writes that format to stdout. Reject combining `--output` with `--output-dir`. All prompts, progress, and diagnostics go to stderr.
- Default transaction retrieval: all pages accessible without a new historical-data SCA challenge. `--all` additionally requests older history via the normal bank SCA process, when available. Clearly report when history is limited; never silently claim a complete history.
- `--account` selects an account returned by authenticated account discovery. If multiple eligible accounts exist and no selection was given, ask the user to choose, or fail with instructions in noninteractive mode. Never guess an account ID.
- Include pending transactions by default if the API supports them. Provide `--booked-only` with verified semantics for `--csv` alone; reject it when JSON is selected, including the default two-format export.
- Provide `--timeout` (HTTP timeout), `--sca-timeout` (approval deadline), and `--max-pages` (pagination safety limit). Use reasonable finite defaults and document them.
- Check all selected file destinations before authentication; refuse to overwrite any existing file unless `--overwrite` is supplied. Enforce that rule at write time too. Exit nonzero on errors, and never write an apparently complete export after failed retrieval.

## 5. Implement the API client

Use one `requests.Session` per library client session (one per CLI invocation). Separate configuration discovery, login, SCA handling, account retrieval and transaction retrieval into small functions. Dependency-inject the session, input callbacks and clock/sleep functions so tests can run without networking or waiting.

### Configuration and login

Start from the public Hanseatic login page: `https://meine.hanseaticbank.de/de/register/sign-in`. The reference dynamically reads the web application's API configuration, including its base URL and client configuration. Verify extraction against the current reference; fail explicitly if required fields are missing or ambiguous. Follow the reference token acquisition sequence, using proper form encoding. Do not embed captured credentials or tokens in the source.

Use the bank's standard authentication and SCA flow, with explicit user approval when requested. Treat tokens as opaque credentials except for protocol metadata required by the reference; any decoded JWT claims are unverified and must not be used as proof of identity or authorization. Handle missing tokens, authentication failures, unknown challenge types, declined approvals and expiration explicitly. Use bounded polling and a monotonic deadline. Do not repeatedly submit passwords or TANs on failure.

Keep credentials and tokens in memory for v1. Persistent device tokens and unattended login are out of scope. Never attempt to suppress bank-required approval. Do not follow unexpected redirects with sensitive headers. Require HTTPS with TLS verification enabled and validate API destinations against the official bank hosts established by the reference; do not blindly trust a URL extracted from HTML.

### Account and transaction retrieval

Use the account discovery and transaction endpoint behavior verified in the Java source. The upstream uses a JSON transaction API under `/transaction/1.0/transactionsEnriched/` with page-based retrieval and options for pending transactions and enrichment. Confirm the exact account identifier, query parameters, initial page, response nesting and termination conditions from source before coding.

The reference distinguishes ordinary continuation (`more`) from continuation requiring additional SCA (`moreWithSCA`). Implement a loop that:

1. Fetches and validates the current page.
2. Retains the entire validated transaction response page, including its original transaction objects, pagination flags, and unknown fields. If the verified history flow restarts pagination after approval, export only the restarted retrieval's pages.
3. Continues normally when additional ordinary pages exist.
4. On an additional historical-data challenge, stops and reports the limitation by default; when the caller requests all available history (`--all` in the CLI), follows the bank's normal approval flow and resumes as the reference specifies.
5. Stops on a verified end condition, repeated-page/no-progress anomaly, or page limit. Treat anomalies and page-limit truncation as errors, not complete exports.

Preserve returned order. Avoid deduplication based solely on amount, date or merchant. Inspect the upstream transaction identity logic; do not discard distinct records sharing an ID or conflate a pending transaction with its booked counterpart. In v1, keeping every returned record is preferable to silently losing data. Document the behavior.

Handle HTTP 401/403, 429, 5xx, timeouts, invalid JSON and unexpected response structures with concise sanitized errors. Retry only safe read requests, with a small bounded retry count and backoff; honor Retry-After within a bounded wait. Never automatically retry login, TAN submissions or state-changing requests.

## 6. Export contract

### JSON (raw bank responses)

Produce one UTF-8 JSON file containing an array of bank transaction response pages in retrieval order, even when there is only one page. The outer array is only for packaging; each element is the entire bank response object for that page. Do not flatten transactions, filter records, rename fields, or add exporter metadata. Preserve unknown fields and nested objects at every level. JSON formatting may change; the response data must not. The bank controls the page schema and may change it without notice. Only include responses from the selected account's transaction endpoint, never authentication or account discovery responses. Report history limitations separately through the library result and CLI stderr.

Use `Decimal` or an equivalent lossless JSON numeric strategy for money. Never round through binary floating point. Preserve JSON numeric types, nulls and Unicode. If needed, use a small dependency such as `simplejson` with Decimal support and document it.

### CSV (stable, spreadsheet-friendly format)

Follow the [CSV format contract](csv-format.md) for column order, value formats, quoting, and spreadsheet formula protection. Map only verified bank fields and test the format with synthetic data. Keep column names, order, and meaning stable as the bank schema evolves. Do not embed raw JSON in the CSV; use the separate raw export for unmapped data.

Do not create output until retrieval and validation succeed. Serialize all selected formats before publishing either file. Write each file atomically using a temporary file in the same directory; use restrictive permissions where supported. Atomicity is per file, not across the pair: if publishing one file fails after the other succeeds, exit nonzero and report which file was written. On stdout, serialize successfully before emitting the result. Never write secrets, raw auth responses, or unrelated account data to output. Report limited history on stderr for CSV and JSON alike.

## 7. Offline tests (mandatory)

Use synthetic fixtures derived from the verified response structure. Never use real financial or authentication data in fixtures. Block accidental live network calls. Cover:

- configuration extraction succeeds and fails on missing/changed fields; rejects unexpected API hosts;
- normal login and both reference-supported SCA paths, including denial, expiry and timeout;
- missing/invalid token, HTTP errors, malformed JSON, unknown challenge status;
- single/multiple account selection, missing account, invalid requested ID;
- one page, multiple pages, empty result, pending/booked entries;
- history limited by SCA and `--all` continuation after approval;
- repeated page and page limit errors, no silent truncation;
- exact money precision, negative amounts, Unicode, commas, quotes, embedded newlines, unknown nested fields, missing optional fields;
- fixed CSV headers and formula injection protection; raw JSON preserves whole pages in order, including unknown fields and bank pagination flags, with no exporter metadata or `--booked-only` filtering;
- public library integration with mocked HTTP: no terminal I/O or process exits, sanitized exceptions, and history status available separately from export data;
- the default run writes both files from one retrieval; format flags select the requested outputs, and writing one format to stdout yields only machine-readable output;
- logs do not reveal tokens or credentials;
- output overwrite protection and no partial file on retrieval failure;
- no card activation or account-modification request is issued.

Do not create tests that merely mock the implementation itself; mock HTTP responses and assert request methods, paths, query parameters, relevant headers and state transitions using fake credentials only.

## 8. Execution order and acceptance criteria

Complete one phase at a time:

1. Inspect existing project and reference; write protocol notes.
2. Implement export functions and offline tests.
3. Implement HTTP client and configuration/authentication tests.
4. Implement account and transaction pagination, SCA handling and tests.
5. Document and test the public library API, then wire the CLI and packaging; test the end-to-end CLI with mocked HTTP.
6. Run `python -m pip install -e '.[test]'`, `python -m pytest -q`, and `hanseatic-export --help`. Fix failures before finishing.

README must include installation, a Python library integration example, CLI examples, format definitions, normal SCA instructions, data privacy, unsupported unattended operation, upstream attribution/license, and troubleshooting for API changes. Mention that financial exports are sensitive and should not be committed; configure `.gitignore` for local exports and secrets without ignoring test fixtures.

Final report: list files created/changed, reference commit, commands actually run, test results, assumptions and unresolved issues. Distinguish mocked verification from live compatibility. Do not claim the tool works against GenialCard until an authorized user has manually verified it. Do not ask for real banking credentials or run a live login on your own. If a necessary upstream behavior is unclear, stop that specific integration path safely and document the limitation rather than guessing.
