# Implementation summary — TenderIQ Bangladesh backend

> **Status note:** this is the backend build report of 15 Nov 2026, kept as written. The items marked "Not run" were
> later run on the development Mac (backend test suite, ML tests with scikit-learn 1.6.1); see
> [`PROJECT_STATUS.md`](../../PROJECT_STATUS.md) for the current status.

Date: 15 November 2026 · Target runtime: Python 3.12, MySQL 8, macOS

## 1. Inputs inspected

| Input | What was used |
|---|---|
| `tenderiq-backend-clean.zip` (starter) | Folder structure, `alembic.ini`, migration template, MySQL settings. The original ZIP is unchanged; work was done on a copy. The old `.vscode/` folder was left out. |
| `TenderIQ_Bangladesh_Data_Processing_3.ipynb` | Title cleaning rule (`clean_title`), model pipeline definition, label order, metrics and their label source (e-GP categories, no independent validation). |
| `TenderIQ-BD-…zip` (release) | `tender_list_bangladesh.csv` (11,117 rows, 10,583 unique IDs, 501 IDs in several categories, 23 with conflicting titles), the model file (SHA-256 `88b8e60f…3b69`, scikit-learn 1.6.1) and `domain_labels.json`. Files were read only; nothing was modified. |
| `tenderiq-frontend` (delivered earlier) | Every endpoint path, request body, multipart field and response field in `src/services/api/index.ts` and `src/types/*`. |

## 2. What was built

* **Architecture**: routes → services → domain rules, with SQLAlchemy 2 models, Pydantic v2 schemas, central settings,
  JSON logging with request IDs, and one error format `{"detail", "code"}`. Business rules (`app/domain`) are plain
  Python with no framework imports, so they are unit-tested directly.
* **Database**: 21 tables with foreign keys, unique constraints, CHECK constraints for status values, indexes for
  every filter and join, and timestamps. One hand-written Alembic revision (`0001_initial`) with explicit constraint names.
* **Authentication and security**: registration (company user + company), login, logout, `me`, password change,
  Argon2id hashing with re-hash on login, 15-minute JWT access cookie, 7-day opaque refresh cookie limited to
  `/api/auth`, single-use refresh rotation with SHA-256 storage and family revocation on reuse, double-submit CSRF
  middleware, role guards, account deactivation (revokes sessions), failed-login throttling, CLI-only admin creation,
  security headers, no secrets or storage paths in responses.
* **Tenders**: list with search, domain, method, organization, status, publication and closing date filters (Dhaka
  days), five sort orders, pagination and facets; detail with every source row; admin domain correction.
* **CSV import**: server-side preview (counts, invalid rows with reasons, duplicates, title conflicts, rows already in
  the database, repeated file), controlled import that never overwrites existing tenders, keeps every distinct source
  row and portal category, refuses a byte-identical re-import unless forced, and adds model suggestions for new tenders.
* **ML**: `DomainClassifier` verifies the SHA-256 before unpickling, checks the scikit-learn version, the label file
  and the pipeline structure, applies the notebook's cleaning rule, and returns decision margins (not probabilities).
  Endpoints: model status and admin title prediction. The model is not retrained or changed.
* **PDF processing**: private upload with extension, header and size checks; versioned documents; a database job queue
  (`SELECT … FOR UPDATE SKIP LOCKED` on MySQL) with retries, back-off and stale-job recovery; a worker that extracts text
  with pdfplumber, falls back to Tesseract for image-only pages, stores page text and proposes requirements with page
  number and source sentence. Nothing is approved automatically.
* **Requirement review**: review queue, edit/approve/reject, manual requirements, "complete" only when nothing is left
  proposed, at least one is approved and no extraction is running. Any later change re-opens the set.
* **Eligibility matching**: rule-based, IT Services and Software only, only on completed admin-reviewed sets.
  Pass / Fail / Missing / Unverified per requirement with evidence quality (none, self-reported, proof uploaded), a link to
  the company record or document used, an explanation and the tender page. Missing data is never Fail; Pass needs an
  uploaded proof and is labelled "not independently verified". Results are stored with history and carry a disclaimer.
* **Company features**: profile, domains, projects, financials, credentials, documents (upload / list / download /
  delete, owner-only), company dashboard, saved and tracked tenders through one status field.
* **Admin features**: dashboard, statistics, activity log, tender management list, imports, PDFs, review, company users
  with activation, job list and retry.
* **CLI**: `create-admin`, `import-tenders` (with `--dry-run`), `classify-tenders`, `worker [--once]`, `check-db`.
* **Frontend integration**: `frontend-integration/http.ts` (+ patch) adds the CSRF header and automatic refresh. No
  endpoint or field used by the frontend was renamed.

## 3. Verification performed

The build environment had Python 3.13 and no network access for `pip`, so FastAPI, SQLAlchemy, Alembic, PyMySQL,
argon2-cffi, email-validator, pydantic-settings and httpx **could not be installed**, and no MySQL server was available.
Everything that could run did run; everything else is reported as not run.

| Check | Status | Detail |
|---|---|---|
| Unit tests (`tests/unit`, 42 tests) | **Passed (42/42)** | Ran with the real released model and the real dataset CSV. Covers CSV parsing (incl. full dataset counts), dates, amounts, matching rules, requirement extraction, JWT/refresh/CSRF tokens, model loading and prediction, PDF text extraction, **OCR fallback (Tesseract 5.3.4)**, schema serialisation and validation, private storage and the CSRF middleware. |
| ML prediction tests | **Passed, with a caveat** | Run with scikit-learn 1.9.1 using the explicit version-mismatch override, because 1.6.1 could not be installed here. The default configuration refuses this combination; re-run on your Mac with the pinned 1.6.1. |
| Lint (`ruff check`, `ruff format --check`) | **Passed** | Whole project. |
| Python import / compile check | **Passed** for all files (`py_compile`); **Not run** as full imports for modules that need FastAPI/SQLAlchemy |
| Static type check (pyright) | **Passed with limits** | No errors apart from unresolved third-party imports; one real bug it found (wrong field name on `Message`) was fixed. Types from FastAPI/SQLAlchemy could not be checked. |
| Migration vs. models | **Partly checked** | Table and column names cross-checked by script (21 tables, all match). `tests/api/test_migrations.py` (upgrade → compare with models → downgrade) **Not run** — needs Alembic/SQLAlchemy. |
| API tests (`tests/api`, ~62 cases) | **Not run — blocked by missing packages** | Health, DB config, CORS, auth (cookies, throttling, CSRF, refresh rotation and reuse, logout, password change, no admin registration), authorization for every role, tender filters/sort/facets/detail, domain correction, CSV preview/import/re-import/no-overwrite, PDF upload → worker → review → complete, matching rules end to end, company profile and files (incl. cross-company isolation), tracking lifecycle, admin dashboard. |
| API startup check (`uvicorn app.asgi:app`) | **Not run — blocked** | FastAPI not installable here. |
| MySQL integration | **Not run — blocked** | No MySQL server in the build environment. The API tests can target a MySQL `*_test` database via `TENDERIQ_TEST_DATABASE_URL`. |

**First thing to do on your Mac**: create the virtual environment, `pip install -r requirements-dev.txt`, then run
`pytest`. Any failure there is a real defect to fix before the demo.

## 4. Known limitations

1. **API, database and migration tests have not been executed** (section 3). The code was reviewed and statically
   checked, but runtime errors in those layers are possible until `pytest tests/api` passes.
2. **Requirement extraction is rule-based** (regular expressions over English text). It finds common qualification
   phrases only; unusual wording, tables, Bangla text and multi-line clauses may be missed or mis-read. The admin review
   step exists for this reason.
3. **OCR quality** depends on the scan; Bangla OCR needs the extra Tesseract language pack.
4. **Matching covers eight requirement types** (years in business, similar contract, turnover, liquid assets, trade
   licence, TIN, VAT, certifications). Other conditions (JV rules, key personnel, equipment, bid security) are not checked.
5. **Uploaded documents are not verified** by anyone; the platform only records that a document of the right type was
   uploaded. There is no admin verification workflow yet.
6. **Dataset limits**: the CSV is a partial, category-driven e-GP sample; `source_url` is the generic search page; tender
   PDFs must be uploaded by an administrator. There is no e-GP scraping (out of scope for the MVP).
7. **Model**: suggestions are based on titles only and evaluated against portal labels. They are shown but do not change
   filtering unless an administrator applies a domain.
8. **Rate limiting** covers failed logins only. There is no general request rate limit, email verification or password reset.
9. **Single-node storage**: files are on the local disk. The `Storage` protocol is ready for an S3-compatible backend,
   but none is implemented.
10. **Not production-ready without further work**: HTTPS, `COOKIE_SECURE=true`, a process manager for the API and the
    worker, backups, monitoring and a security review are still needed.

## 5. Pending tasks (suggested order)

1. Install on the Mac, run `pytest`, fix anything that fails.
2. `python -m app.cli check-db`, `alembic upgrade head`, `create-admin`, import the dataset, start API + worker.
3. Apply the frontend `http.ts` change, set `VITE_USE_MOCK_API=false`, and walk through the main flows in the browser.
4. Upload two or three real IT/Software tender PDFs and tune the extraction patterns against them.
5. Optional: admin verification of company documents; password reset; general rate limiting; S3 storage.
