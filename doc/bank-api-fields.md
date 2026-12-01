# Bank API transaction fields

The bank returns pages of transactions from the enriched endpoint
`/transaction/1.0/transactionsEnriched/{accountNumber}`.
Each page is a JSON object containing a `transactions` array, a `more` flag, and a
`moreWithSCA` flag.

## Page-level fields

| Field | Type | Always present | Notes |
|---|---|---|---|
| `transactions` | array | Yes | Array of transaction objects. May be empty if no new records are available. |
| `more` | boolean | Yes | `true` means the current page is not the last; call with `page + 1`. |
| `moreWithSCA` | boolean | Yes | `true` means older pages are available but require separate bank approval (`--all`). |

## Transaction object fields

The table lists every field the bank may return for a transaction, its JSON type, and
what the exporter does with it. Fields marked _never_ are not sent in the enriched
response; fields marked _sometimes_ depend on transaction type and enrichment state.

### Identifiers and dates

| Field | Type | Notes |
|---|---|---|
| `transactionId` | string or integer or empty string | Unique identifier for the transaction record. May be empty for accounting-summary rows. The exporter uses it for CSV output and deduplication. |
| `date` | string | Booking date in `DD.MM.YYYY` format. Mapped to ISO-8601 in CSV output. |
| `transactionDate` | string | Transaction date in `DD.MM.YYYY` format (purchase time on card network). Always present. |
| `transactionTime` | string | Time of day `HH:MM` or `HH:MM:SS.sss`. Only present on card-authorisation rows; omitted on accounting entries. |
| `transactionDateTime` | string | Combined ISO-8601 timestamp with timezone offset (e.g. `2026-11-27T14:22:10+01:00`). Used internally; preserved in JSON output. |

### Amount and currency

| Field | Type | Notes |
|---|---|---|
| `amount` | number | Net amount in the card's home currency. Positive for credits, negative for debits, `0` for pending authorisations. The exporter serialises this as a precise `Decimal` in both JSON and CSV. |
| `currencyCode` | integer | Numeric ISO 4217 currency code. `978` is EUR; other values appear for foreign-currency purchases. Preserved in JSON; not written to CSV. |
| `foreignAmount` | string or empty | Original purchase amount plus currency symbol (e.g. `14,50 EUR`). European format with comma as decimal separator. Empty for domestic transactions or accounting entries. |
| `conversionRate` | string or null | Exchange rate applied by the bank, European format (e.g. `1,05`). Present only when `foreignAmount` differs from `amount` and is not `null`. |

### Status

| Field | Type | Notes |
|---|---|---|
| `booked` | boolean | `true` for settled transactions, `false` for pending authorisations. Unknown is absent. The exporter maps `true` → `booked`, `false` → `pending`, absent → blank in CSV. |

### Credit / debit classification

| Field | Type | Notes |
|---|---|---|
| `creditDebitKey` | string | Internal key indicating debit or credit type (e.g. `KARTEN-UMS.` for card transactions, `LS-EINZUG` for direct-debit settlements). Not written to CSV. |
| `creditDebitKeyPhraseCompatible` | string | Sanitised version replacing hyphens with underscores (e.g. `KARTEN_UMS_`). Sometimes absent. |

### Description and merchant

| Field | Type | Notes |
|---|---|---|
| `description` | string | Human-readable label shown on the card statement (e.g. `WWW.AMAZON* BT3XU8PA4 LUXEMBOURG`). May include a reference code, amount, and currency repeated. Exported to CSV as-is. |
| `merchantName` | string | Extracted merchant name after enrichment (e.g. `WWW.AMAZON`). May be a truncated or normalised version of `description`. Exported as `recipient_name` in CSV. Empty for bank accounting entries. |
| `mcc` | string or null | Merchant Category Code (numeric string, e.g. `5999`). Mapped from `merchantData` when available. |

### Enriched merchant data (`merchantData`)

Present on every transaction. Some inner fields may be `null`.

| Field | Type | Notes |
|---|---|---|
| `merchantData.id` | string | Internal Snowdrop merchant identifier (UUID-like). Never sent outside the bank. |
| `merchantData.name` | string | Canonical merchant display name (e.g. `Amazon`). |
| `merchantData.website` | string or null | Merchant homepage URL. May be empty. |
| `merchantData.img` | string | Absolute URL to the merchant logo, or an internal slug (e.g. `HanseaticBank`) for the bank itself. |
| `merchantData.categoryImg` | string | Absolute URL to the category icon image. |
| `merchantData.category` | string or null | Human-readable top-level category (e.g. `Shopping`, `Travel`, `Finance & Insurance`). |
| `merchantData.categories` | array of strings | Granular category tags (e.g. `["store", "car_rental"]`). May be empty. |
| `merchantData.streetName` | string or null | Street name from merchant profile. Rarely present. |
| `merchantData.houseNumber` | string or null | House number from merchant profile. Rarely present. |
| `merchantData.city` | string or null | City from merchant profile. Often present for online merchants. |
| `merchantData.postalCode` | string or null | Postal code from merchant profile. Rarely present. |
| `merchantData.latitude` | number or null | Geo-coordinate from enrichment. Rarely present. |
| `merchantData.longitude` | number or null | Geo-coordinate from enrichment. Rarely present. |
| `merchantData.mcc` | string or null | Merchant Category Code. Sometimes overridden at the top level of the transaction. |
| `merchantData.merchant_name` | string or null | Full raw merchant name seen on the network. May include location and amount. |
| `merchantData.country` | string or null | Country code (e.g. `DEU`, `LUX`, `ESP`). |
| `merchantData.requestId` | string (UUID) or null | Internal enrichment trace ID. |
| `merchantData.requestTimestamp` | string or null | Epoch-millisecond timestamp of the enrichment request. |

### Enriched location (flattened from `merchantData`)

| Field | Type | Notes |
|---|---|---|
| `location` | string | Combined `city country` string with a leading space. Derived from enrichment; may be empty. |
| `city` | string | Enriched city name. Sometimes differs from the raw `description`. |
| `address` | string or empty | Synthesised merchant address line. Mostly empty. |
| `postcode` | string or empty | Enriched postal code. Often empty. |
| `country` | string | Enriched country code. Redundant with `merchantData.country` in most rows. |

### Mandate and payment details (SEPA-style fields)

Present on most rows but typically empty for card transactions.

| Field | Type | Notes |
|---|---|---|
| `recipientBic` | string | BIC of the counterparty. Empty for card transactions; present on accounting entries (e.g. `BYLADEM1001`). |
| `recipientIban` | string | IBAN of the counterparty. Empty for card transactions; present on accounting entries. |
| `recipientName` | string | Name of the counterparty. Empty for card transactions; present on accounting entries with the cardholder's own name for settlements. |
| `creditorID` | string | SEPA creditor identifier. Empty for card transactions. |
| `mandateReference` | string | Mandate reference for direct-debit entries. Empty for card transactions. |

### Period metadata

| Field | Type | Notes |
|---|---|---|
| `accountingMonth` | string or null | Billing period of the transaction in `MM.YYYY` format (e.g. `12.2026`). Present on settled transactions; omitted on pending authorisations. |
| `posTransaction` | boolean | `true` if the transaction was recorded at a point-of-sale terminal; `false` for e-commerce, card-not-present, or accounting entries. Always present. |

## Notes on availability

- **Accounting entries** (credit-card settlement / `LS-EINZUG`) always have empty
  `transactionId`, `merchantName`, and the card-merchant fields. They carry
  `recipientBic`, `recipientIban`, `recipientName`, `creditorID`, and
  `mandateReference`.
- **Pending authorisations** (`booked: false`) may omit `transactionTime`,
  `accountingMonth`, and have `foreignAmount` of `0`.
- **Foreign-currency purchases** include a non-empty `foreignAmount` and a
  `conversionRate` when the bank performed currency conversion.
- The enriched merchant data (`merchantData`) and flattened location fields are
  populated by the bank's enrichment provider (Snowdrop) and are not guaranteed to
  be complete. Fields may be `null`, empty, or contain placeholder values.

## Reference

The enriched transaction endpoint is
`GET /transaction/1.0/transactionsEnriched/{accountNumber}` with parameters
`page`, `withReservations=true`, and `withEnrichments=true`. The
`enriched` suffix means the bank enriches every record with merchant identification
and location data from a third-party service. Without enrichment (older endpoints)
these fields are absent.
