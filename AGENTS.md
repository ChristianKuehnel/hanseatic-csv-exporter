# Agent instructions

## Scope

- Keep changes within the scope of the user's request.
- When implementation is authorized, follow [`doc/hanseatic-opencode-prompt.md`](doc/hanseatic-opencode-prompt.md). Preserve it as the project brief unless asked to update it.
- Keep the README explicit that this project is AI-generated, unofficial, and not affiliated with Hanseatic Bank. Do not claim GenialCard compatibility based on mocked tests.

## Documentation

The `doc/` and `docs/` directories contain the project's documentation:

| File | Purpose |
|---|---|
| `doc/cli.md` | CLI setup, options, recipes, and troubleshooting. |
| `doc/python-library.md` | Library examples and public API reference. |
| `doc/hanseatic-opencode-prompt.md` | Implementation brief (design spec). |
| `doc/csv-format.md` | CSV column contract, types, source JSON fields, examples, and spreadsheet safety. |
| `doc/bank-api-fields.md` | Every JSON field the bank returns in the enriched transaction response. |
| `tests/fixtures/example-pages.json` | Synthetic transaction pages for offline examples. |
| `docs/protocol.md` | Observed HTTP routes and request/response patterns from SyncusGnampfus. |

When updating the implementation, also update the matching documentation file. Do not introduce new columns or JSON fields without updating `csv-format.md` and/or `bank-api-fields.md`.

## Banking and privacy guardrails

- Never connect to live bank services during development or automated testing. Use synthetic fixtures and mocked HTTP; block accidental live requests.
- Never ask for real banking credentials. Do not put credentials, TANs, tokens, or real financial data in source, fixtures, logs, or issue reports.
- Users manage their own credentials. The CLI prompts by default and can accept login credentials through environment variables; the library uses caller-supplied callbacks. Keep credentials, TANs, and session tokens only in memory for the active session. Do not save them to disk or offer a "remember me" option.
- Keep account access read-only. Do not activate cards, modify account settings, or bypass authentication, SCA, device enrollment, or rate limits.

## Protocol and licensing

- Verify API behavior against the referenced SyncusGnampfus source before implementing it. Record the reference commit and any uncertainties; stop rather than guessing at security-sensitive behavior.
- Keep the implementation independent. Do not copy upstream code into this Apache-2.0 project without first checking license compatibility and preserving any required notices.
- The enriched transaction endpoint adds merchant identification and location data from Snowdrop. Document these fields in `doc/bank-api-fields.md` when adding support for new enrichment data.
