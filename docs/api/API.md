# TenderIQ Bangladesh — API reference

Interactive documentation (generated from the code) is served while the API runs:

* Swagger UI: `http://localhost:8000/docs`
* ReDoc: `http://localhost:8000/redoc`
* OpenAPI JSON: `http://localhost:8000/openapi.json`

(`/docs` and `/redoc` are switched off when `ENVIRONMENT=production`.)

## Conventions

| Topic | Rule |
|---|---|
| Format | JSON, **camelCase** field names. Multipart for file uploads. |
| IDs | Integers in the database, returned as **strings** (`"id": "42"`). |
| Dates | ISO 8601 UTC with `Z` (`2027-12-20T07:00:00Z`). e-GP times are Asia/Dhaka and converted on import. Date filters (`closingFrom` etc.) are Dhaka calendar days, `YYYY-MM-DD`. |
| Errors | `{"detail": "Human-readable message", "code": "machine_code"}`. Validation errors (422): `{"detail": [{"loc": [...], "msg": "...", "type": "..."}], "code": "validation_error"}`. |
| Auth | HttpOnly cookies set by login/register: `tiq_access` (JWT, 15 min), `tiq_refresh` (opaque, 7 days, path `/api/auth`). |
| CSRF | Every POST/PUT/PATCH/DELETE under `/api` (except login and register) must send header `X-CSRF-Token` equal to the `tiq_csrf` cookie, otherwise **403 `csrf_failed`**. |
| Roles | `company_user` (one company per user) and `admin`. Admins are created with the CLI only. |

Status codes: 200 OK · 201 Created · 204 No Content · 401 not signed in / session expired · 403 wrong role, inactive account or CSRF failure · 404 not found (also for other companies' records) · 409 conflict · 413 file too large · 422 validation error · 429 too many failed logins · 503 database or model unavailable.

Legend: 🌐 public · 👤 any signed-in user · 🏢 company user · 🛡 admin

## Health

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/health` | 🌐 | Liveness. Does not touch the database. |
| GET | `/health/ready` | 🌐 | Readiness: runs `SELECT 1`; reports whether the domain model is loaded. |

## Authentication — `/api/auth`

| Method | Path | Access | Body | Response |
|---|---|---|---|---|
| POST | `/login` | 🌐 | `{email, password}` | `User`; sets cookies. 401 `invalid_credentials` (same message for unknown email and wrong password), 403 `account_inactive`, 429 after 10 failures in 15 min. |
| POST | `/register` | 🌐 | `{legalName, companyType, district, email, password}` | 201 `User` (`role: "company_user"`); creates the company; sets cookies. 409 `email_taken`. Password: 8–128 chars with a letter and a digit. |
| POST | `/refresh` | 🌐 (refresh cookie) | — | `User`; rotates the refresh token (single use). Re-use of an old token revokes the whole session family (401 `refresh_reused`). |
| POST | `/logout` | 🌐 | — | `{detail}`; revokes the refresh token family and clears cookies. |
| GET | `/me` | 👤 | — | `User` |
| POST | `/change-password` | 👤 | `{currentPassword, newPassword}` | `{detail}`; signs out other sessions and issues new cookies. |

`User`: `{id, email, role, companyId, isActive, createdAt}`. Password hashes and tokens are never returned.

`companyType` is one of: Proprietorship, Partnership, Private Limited Company, Public Limited Company, Joint Venture.

## Tenders — `/api/tenders`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `` | 👤 | Paginated list. |
| GET | `/facets` | 👤 | `{procurementMethods[], organizations[], domains[]}` |
| GET | `/{id}` | 👤 | Tender detail with provenance (`sourceRecords`, `titleVariants`). |

Query parameters for the list (all optional; blank values are ignored):

| Param | Meaning |
|---|---|
| `q` | Search in title, organization and e-GP tender ID (case-insensitive, wildcards escaped) |
| `domain` | One of the 10 domains. Uses the **effective** domains: admin label if set, otherwise the collection labels (domain whose keyword search returned the tender; source `portal`). |
| `procurementMethod`, `organization` | Exact match (values from `/facets`) |
| `status` | `open` / `closed` (computed from the closing time) |
| `closingFrom`, `closingTo`, `publishedFrom`, `publishedTo` | `YYYY-MM-DD`, inclusive, Dhaka days |
| `sort` | `closing_asc` (default), `closing_desc`, `published_desc`, `published_asc`, `title_asc` |
| `page`, `pageSize` | Default 1 / 12; `pageSize` ≤ 200 |

Response: `{items: Tender[], total, page, pageSize}`.

`Tender`: `{id, egpTenderId, title, organization, procurementMethod, tenderType, portalCategory, publishedAt, closingAt, status, requirementSetStatus, domains: [{domain, source: "portal"|"model"|"admin", score?}], sourceUrl, titleVariantCount}`.
`score` appears only on `model` suggestions and is a LinearSVC **decision margin**, not a probability.
`requirementSetStatus`: `no_document`, `extracting`, `pending_review`, `complete`.

Note: `sourceUrl` in the supplied dataset is the generic e-GP search page, not a direct link to the tender document.

## Eligibility (preliminary matching)

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/tenders/{id}/eligibility/availability` | 🏢 | `{available, reason?, message?}`. Reasons: `out_of_scope_domain` (only IT Services and Software), `tender_closed`, `requirements_not_reviewed`. |
| POST | `/api/tenders/{id}/eligibility` | 🏢 | Runs the rules and stores a new result (history is kept). 409 with the reason code when not available. |
| GET | `/api/match-results` | 🏢 | Latest result per tender for the signed-in company. `?tenderId=` limits to one tender. |
| GET | `/api/match-results/{tenderId}/history` | 🏢 | All stored results for one tender, newest first. |

`MatchResult`: `{id, tenderId, tender, label, summary, computedAt, checks[], preliminary: true, disclaimer}`.
`label`: `relevant`, `possibly_relevant`, `not_eligible`.
`check`: `{id, requirementId, requirementLabel, mandatory, outcome, evidenceQuality, companyEvidence, evidenceRef, explanation, sourcePage}` with `outcome` ∈ `pass | fail | missing | unverified` and `evidenceQuality` ∈ `none | self_reported | proof_uploaded`.

Rules (see `app/domain/matching.py`): only admin-reviewed requirements are checked; missing company data → `missing`, never `fail`; data that meets the requirement but has no uploaded proof → `unverified`; `pass` requires an uploaded proof document and is labelled "not independently verified"; any mandatory `fail` → `not_eligible`; otherwise any mandatory `missing`/`unverified` → `possibly_relevant`; otherwise `relevant`.

## Tracked tenders — `/api/tracked-tenders` (🏢)

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `` | — | `TrackedTender[]` |
| POST | `` | `{tenderId}` | 201 `TrackedTender` with `status: "saved"`. Saving again returns the existing entry (one entry per company and tender). |
| PATCH | `/{id}` | `{status}` | `saved`, `preparing`, `submitted`, `won`, `lost` |
| DELETE | `/{id}` | — | 204 |

`TrackedTender`: `{id, tenderId, tender, status, updatedAt}`. "Saved" and "applications" are the same records at different statuses.

## Chat assistant (TiQO) — `/api/chat` (👤)

| Method | Path | Body / query | Response |
|---|---|---|---|
| POST | `` | `{message}` (1–500 characters) | `{reply, intent, understood, confidence, tenders: TenderBrief[], suggestions[], link, at}` |
| GET | `/suggestions` | — | `{suggestions[], notice}` — suggested questions for the user's role |
| GET | `/history` | `limit` (1–100, default 30) | The user's own exchanges, oldest first: `{id, message, reply, intent, at}[]` |

`confidence` is the decision margin of the intent model (not a probability); `1.0` when a rule decided the intent.
`understood: false` means the margin was below −0.3: the reply asks to rephrase and `suggestions` lists questions to try.
`TenderBrief`: `{id, egpTenderId, title, organization, closingAt, status, domains}`. `link` is `{label, url}` or `null`.
Company-only questions (eligibility, saved tenders) and admin-only questions (pending reviews, scraper) are answered with
a short explanation for the other role. Every exchange is stored in `chat_messages`.

## Company — 🏢

| Method | Path | Body | Response |
|---|---|---|---|
| GET | `/api/company/profile` | — | `Company` |
| PUT | `/api/company/profile` | `{legalName, companyType, district, yearEstablished, domains[]}` | `Company` |
| POST | `/api/company/projects` | `{title, domainId, contractValueBdt, endDate}` | 201 `Company` |
| DELETE | `/api/company/projects/{id}` | — | `Company` |
| POST | `/api/company/financials` | `{fiscalYear: "2024-25", turnoverBdt, liquidAssetsBdt}` | 201 `Company`; 409 for a duplicate fiscal year |
| DELETE | `/api/company/financials/{id}` | — | `Company` |
| POST | `/api/company/credentials` | `{credentialType, name, issueDate, expiryDate?}` | 201 `Company` |
| DELETE | `/api/company/credentials/{id}` | — | `Company` |
| GET | `/api/company/files` | — | `CompanyFile[]` |
| POST | `/api/company/files` | multipart `file`, `file_purpose` | 201 `CompanyFile` |
| GET | `/api/company/files/{id}/download` | — | The file (`Cache-Control: private, no-store`) |
| DELETE | `/api/company/files/{id}` | — | 204 |
| GET | `/api/dashboard/company` | — | `{relevantOpenTenders, matchedTenders, savedTenders, trackedApplications, matchOverview, recentOpportunities, recentActivities, profileCompletion}` |

`credentialType`: `trade_licence`, `tax_certificate`, `vat_registration`, `certification`.
`file_purpose`: those four plus `financial_statement`, `experience_certificate`, `other`.
Files: PDF, JPG or PNG; content is checked against the extension (magic bytes); 10 MB limit. Files are stored privately; storage paths are never returned.

## Admin — `/api/admin` (🛡)

| Method | Path | Description |
|---|---|---|
| GET | `/dashboard` | Totals, open/closed, company users, pending reviews, tenders per domain, recent admin activity |
| GET | `/statistics` | Per-domain open/closed, requirement-set status counts, procurement methods, closings per week, matching scope |
| GET | `/activities?limit=50` | Admin activity log |
| GET | `/tenders?q=&requirementSetStatus=&page=&pageSize=` | Tender management list |
| PATCH | `/tenders/{id}` | `{domain}` — sets the admin domain label (replaces earlier admin labels; portal/model labels kept for provenance) |
| POST | `/imports/preview` | multipart `file` (.csv) — validation report; writes nothing |
| POST | `/imports?allowReimport=false` | multipart `file` — controlled import → `{batchId, inserted, updated, skipped, invalidRows, titleConflicts, modelLabelsAdded, modelStatus}` |
| GET | `/tenders/{id}/documents` | Uploaded tender PDFs (versions) with extraction status and `jobId` |
| POST | `/tenders/{id}/documents` | multipart `file` (.pdf, 20 MB) — stores privately and queues extraction |
| GET | `/requirement-reviews` | Tenders with extraction running, pending review or complete |
| GET | `/tenders/{id}/requirements` | Requirements with `sourcePage` and `sourceText` evidence |
| POST | `/tenders/{id}/requirements` | `{reqType, label, valueNum?, sourcePage?, sourceText?, mandatory}` — manual requirement |
| PATCH | `/requirements/{id}` | `{reviewStatus: approved|edited|rejected|proposed, label?, valueNum?, mandatory?}`. Approving with changes is stored as `edited`. |
| POST | `/tenders/{id}/requirements/complete` | Marks the set complete. 409 `proposed_remaining`, `nothing_approved` or `extraction_running`. |
| GET | `/users` | Company users `{userId, email, isActive, createdAt, companyId, companyName, profileStatus}` |
| PATCH | `/users/{id}` | `{isActive}` — deactivation also revokes the user's refresh tokens |
| GET | `/jobs?status=` | Extraction jobs |
| POST | `/jobs/{id}/retry` | Re-queue a failed job |

CSV columns required: `tender_id, tender_title, organization, category, procurement_method, publication_date, closing_date` (`serial_no` and `source_url` optional). Rows are grouped by `tender_id`; the first valid row is canonical, every distinct row is kept in `tender_source_records`, existing tenders are never overwritten, and invalid rows are reported with reasons.

## Machine learning — `/api/ml` (🛡)

| Method | Path | Description |
|---|---|---|
| GET | `/status` | `{loaded, sklearnRuntime, sklearnTrained, sha256Verified, labels, error}` |
| POST | `/predict-domain` | `{title, description?}` → `{cleanedText, predictedDomains[], margins[], usedDescription, scoreType: "decision_margin", note}`. 503 `model_unavailable` when the model is not loaded. |

The model predicts tender **domains** from titles. It does not extract requirements or decide eligibility.
