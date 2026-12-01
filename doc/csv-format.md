# Transaction CSV format

The CSV is the exporter's stable, spreadsheet-friendly format. This document
defines the v1 column contract independently of the bank's JSON schema. The
mapping still needs to be verified against Hanseatic's responses for GenialCard.

## File layout

- UTF-8, comma-delimited, with a header even when there are no transactions.
- Standard CSV quoting: enclose cells containing commas, double quotes, or line
  breaks in double quotes, and double any quotes inside a quoted cell.
- One row per included transaction, in retrieval order. Do not merge records
  that share an ID or conflate a pending transaction with its booked counterpart.
- Use an empty cell when a value is unavailable. Do not substitute zero,
  guess a currency, or infer a booking date from the transaction date.

## Columns

Columns appear in this fixed order:

| Column | Contents |
|---|---|
| `transaction_id` | Bank-provided identifier as text. Do not generate IDs or drop leading zeros. |
| `booking_date` | Booking date as `YYYY-MM-DD` when available. |
| `transaction_date` | Transaction date as `YYYY-MM-DD` when available. |
| `transaction_time` | Transaction time in 24-hour ISO 8601 notation when available. Preserve source precision and any verified UTC offset; do not assume a time zone. |
| `amount` | Signed decimal amount with a decimal point, no thousands separators, and no exponent notation. Preserve source sign and precision; do not round or infer a sign. |
| `currency` | Verified currency code associated with the exported amount, if available. |
| `description` | Bank-provided description. |
| `recipient_name` | Bank-provided recipient name, if available. |
| `status` | `booked` or `pending` when verifiable; otherwise empty. |

For spreadsheet safety, prefix a text cell with a single quote if its first
non-whitespace character is `=`, `+`, `-`, or `@`, or if it starts with a tab,
carriage return, or newline. Apply normal CSV quoting after this step. Do not
escape amounts that have been validated as numbers. For unmodified text and
fields outside the CSV contract, use the separate raw JSON export.

## Synthetic example

```csv
transaction_id,booking_date,transaction_date,transaction_time,amount,currency,description,recipient_name,status
example-001,2026-03-04,2026-03-03,09:15:27,-12.3400,EUR,"Café, ""Nord""",Café Nord,booked
example-002,,2026-03-05,,3.50,,Example refund,,pending
```

These are illustrative rows, not evidence of which values or fields the bank
returns. Verify the source-field mapping, including pending records, currency
availability, and purchase/refund signs, before claiming GenialCard support.
Refine the mapping as needed without changing the CSV header or column meanings.
