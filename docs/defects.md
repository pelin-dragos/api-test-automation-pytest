# Defects found or confirmed by the automated tests

Application under test: Toolshop 2.0 (MIT), commit `fbe6d41`. Each defect below is documented by a test marked `@pytest.mark.xfail` and `@pytest.mark.defect("DEF-nnn")`. The tests fail on purpose today. When the application is fixed they start to pass: for `strict` tests that turns into a failure, which tells us to remove the marker. Tests documenting an *intermittent* defect are not strict, so an occasional pass (XPASS) is not an error.

IDs DEF-001 to DEF-019 come from the earlier Postman/Newman project. IDs from DEF-020 are **candidates** found by this suite and not yet in that register.

| ID | Status | Severity | Summary | Test |
|---|---|---|---|---|
| DEF-003 | Confirmed (Postman project) | Medium | Registration does not validate the e-mail address: `a@b`-style values are accepted and a clearly malformed one answers 500 (with the exception exposed) **after the account has already been created** | REG-012 |
| DEF-004 | Confirmed (Postman project) | Medium | A validation error on `POST /users/change-password` answers 302 (redirect) when the client does not send `Accept: application/json`, instead of 422 | PWD-009 |
| DEF-005 | Confirmed (Postman project) | Medium | The password reset answers differently for a known and an unknown address, so anyone can find out who has an account | PWD-010 |
| DEF-007 | Confirmed (Postman project) | Medium | `GET /products?sort=<unknown column>,asc` and `sort=,asc` return 500 instead of a client error | SRT-006 |
| DEF-008 | Confirmed (Postman project) | Medium | Server error responses contain the exception class, the file and a stack trace (seen on the related-products route for an unknown product, on refresh without a token and on a contact message without a name) | PRD-006, SEC-006 |
| DEF-009 | Confirmed (Postman project) | Medium | `POST /payment/check` answers "Payment was successful" for an unknown or missing payment method | PAY-015 |
| DEF-010 | Confirmed (Postman project) | Medium | An empty cart can be turned into an invoice (201) | INV-026 |
| DEF-011 | Confirmed (Postman project) | High | Any logged-in customer can change the status of another customer's invoice | INV-027 |
| DEF-012 | Confirmed (Postman project) | High | Any logged-in customer can change the status of another customer's contact message | CON-025 |
| DEF-015 | Confirmed (Postman project) | Medium | A favourite can be read by id by any logged-in customer; the owner is not checked (deleting someone else's favourite is silently ignored) | FAV-009 |
| DEF-017 | Confirmed (Postman project) | High | Anyone, even without a token, can create products and change their price | SEC-003, SEC-004 |
| DEF-018 | Confirmed (Postman project) | Medium | Brands and categories can be created without the administrator role | SEC-005 |
| DEF-020 | Candidate | Medium | `GET /products/{unknown id}/related` returns 500; an unknown product is a 404 on `GET /products/{id}` | PRD-005 |
| DEF-021 | Candidate | Low | Searching for `%` or `_` returns the whole catalogue: the characters are used as SQL wildcards instead of plain text | SRC-011 |
| DEF-022 | Candidate, intermittent | High | `sort=co2_rating,desc` can repeat some products and skip others when read page by page (50 ids returned, 48 distinct); products with the same rating have no secondary order. Seen on a freshly seeded database, not after other tests had run | SRT-007 |
| DEF-023 | Candidate | Medium | `PUT /carts/{id}/product/quantity` for a product that is not in the cart answers 200 "item added or updated" but changes nothing | CRT-023 |
| DEF-024 | Candidate | Medium | The location discount is applied to every product, not only to products flagged `is_location_offer` | CRT-024 |
| DEF-025 | Candidate | Medium | London (latitude 51, longitude 0) never gets its 25% discount: a longitude of 0 is treated as "no coordinates" | CRT-025 |
| DEF-026 | Candidate | High | Stock is never checked: a cart accepts any quantity (1,000,000,002 units were added to one cart) and an invoice can cover more units than are in stock | CRT-026, INV-028 |
| DEF-027 | Candidate | Medium | Invoice amounts are not rounded to cents (for example total 36.5845, eco discount 1.9255) | PRI-007 |
| DEF-028 | Candidate | High | `POST /invoices` with `payment_method` `credit-card` and invalid or missing details returns 500 instead of a validation error | INV-029 |
| DEF-029 | Candidate | High | The cart is not consumed by checkout: the same cart can be invoiced again and again, creating duplicate invoices | INV-030 |
| DEF-030 | Candidate, intermittent | Low | Setting an invoice to the status it already has answers 404 "Invoice not found" when it happens within the second of the previous change (nothing changed, so the update is reported as "not found") | INV-031 |
| DEF-031 | Candidate | Medium | The maximum customer age is meant to be 75 (the message says so) but customers up to 93 are accepted: the date object is modified by the first check (minus 18 years) and reused by the second (minus 75 more) | REG-013 |
| DEF-032 | Candidate | High | Changing your e-mail to one that is already in use answers 403 and puts the raw SQL error, including the other customer's address, in the response | PRF-018 |
| DEF-033 | Candidate | Medium | A profile update accepts a malformed e-mail address (`abc`) | PRF-019 |
| DEF-034 | Candidate | High | Any customer can search all customers and read their e-mail address and date of birth (`GET /users/search`) | PRF-020 |
| DEF-035 | Candidate | Medium | A customer can change administrative fields of their own account with a profile update, for example disable it (`enabled`) or reset the failed-login counter | PRF-021 |
| DEF-036 | Candidate | Medium | `GET /users/refresh` without a token returns 500 and exposes the exception instead of 401 | AUT-009 |
| DEF-037 | Candidate | High | A password reset sets the same fixed password (`welcome02`) for every account and e-mails it in clear text | PWD-011 |
| DEF-038 | Candidate | Low | A password reset without an e-mail address answers 404 instead of a validation error | PWD-012 |
| DEF-039 | Candidate | High | A visitor's contact message without a name or an address returns 500 and exposes the exception; the message is stored anyway | CON-021 |
| DEF-040 | Candidate | Medium | A sender name of more than 60 characters returns 500 although validation allows 120 | CON-022 |
| DEF-041 | Candidate | Medium | `GET /messages/{id}` for an unknown message, or one that belongs to someone else, answers 200 with an empty list instead of 404 | CON-023 |
| DEF-042 | Candidate | High | Any customer can add a reply to another customer's contact message | CON-024 |
| DEF-043 | Candidate | Low | Changing the status of, or attaching a file to, a contact message that does not exist reports success | CON-026 |

## Status of the 19 defects from the Postman project, on Toolshop 2.0

| ID | On 2.0 | Where |
|---|---|---|
| DEF-001 search misses words inside words | Not reproduced | SRC-004 (regression check) |
| DEF-002 postcode lookup depends on spacing | Not tested: the lookup is not part of this API | - |
| DEF-003 registration accepts invalid e-mail | Reproduced | REG-012 |
| DEF-004 validation answers 302 without JSON accept | Reproduced | PWD-009 |
| DEF-005 reset reveals whether an account exists | Reproduced | PWD-010 |
| DEF-006 `/totp/login/totp` answers 500 | Not reproduced (answers 401) | SEC-008 (regression check) |
| DEF-007 unknown sort column answers 500 | Reproduced | SRT-006 |
| DEF-008 stack traces in error responses | Reproduced | PRD-006, SEC-006 |
| DEF-009 unknown payment method accepted | Reproduced | PAY-015 |
| DEF-010 empty cart can be invoiced | Reproduced | INV-026 |
| DEF-011 any customer can change another's invoice status | Reproduced | INV-027 |
| DEF-012 any customer can change another's message status | Reproduced | CON-025 |
| DEF-013 invoice PDF generation fails | Not testable: needs the background job | INV-025 (status only) |
| DEF-014 another customer's invoice PDF can be downloaded | Not testable: needs the background job | - |
| DEF-015 favourites skip the owner check | Reproduced | FAV-009 |
| DEF-016 carts are open to anyone who knows the id | Behaviour confirmed, no test: carts are anonymous by design (guest checkout), so the expected rule needs a product decision | - |
| DEF-017 anyone can create products and change prices | Reproduced | SEC-003, SEC-004 |
| DEF-018 brands and categories created without admin | Reproduced | SEC-005 |
| DEF-019 `/refresh` rate limit is cleared by the request that triggers it | Not tested on purpose: `POST /refresh` wipes the database without authentication | - |

`POST /refresh` is itself a finding: any anonymous caller can reset the whole database. The test suite never calls it.

## Not reproduced

- **DEF-001** (search misses words that contain the term): not reproduced on 2.0. `SRC-004` searches for fragments inside words and passes; it stays as a regression check.
- **DEF-013 / DEF-014** (invoice PDF fails to generate; another customer's PDF can be downloaded): the PDF is produced by a background job (`invoice:generate`, run by cron) that this test stack does not start, so these defects cannot be checked here. `INV-025` only checks the status before generation.

## Observations to confirm with the product owner

These behaviours are recorded by tests as "observed", but nobody has said they are intended:

- Filtering by a **parent category** (for example "Hand Tools") returns no products; only leaf categories return products.
- The default listing **hides rental products**; `GET /products/search` includes them.
- Invalid `page` values (0, negative, text) silently serve page 1.
- `between` with an incomplete range is ignored, and `between=name,1,5` is accepted for any column.
- A flag such as `eco_friendly=false` does not filter at all.
- Coordinates sent when *adding* an item to a cart are ignored; only those given when the cart is created count.
- Any customer can set the status of their **own** invoice (for example to `SHIPPED`), which should normally be an administrator action.
- A customer who has an invoice cannot be deleted (409 "used elsewhere"); test customers are therefore left behind and disappear when the test database is reset.
- Administrator accounts are exempt from the lockout after three wrong passwords, so they can be guessed without limit.
- Contact messages accept only **empty `.txt` files** as attachments ("Currently we only allow empty files").
- `PATCH` with a `password` or `role` field answers 200 but changes nothing (the fields are ignored, which is safe, but the answer suggests success).
- Someone who turns exactly 18 today is rejected; they are accepted the next day.
- Markup such as `<script>` is stored as plain text in names and messages; the front end is responsible for escaping it.
- E-mails are sent for registration, contact messages and password resets; the registration and reset e-mails carry credentials or password material.
