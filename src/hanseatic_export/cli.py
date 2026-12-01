"""Interactive wrapper around the public exporter API."""

import argparse
import getpass
import math
import os
import sys
import tempfile
import warnings
from pathlib import Path

from . import Client, ExportError, export_csv, export_json


def _positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be finite and positive")
    return number


def _message(message):
    print(message, file=sys.stderr, flush=True)


def _ask(prompt):
    print(prompt, end="", file=sys.stderr, flush=True)
    answer = sys.stdin.readline()
    if not answer:
        raise EOFError
    return answer.rstrip("\r\n")


def _secret(prompt):
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        try:
            return getpass.getpass(prompt, stream=sys.stderr)
        except getpass.GetPassWarning:
            raise ExportError("A terminal with hidden input is required for secrets.") from None


def _credentials():
    user = os.environ.get("HANSEATIC_USER")
    password = os.environ.get("HANSEATIC_PASSWORD")
    if user is not None and password is not None:
        return user.strip(), password
    if user is not None or password is not None:
        raise ExportError("Both HANSEATIC_USER and HANSEATIC_PASSWORD must be set, or neither.")
    if not sys.stdin.isatty():
        raise ExportError("Run from an interactive terminal to sign in.")
    return _ask("Login ID: ").strip(), _secret("Password: ")


def _choose_account(accounts, requested):
    if requested is not None:
        if requested not in accounts:
            raise ExportError("--account must be an account returned by discovery.")
        return requested
    if len(accounts) == 1:
        return accounts[0]
    if not sys.stdin.isatty():
        raise ExportError("Multiple accounts found; select one with --account.")
    for index, account in enumerate(accounts, 1):
        _message(f"{index}. {ascii(account)}")
    choice = _ask("Select account number from the list: ").strip()
    for index, account in enumerate(accounts, 1):
        if choice == str(index):
            return account
    raise ExportError("Invalid account selection.")


def _publish(outputs, overwrite):
    # Stage every file before publishing any file. Hard links provide atomic
    # no-clobber publication in the destination directory.
    staged = []
    written = []
    try:
        for path, contents in outputs:
            with tempfile.NamedTemporaryFile(
                dir=path.parent, prefix=".hanseatic-", delete=False
            ) as handle:
                temporary = Path(handle.name)
                staged.append((temporary, path))
                handle.write(contents)
                handle.flush()
                os.fsync(handle.fileno())
        for temporary, path in staged:
            if overwrite:
                os.replace(temporary, path)
            else:
                os.link(temporary, path)
            written.append(path)
    except OSError:
        if written:
            _message("Files already written: " + ", ".join(ascii(str(path)) for path in written))
        raise ExportError(
            "Could not write export files; check destination and overwrite settings."
        ) from None
    finally:
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="hanseatic-export", description="Export your Hanseatic card transactions."
    )
    parser.add_argument("--csv", action="store_true", help="select CSV (both formats by default)")
    parser.add_argument(
        "--json", action="store_true", help="select raw JSON (both formats by default)"
    )
    destination = parser.add_mutually_exclusive_group()
    destination.add_argument("--output", help="output path or - for stdout; select one format")
    destination.add_argument("--output-dir", type=Path, help="directory for default filenames")
    parser.add_argument("--overwrite", action="store_true", help="replace existing output files")
    parser.add_argument(
        "--all", action="store_true", help="request older history with bank approval"
    )
    parser.add_argument(
        "--booked-only", action="store_true", help="CSV only: include explicitly booked rows"
    )
    parser.add_argument("--account", help="select a discovered account by ID")
    parser.add_argument(
        "--timeout", type=_positive, default=20, help="HTTP timeout (default: 20 seconds)"
    )
    parser.add_argument(
        "--sca-timeout",
        type=_positive,
        default=120,
        help="approval deadline (default: 120 seconds)",
    )
    parser.add_argument("--max-pages", type=int, default=100, help="page limit (default: 100)")
    args = parser.parse_args(argv)
    formats = [fmt for fmt in ("csv", "json") if getattr(args, fmt)] or ["csv", "json"]
    if args.output is not None and len(formats) != 1:
        parser.error("--output requires exactly one of --csv or --json")
    if args.booked_only and formats != ["csv"]:
        parser.error("--booked-only requires --csv without --json")
    if args.max_pages < 1:
        parser.error("--max-pages must be positive")
    stdout = args.output == "-"
    paths = (
        [Path(args.output)]
        if args.output is not None
        else [(args.output_dir or Path.cwd()) / f"transactions.{fmt}" for fmt in formats]
    )
    try:
        if not stdout:
            for path in paths:
                if not path.parent.is_dir() or path.is_dir():
                    raise ExportError("Invalid output destination; use an existing directory.")
                if not args.overwrite and (path.exists() or path.is_symlink()):
                    raise ExportError(
                        "Output already exists; choose a different path or use --overwrite."
                    )
        with Client(
            timeout=args.timeout, sca_timeout=args.sca_timeout, max_pages=args.max_pages
        ) as client:
            client.login(credentials=_credentials, tan=_secret, notify=_message)
            account = _choose_account(client.accounts(), args.account)
            result = client.transactions(
                account, all_history=args.all, tan=_secret, notify=_message
            )
        if result.history_status == "limited_by_sca":
            _message("History limited by bank approval. Use --all to request older transactions.")
        try:
            contents = [
                export_csv(result.pages, booked_only=args.booked_only)
                if fmt == "csv"
                else export_json(result.pages)
                for fmt in formats
            ]
        except (ValueError, ArithmeticError, RecursionError):
            raise ExportError("Could not serialize bank transaction data.") from None
        if stdout:
            sys.stdout.buffer.write(contents[0])
            sys.stdout.buffer.flush()
        else:
            _publish(zip(paths, contents), args.overwrite)
    except ExportError as error:
        _message(f"Error: {error}")
        return 1
    except (EOFError, KeyboardInterrupt):
        _message("Export cancelled.")
        return 1
    except OSError:
        _message("Error: Local input or output failed.")
        return 1
    return 0
