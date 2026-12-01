# Hanseatic protocol notes

Primary source: [SyncusGnampfus at `c9afb070911cda5fea27beec91a90274d011f1c3`](https://github.com/gnampf1/SyncusGnampfus/tree/c9afb070911cda5fea27beec91a90274d011f1c3). The table refers to `src/de/gnampf/syncusgnampfus/hanseatic/HanseaticSynchronizeJobKontoauszug.java`. Routes were decoded from Base64 locally.

| Lines | Method and route | Request and response |
|---|---|---|
| 50–58 | `GET https://meine.hanseaticbank.de/de/register/sign-in` | HTML with `BASIC_AUTH`, `NORTHLAYER_BASE_URL`, `NORTHLAYER_CLIENT_KEY`, `NORTHLAYER_CLIENT_SECRET`. No user credentials. |
| 60–80 | `POST /token` | `Authorization: Bearer undefined`; URL-encoded form `grant_type=client_credentials`, `client_id`, `client_secret`; returns `access_token`. |
| 79–111 | `POST /token` | Discovered Basic authorization; form `grant_type=hbSCACustomPassword`, `password`, `loginId`; returns `access_token` or `id_token` containing unverified `sca_id` metadata. |
| 104–149 | `GET /openScaBroker/1.0/customer/{loginId}/status/{scaId}` | Client bearer token; returns `status`, `scaType` when pending, and optionally `resultData.DEVICETOKEN` on completion. `open` and `accepted` are not completion. |
| 151–188 | `POST /token` | Basic authorization. SMS: form `grant_type=hbSCACustomPassword`, `loginId`, `otp`, `scaId`. App: after approval, submit the password form once more, with `DEVICETOKEN` when returned. Requires `access_token`; use returned `token_type` (Bearer default). |
| 193–198 | **Not sent:** `PUT /pairingSecureApp/1.0/activateCreditCards` | User token, no body. Name suggests card activation/pairing. The reference checks HTTP 200 but does not establish side effects or whether this is required. |
| 200–232 | `GET /customerportal/1.0/accounts?skipCache=false` | User authorization; array of accounts; reference matches `customerNumber` to login ID and uses `accountNumber` as the identifier. No verified product discriminator is used. |
| 235–261 | `GET /transaction/1.0/transactionsEnriched/{accountNumber}` | User authorization; `page` starts at 1, `withReservations=true`, `withEnrichments=true`. Response object with `transactions`, `more`, `moreWithSCA`. |
| 350–368 | `POST /scaBroker/1.0/session` | User authorization; JSON `{"initiator":"ton-sca-fe","lang":"de","session":"<user authorization>"}`; returns `scaType`, `scaUniqueId`. |
| 369–436 | `GET /scaBroker/1.0/status/{scaUniqueId}` for app; `PUT` to that path with `{"otp":"<TAN>"}` for SMS | User authorization; returns `status`, `resultCode`. `complete` plus numeric `200` permits restart; `open`/`accepted` permit bounded status reads, never resubmission of a TAN. |

`HanseaticSynchronizeBackend.java` (7–16) names the upstream device-token storage key. This exporter only uses a returned token in memory for the current login. The shared `SyncusGnampfusSynchronizeJobKontoauszug.java` describes Base64 decoding (262–269), common headers and cookie handling (354–465), and transport (468–575). This tool uses scoped session cookies, TLS verification, its own user agent, and rejects redirects.

`more` continues ordinary pagination. If only `moreWithSCA` is set, the default result is limited; `--all` requests approval and restarts at page 1, discarding the pre-approval pass. Absent flags default to false as in the reference; malformed flags, repeated data pages, empty continuation pages, and a second history gate after approval are errors. The page limit covers both passes.

The primary job (269–346, 452–473) uses `date`, `transactionDate`, `transactionTime`, `amount`, `booked`, `transactionId`, `description` and `recipientName`, among others. The exporter exports `currencyCode` from the bank's response (typically `978` for EUR) and the enriched merchant data (`mcc`, `merchantName`, `location`) at the top level. It also exports `creditDebitKey`, `foreignAmount`, and derives `transaction_type` for each row. Upstream matches records by ID plus amount, sometimes falling back to dates and description (shared job, 272–327). The exporter preserves all records including identical individual rows; it does not apply the upstream deduplication rules. Explicit boolean `booked` values map to booked/pending; unknown status stays blank.

## Enrichment provider

The enriched transaction endpoint adds merchant identification and location data from Snowdrop. Fields such as `merchantData`, `merchantName`, `location`, `city`, `country`, and `mcc` are populated by this provider. Snowdrop identifiers (`merchantData.id`, `merchantData.img`, `merchantData.categoryImg`) are internal and not part of the CSV contract. See [bank-api-fields.md](doc/bank-api-fields.md) for the full field inventory and [csv-format.md](doc/csv-format.md) for the CSV column mapping.

## Uncertainties and attribution

- The primary reference discovers the API origin and branches on `SMS` versus other challenge types. The [MoneyMoney Hanseatic extension at `3aa2a07179003f270c565eacdd47d7f8ac0fcdae`](https://github.com/davyd15/moneymoney-hanseaticbank/blob/3aa2a07179003f270c565eacdd47d7f8ac0fcdae/HanseaticGenialcard.lua) identifies `connecthb.hanseaticbank.de` (line 61) and uses `APP` as an app fallback label (578–587, 615–652, 763–797). The exact on-wire app literal is not independently confirmed. Only `SMS` and `APP` are accepted when a challenge type is required; unknown types and unverified terminal statuses fail closed.
- The primary README reports AWA7 testing, not GenialCard. Current configuration, operation without the activation call, compatibility and history coverage are unverified. If a read is denied, use the official portal to check the account; the exporter won't try to activate it.
- SyncusGnampfus carries GPL v2 text in `LICENSE`; its `LICENSE.MIT` applies to separately listed Scalable Capital files. The secondary project uses MIT (David Lemke). This project independently implements observed protocol behavior and contains no copied upstream code.
