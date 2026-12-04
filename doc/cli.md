# Command-line guide

[Back to the README](../README.md)

## Install and run

Install [`hanseatic-export` from PyPI](https://pypi.org/project/hanseatic-export/)
with Python 3.11 or newer. Follow the [quickstart](../README.md#quickstart) on
macOS or Linux. On Windows, open PowerShell in your working directory and run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install hanseatic-export
.\.venv\Scripts\python.exe -m hanseatic_export --help
```

Use `.\.venv\Scripts\python.exe -m hanseatic_export` in place of
`hanseatic-export` in the examples below if the environment is not activated.
On macOS or Linux the equivalent is `.venv/bin/python -m hanseatic_export`.

Run `hanseatic-export` from a private working directory. Enter your login ID
and password, then approve in the official Hanseatic app or enter an SMS TAN
at the hidden prompt if requested. If more than one account matches, select one
from the displayed list. One retrieval produces both export files by default.

## Common commands

```sh
hanseatic-export --csv --booked-only
hanseatic-export --json --output history.json
hanseatic-export --json --output -
hanseatic-export --all --output-dir ./exports
```

- The first command exports only explicitly booked CSV rows. Booked card
  statement settlements (`Kartenabrechnung`) still appear. For spending
  reports, exclude `transaction_type=settlement`; these rows are bill payments,
  not purchases.
- The second command writes only JSON to `history.json`. The third sends JSON
  to standard output; prompts, progress notices and errors go to standard
  error. Shell redirections can overwrite files independently of the exporter.
- The last command asks for older history if the bank gates it behind
  additional approval. Create `./exports` before running it.

## Options

Run `hanseatic-export --help` for the installed version's options.

| Option | Behavior |
|---|---|
| `--csv`, `--json` | Select either format or pass both. If neither is set, write both. |
| `--output PATH` | Set a filename, or use `-` for standard output. Requires exactly one format. |
| `--output-dir DIR` | Write the default filenames in an existing directory. Cannot be combined with `--output`. |
| `--overwrite` | Allow replacing existing output files. |
| `--booked-only` | Requires `--csv` without `--json`. Excludes pending rows and rows without an explicit booked status. |
| `--account ID` | Select an account ID returned by discovery, not the numbered menu position. |
| `--all` | Request older history when the bank requires separate approval. |
| `--timeout SECONDS` | HTTP timeout per request, default `20`. |
| `--sca-timeout SECONDS` | Deadline per bank approval flow, default `120`. |
| `--max-pages COUNT` | Total page limit, default `100`, including any pages read before restarting after approval. Reaching the limit before retrieval is complete is an error. |

Without `--all`, if older history requires separate approval, the exporter
writes what it retrieved and warns on standard error. A successful export
does not guarantee lifetime history. Exit status `0` means success (including
this limited-history case), `1` means failure or cancellation, and `2` means
invalid command-line arguments.

## Provide credentials through the environment

Set **both** `HANSEATIC_USER` and `HANSEATIC_PASSWORD` in the environment of the
exporter process. With neither set, the CLI prompts as usual. With only one
set, it reports an error. If your trusted launcher or secret manager already
injects both variables, run `hanseatic-export` normally.

For a one-off Bash or Zsh run, you can enter both values without typing
secrets into shell history or exporting them in the parent shell:

```sh
(
  set +x
  printf 'Login ID: ' >&2
  IFS= read -r HANSEATIC_USER || exit 1
  printf 'Password: ' >&2
  IFS= read -rs HANSEATIC_PASSWORD || exit 1
  printf '\n' >&2
  export HANSEATIC_USER HANSEATIC_PASSWORD
  hanseatic-export
)
```

Prefer the built-in prompts for ordinary terminal use. Environment variables
avoid putting the password in command arguments, but may be visible to
process-inspection tools or inherited by child processes. Do not put banking
secrets in `.env` files, shell startup files, command history, or logs. This
option skips only login ID and password input: bank approval still applies,
an SMS TAN needs a terminal with hidden input, and multiple accounts require
`--account` when no interactive selection is possible.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Command not found, or login prompts appear despite configured variables | Use the Python executable from the intended virtual environment. Install or update with `python -m pip install --upgrade hanseatic-export` in that environment. Make sure both variables are exported or injected into that same process. Do not print their values to diagnose this. |
| Output already exists | Choose another output path or use `--overwrite` only if you intend to replace the files. |
| History limited by bank approval | The current files contain the available history. Use `--all` to request older history; choose a different destination or explicitly allow replacement. |
| Login, approval, or account discovery fails | Check access and approval in the bank's official portal or app first. If reporting an exporter problem, share only the sanitized error, never account IDs, raw bank responses, or exports. |
| Spreadsheet puts everything in one column or changes identifiers | Import as UTF-8 with a comma delimiter and decimal point. Import identifiers as text to preserve leading zeroes and long IDs. |

See the [CSV format](csv-format.md) and [bank API field reference](bank-api-fields.md)
for details on interpreting the files.
