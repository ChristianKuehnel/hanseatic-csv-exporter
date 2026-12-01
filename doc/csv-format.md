# Transaction CSV format

The CSV is the exporter's stable, spreadsheet-friendly format. This document
defines the v1 column contract independently of the bank's JSON schema and
maps every column to its source field in the bank's enriched transaction
response. The mapping still needs to be verified against Hanseatic's responses
for GenialCard.

See [bank-api-fields.md](bank-api-fields.md) for the complete description of
every JSON field the bank returns.

## File layout

- UTF-8 encoded, comma-delimited, Unix line endings (`\n`), with a header row
  even when there are no transactions.
- Standard CSV quoting (RFC 4180): cells containing commas, double quotes, or
  line breaks are enclosed in double quotes; any double quotes inside a quoted
  cell are escaped by doubling them (`""`).
- One row per included transaction, in the order the bank returned them (newest
  first within each page). Do not merge records that share a transaction ID or
  conflate a pending transaction with its booked counterpart.
- Use an empty cell when a value is unavailable. Do not substitute zero, guess
  a currency, or infer a booking date from the transaction date.

## Columns

The CSV has 13 columns in this fixed order:

| Column | Source JSON field(s) | Type in CSV | Always present? |
|---|---|---|---|
| `transaction_id` | `transactionId` | Plain text string | Yes (empty string when absent) |
| `booking_date` | `date` | `YYYY-MM-DD` | No (empty when absent) |
| `transaction_date` | `transactionDate` | `YYYY-MM-DD` | No (empty when absent) |
| `transaction_time` | `transactionTime` | `HH:MM` or `HH:MM:SS.sss` with optional timezone | No (empty for accounting entries) |
| `amount` | `amount` | Signed decimal number, dot as separator, no exponent notation | Yes (may be `0` for pending authorisations) |
| `currency` | `currencyCode` | Numeric ISO 4217 code (e.g. `978` for EUR) | No (empty when bank does not supply it) |
| `description` | `description` | Plain text string (may include reference codes, amounts, currency) | Yes (empty when absent) |
| `recipient_name` | `recipientName` | Plain text string | Yes (empty for most card transactions; populated with the cardholder's own name on bank accounting entries) |
| `status` | `booked` | `booked`, `pending`, or empty | Yes (empty when the bank does not send `booked`) |
| `credit_debit_key` | `creditDebitKey` | Plain text string | No (empty when the bank does not supply it) |
| `mcc` | `mcc` | Numeric string (e.g. `5999`) | No (empty when the enrichment provider does not supply it) |
| `foreign_amount` | `foreignAmount` | Text in European format with comma as decimal separator (e.g. `14,50 EUR`) | No (empty for domestic transactions and accounting entries) |
| `transaction_type` | Derived from `creditDebitKey` + `amount` | One of four classification strings | Yes |

### `transaction_id`

Source: `transactionId`. The bank-provided identifier as plain text. The exporter
does not generate IDs and does not drop leading zeros. For bank accounting
entries (`LS-EINZUG`), this field is an empty string. The value is safe for
spreadsheet use; no formula-injection protection is needed because transaction
IDs contain only digits.

### `booking_date`

Source: `date`. The date the transaction was booked on the account, converted
from the bank's `DD.MM.YYYY` format to ISO-8601 `YYYY-MM-DD`. Empty for
transactions that do not include a booking date. The exporter does not infer a
booking date from the transaction date.

### `transaction_date`

Source: `transactionDate`. The date the transaction occurred (purchase time on
the card network), converted from `DD.MM.YYYY` to `YYYY-MM-DD`. For settled
card transactions this usually matches the booking date; for pending
authorisations it may be earlier. When the bank does not supply it the cell is
empty.

### `transaction_time`

Source: `transactionTime`. The time of day when the transaction was authorised,
in 24-hour notation. Card-authorisation rows typically include `HH:MM` or
`HH:MM:SS` with optional fractional seconds and/or a timezone offset.
Accounting-settlement rows (such as `Kartenabrechnung`) omit the time entirely,
so this column is empty. The exporter validates the time against ISO-8601 and
returns an empty cell for malformed values.

### `amount`

Source: `amount`. Signed decimal amount in the card's home currency, expressed
with a dot as decimal separator. Positive for credits and refunds, negative for
debits, and `0` for pending authorisations that have not yet posted. The exporter
serialises amounts as full-precision decimals: no thousands separators, no
exponent notation, and the original precision preserved. For example, an authorisation
for `-12.3400` is written as `-12.3400`, not `-12.34`.

The exporter validates each amount during CSV export and raises a
`ValueError` for unrecognisable values (e.g. strings starting with `=`). The
raw JSON export always preserves the original value.

### `currency`

Source: `currencyCode`. The numeric ISO 4217 currency code as an integer in the
JSON response. The exporter writes it as text (e.g. `978` for EUR). For most
Hanseatic credit-card accounts this is always `978`, but foreign-currency
transactions still carry the same code because the bank converts them
internally. The cell is empty when the bank does not supply the field.

### `description`

Source: `description`. The human-readable label shown on the card statement. It
may include a merchant reference code (e.g. `WWW.AMAZON* BT3XU8PA4 LUXEMBOURG`),
the merchant name, location, and sometimes the amount and currency repeated. The
exporter writes the value as plain text; if the first non-whitespace character
is `=`, `+`, `-`, or `@`, or if the text starts with a tab, carriage return, or
newline, a single quote is prepended for spreadsheet safety.

### `recipient_name`

Source: `recipientName`. For most card transactions the bank does not populate
this field, so the CSV cell is empty. For bank accounting entries
(`LS-EINZUG`), the exporter writes the cardholder's own name as returned by the
bank (e.g. `Max Mustermann`). If the value contains special characters that
require CSV quoting or formula-injection protection, the exporter handles it the
same way as `description`.

### `status`

Source: `booked`. The exporter maps the bank's boolean value to readable text:
`true` → `booked`, `false` → `pending`, absent → empty string. Settlement rows
(`LS-EINZUG`) are always booked.

### `credit_debit_key`

Source: `creditDebitKey`. The bank's internal classification key for the row.
Typical values observed in production data:

| Value | Meaning |
|---|---|
| `KARTEN-UMS.` | Standard card transaction (purchase, refund, or pending authorisation) |
| `LS-EINZUG` | Direct-debit accounting settlement (credit-card bill payment) |

Other values may appear; the exporter writes whatever the bank supplies. The
cell is empty when the field is absent. This column allows users to filter out
settlement rows or classify transactions in spreadsheets.

### `mcc`

Source: `mcc` at the top level of the transaction object. The Merchant Category
Code is a four-digit numeric string assigned by the bank's enrichment provider
(Snowdrop). Examples:

| MCC | Category |
|---|---|
| `5999` | Retail, miscellaneous |
| `7512` | Car rental |
| `5411` | Grocery stores, supermarkets |
| `7841` | Motion-picture theatres, streaming |
| `6011` | Financial institutions, ATM |

The enrichment provider does not guarantee MCC availability for every merchant;
the cell is empty when the code is not resolved. Settlement rows always have an
empty MCC.

### `foreign_amount`

Source: `foreignAmount`. The original purchase amount plus currency symbol in
European format (comma as decimal separator, e.g. `14,50 EUR`). Present when the
transaction was authori sed in a currency different from the card's home
currency and the bank performed conversion. The cell is empty for domestic
transactions, pending authorisations with `0` amount, and accounting entries.

Because the value contains a comma, CSV quoting is applied automatically by the
writer (e.g. `"14,50 EUR"`).

### `transaction_type`

Source: **Derived** from `creditDebitKey` and `amount`. The exporter classifies
each row into one of four categories:

| Value | When it applies |
|---|---|
| `settlement` | `creditDebitKey` is `LS-EINZUG` (bank accounting entry) |
| `card_refund` | `creditDebitKey` is `KARTEN-UMS.` and `amount > 0` |
| `pending_authorisation` | `creditDebitKey` is `KARTEN-UMS.` and `amount == 0` |
| `card_transaction` | `creditDebitKey` is `KARTEN-UMS.` and `amount < 0` (default) |

This column is always present and never empty. It enables spreadsheet filtering
and aggregation without parsing `credit_debit_key` and `amount` separately.

## Spreadsheet safety

For text cells (`transaction_id`, `booking_date`, `description`, `recipient_name`,
`credit_debit_key`, `foreign_amount`), the exporter prefixes a single quote if
the cell's first non-whitespace character is `=`, `+`, `-`, or `@`, or if the
text starts with a tab, carriage return, or newline. This prevents spreadsheet
applications from interpreting the value as a formula. Numeric cells
(`amount`) and structured date/time cells are never prefixed.

All text cells containing commas, double quotes, or line breaks are enclosed in
double quotes per RFC 4180.

## Transaction-type summary

The two primary row types in the bank's data have distinct characteristics in
the CSV:

### Card transactions (`KARTEN-UMS.`)

- `transaction_id`: Non-empty numeric string.
- `credit_debit_key`: `KARTEN-UMS.`
- `recipient_name`: Empty.
- `transaction_type`: `card_transaction`, `card_refund`, or `pending_authorisation`.
- `mcc`: Populated for most merchants.
- `transaction_time`: Present (authorisation time).
- `foreign_amount`: Present when bought abroad.
- `creditorID`, `mandateReference`, `recipientIban`, `recipientBic`: Absent
  from the CSV (these are bank-account fields, not card fields).

### Accounting-settlement rows (`LS-EINZUG`)

- `transaction_id`: Empty string.
- `credit_debit_key`: `LS-EINZUG`.
- `recipient_name`: Cardholder's own name (from `recipientName`).
- `transaction_type`: `settlement`.
- `mcc`: Empty.
- `transaction_time`: Empty (no authorisation time for accounting entries).
- `foreign_amount`: Empty.
- `currency`: `978` (always EUR for settlements).
- `description`: Typically `Kartenabrechnung MM/YYYY Hanseatic Bank`.

## Synthetic example

The following rows are illustrative and do not represent actual bank data.

```csv
transaction_id,booking_date,transaction_date,transaction_time,amount,currency,description,recipient_name,status,credit_debit_key,mcc,foreign_amount,transaction_type
918273645102938,2026-11-29,2026-11-27,18:05,-12.99,978,"STREAMFLIX *PREMIUM SUB STREAMFLIX.COM 14,50 EUR",,booked,KARTEN-UMS.,7841,"14,50 EUR",card_transaction
827461093857261,2026-11-27,2026-11-27,14:22,0,978,STREAMFLIX +35316123456,,pending,KARTEN-UMS.,7841,"0 EUR",pending_authorisation
736451029384756,2026-11-21,2026-11-17,09:33,-78.90,978,MEINMARKT MUNCHEN OS,,booked,KARTEN-UMS.,5411,"78,90 EUR",card_transaction
847562930184756,2026-11-17,2026-11-15,16:42,-45.50,978,ET Car Hire Paris,,booked,KARTEN-UMS.,7512,"45,50 EUR",card_transaction
658374920185647,2026-11-12,2026-11-10,21:18,-32.40,978,WWW.AMAZON* M729D3K81 LUXEMBOURG,,booked,KARTEN-UMS.,5999,"32,40 EUR",card_transaction
658374920185648,2026-11-12,2026-11-10,21:20,32.40,978,"WWW.AMAZON* P841F2M93 LUXEMBOURG 32,40 EUR 32,40 EUR",,booked,KARTEN-UMS.,5999,"32,40 EUR",card_refund
,2026-11-29,2026-11-29,,,978,Kartenabrechnung 11/2026 Hanseatic Bank,Max Mustermann,booked,LS-EINZUG,,,settlement
```

The example above shows all five transaction types. The last row is an
accounting-settlement entry with an empty `transaction_id`, the cardholder's
name as `recipient_name`, and a `transaction_type` of `settlement`.

## Unexported bank fields

The CSV exports a curated subset of the bank's response. The following fields
appear in the JSON but not in the CSV:

- `merchantData` — Full enrichment object (merchant name, website, category,
  geo-coordinates, Snowdrop identifiers, images). Available in JSON only.
- `merchantName` — Extracted merchant name. Available in JSON only.
- `location` — Enriched `city country` string. Available in JSON only.
- `city`, `address`, `postcode`, `country` — Flattened enrichment location
  fields. Available in JSON only.
- `transactionDateTime` — Combined ISO-8601 timestamp with timezone. Available
  in JSON only.
- `conversionRate` — Exchange rate when the bank converted currency. Available
  in JSON only.
- `accountingMonth` — Billing period (`MM.YYYY`). Available in JSON only.
- `posTransaction` — Whether the authorisation was at a physical POS terminal.
  Available in JSON only.
- `recipientBic`, `recipientIban`, `creditorID`, `mandateReference` — SEPA
  mandate fields. Present in JSON for settlement rows; empty for card
  transactions. Available in JSON only.
- `creditDebitKeyPhraseCompatible` — Sanitised version of the credit/debit key.
  Available in JSON only.
- `foreignAmount` — The bank's original-amount text (European format) is
  included in the CSV as `foreign_amount`; however, the raw JSON preserves the
  exact casing and spacing the bank returns.
- `booked` — The bank's boolean is mapped to `status` text in CSV; the raw
  boolean is preserved in JSON.
- `currencyCode` — The numeric ISO code is exported as `currency` in CSV; the
  JSON preserves it as an integer.
- `more`, `moreWithSCA` — Pagination flags at the page level. Available in JSON
  only.

For a complete description of every JSON field, see
[bank-api-fields.md](bank-api-fields.md).
