# TenderIQ Bangladesh — Backend

FastAPI backend for **TenderIQ Bangladesh**, a B2B tender intelligence platform for Bangladesh e-GP
tenders (SE-331 project). It serves the React frontend in `tenderiq-frontend`.

What it does:

* **Tender search** over the imported e-GP dataset: text search, domain / procurement-method /
  organization / status filters, publication and closing-date ranges, sorting, pagination and facets.
* **Domain classification** with the released scikit-learn model (TF-IDF + One-vs-Rest LinearSVC). The model
  suggests domains from tender titles; administrators can correct them.
* **Controlled CSV import** with preview, validation, duplicate detection and full row provenance.
* **Tender PDF processing**: private upload, background text extraction (pdfplumber, Tesseract OCR fallback
  for scanned pages) and rule-based *proposals* of qualification requirements.
* **Administrator review** of every proposed requirement (edit / approve / reject, with page evidence).
* **Preliminary eligibility matching** for IT Services and Software tenders: transparent rules compare the
  company profile with administrator-reviewed requirements and explain every outcome.
* **Company workspace**: profile, projects, financials, credentials, supporting documents, saved and tracked tenders.
* **Security**: Argon2id passwords, JWT in HttpOnly cookies, rotating hashed refresh tokens, CSRF protection,
  role-based access, login throttling, CLI-only admin creation.

> Matching results are preliminary. TenderIQ does not guarantee procurement eligibility or tender success,
> and uploaded documents are recorded as uploaded, not independently verified.

---

## Architecture overview

```
React (Vite, :5173) ──HTTP + cookies──▶ FastAPI (:8000) ──SQLAlchemy──▶ MySQL 8 (tenderiq_db)
                                            │   ▲
                                 jobs table │   │ proposed requirements
                                            ▼   │
                                   PDF worker (python -m app.cli worker)
                                            │
                          private storage (storage/private) · domain model (ml_models/)
```

| Layer | Folder | Responsibility |
|---|---|---|
| Routes | `app/api/routes/` | HTTP only: parse input, call a service, return a schema |
| Dependencies / security | `app/api/deps.py`, `cookies.py`, `csrf.py` | Current user, role guards, cookies, CSRF |
| Services | `app/services/` | Business workflows and database access |
| Domain rules | `app/domain/` | Pure Python, framework-free: CSV parsing, dates, amounts, requirement extraction, matching rules |
| ML | `app/ml/predictor.py` | Safe model loading (SHA-256 check before unpickling) and prediction |
| PDF | `app/pdf/extractor.py` | Text extraction with OCR fallback |
| Models / migrations | `app/models/`, `migrations/` | SQLAlchemy 2 models, Alembic migration |
| Schemas | `app/schemas/` | Pydantic v2 request/response models (camelCase JSON) |
| Worker / CLI | `app/workers/`, `app/cli.py` | Background extraction; admin and data commands |
| Core | `app/core/` | Settings, database, logging, errors, passwords, tokens |

Main tables: `users`, `refresh_tokens`, `login_attempts`, `companies`, `company_domains`, `company_projects`,
`company_financials`, `company_credentials`, `company_documents`, `import_batches`, `tenders`,
`tender_source_records`, `tender_domains`, `tender_documents`, `tender_document_pages`,
`tender_requirements`, `tender_matches`, `tender_match_checks`, `tracked_tenders`, `jobs`, `activities`.

Design decisions worth knowing:

* **One company per user** (`users.company_id` is unique). No team accounts.
* **Effective domains** = admin label if one exists, otherwise the collection labels (the domain whose keyword search returned
  the tender; stored with source `portal`). Model labels are stored as
  suggestions with their decision margin and shown, but do not drive filtering.
* **Provenance**: the dataset has repeated tender IDs and some conflicting titles. Rows are grouped by tender ID;
  the first valid row becomes the canonical record and *every* distinct source row is kept in `tender_source_records`.
  Re-imports never overwrite existing values.
* **Saved tenders and applications are one feature**: a `tracked_tenders` row moves through
  `saved → preparing → submitted → won/lost`.
* **Matching history** is kept (`tender_matches`); the API returns the latest result per tender.

---

## Requirements

* macOS (Apple Silicon or Intel) or Linux
* **Python 3.12** (`python3.12 --version`)
* **MySQL 8.0.16+** with the existing database `tenderiq_db` and user `tenderiq_user`
* **Tesseract OCR** for scanned PDFs (optional but recommended): `brew install tesseract`
* The released model files (see [ML model](#ml-model-installation-and-configuration))

## Environment setup

```bash
cd tenderiq-backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

## Installation

```bash
pip install -r requirements.txt          # runtime
pip install -r requirements-dev.txt      # + pytest, httpx, ruff for tests
```

## MySQL database setup

The backend uses your **existing** database. If the user does not exist yet, create it as the MySQL root user
(choose your own password):

```sql
CREATE DATABASE IF NOT EXISTS tenderiq_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'tenderiq_user'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON tenderiq_db.* TO 'tenderiq_user'@'localhost';
FLUSH PRIVILEGES;
```

Then copy the environment template and fill in the password:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste as JWT_SECRET_KEY
```

Check the connection (read-only; also lists existing tables):

```bash
python -m app.cli check-db
```

If it reports tables but no Alembic revision, stop and check those tables first: the migration only creates
tables and will fail rather than overwrite anything that already exists.

## Environment variables

All configuration comes from environment variables (or `.env`). Nothing secret is in the source code.

| Variable | Default | Description |
|---|---|---|
| `ENVIRONMENT` | `development` | `development`, `test` or `production` (production requires `COOKIE_SECURE=true` and hides `/docs`) |
| `LOG_LEVEL`, `LOG_JSON` | `INFO`, `true` | Structured JSON logs with request IDs |
| `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_DATABASE` | `tenderiq_user`, –, `localhost`, `3306`, `tenderiq_db` | MySQL connection (PyMySQL, utf8mb4) |
| `DATABASE_URL` | – | Optional full SQLAlchemy URL that overrides the `MYSQL_*` values |
| `JWT_SECRET_KEY` | – | **Required**, at least 32 random characters. The API refuses to start without it. |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | `15`, `7` | Token lifetimes |
| `COOKIE_SECURE`, `COOKIE_SAMESITE`, `COOKIE_DOMAIN` | `false`, `lax`, – | Cookie flags (`COOKIE_SECURE=true` behind HTTPS) |
| `LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_MINUTES` | `10`, `15` | Failed-login throttling per email |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated frontend origins (credentials allowed) |
| `STORAGE_DIR` | `storage/private` | Private file storage root |
| `MAX_TENDER_PDF_MB`, `MAX_COMPANY_DOCUMENT_MB`, `MAX_IMPORT_CSV_MB` | `20`, `10`, `50` | Upload limits |
| `ML_MODEL_PATH`, `ML_LABELS_PATH` | `ml_models/...` | Model and label files |
| `ML_MODEL_SHA256` | – | Expected SHA-256 of the model file; the model is refused if missing or different |
| `ML_ALLOW_SKLEARN_VERSION_MISMATCH` | `false` | Keep `false`; the model needs scikit-learn 1.6.1 |
| `OCR_ENABLED`, `OCR_LANGUAGE`, `TESSERACT_CMD` | `true`, `eng`, – | OCR fallback settings |
| `PDF_MAX_PAGES` | `300` | Maximum pages per PDF (longer files are rejected with a clear error) |
| `WORKER_POLL_SECONDS`, `JOB_MAX_ATTEMPTS` | `3`, `3` | Worker polling and retries |

## Alembic migrations

```bash
alembic upgrade head        # create the schema in tenderiq_db
alembic current             # show the applied revision
alembic history             # list revisions
alembic upgrade head --sql  # print the SQL without running it (review first if you prefer)
```

`alembic downgrade base` **drops every TenderIQ table and its data**. Do not run it on a database you want to keep.

When you change models: `alembic revision --autogenerate -m "describe change"`, review the generated file, then
`alembic upgrade head`.

## Creating an administrator

Administrators can only be created from the command line. There is no HTTP endpoint for it.

```bash
python -m app.cli create-admin --email admin@example.com
# Password is prompted twice and never echoed.
```

For scripted setups: `TENDERIQ_ADMIN_PASSWORD='...' python -m app.cli create-admin --email ... --password-from-env`.

## Loading the tender dataset

Either upload the CSV in the admin UI (**Import dataset**) or use the CLI:

```bash
python -m app.cli import-tenders /path/to/tender_list_bangladesh.csv --dry-run   # preview only
python -m app.cli import-tenders /path/to/tender_list_bangladesh.csv             # import
python -m app.cli classify-tenders   # add model domain suggestions to tenders that have none
```

For the supplied dataset the preview reports 11,117 rows and 10,583 unique tender IDs. The dataset is a
category-driven e-GP sample, not complete national coverage, and its `source_url` values are the generic e-GP
search page.

## Starting the backend

```bash
uvicorn app.asgi:app --reload --port 8000          # API
python -m app.cli worker                            # PDF extraction worker (second terminal)
```

`python -m app.cli worker --once` processes the queued jobs and exits. Stop the worker with Ctrl+C; it finishes the
current job first. Jobs left running by a crashed worker are re-queued after 30 minutes.

## API documentation

* Swagger UI: <http://localhost:8000/docs>
* ReDoc: <http://localhost:8000/redoc>
* Written reference: [`docs/api/API.md`](../docs/api/API.md)

## ML model installation and configuration

1. The released `tenderiq_domain_classification_pipeline.pkl` and `domain_labels.json` are already in `ml_models/`
   (details in [`ml_models/README.md`](ml_models/README.md)).
2. Keep `ML_MODEL_SHA256=88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69` in `.env`.
3. Restart the API and check `GET /api/ml/status` (admin) or `GET /health/ready`.

The hash is checked **before** the file is unpickled. The model is used exactly as released (no retraining). It
classifies tender domains from titles; its reported metrics (micro F1 0.935, macro F1 0.941) measure agreement with
the keyword-search collection labels, not independently verified accuracy, and it plays no part in eligibility decisions.
Scores are LinearSVC decision margins, not probabilities.

## PDF and OCR dependencies

* Text PDFs are read with **pdfplumber**; pages with almost no text are rendered with **pypdfium2** and read with
  **Tesseract** (`brew install tesseract`; for Bangla add `brew install tesseract-lang` and set `OCR_LANGUAGE=eng+ben`).
* If Tesseract is missing, extraction still works for text PDFs and records a warning for image-only pages.
* Uploaded files are only parsed as PDFs. They are never executed, and their extension and `%PDF` header are checked.
* Requirement extraction is rule-based (years of experience, turnover, liquid assets, similar contracts, trade
  licence, TIN, VAT/BIN, ISO). It only **proposes** requirements; an administrator must review each one, and only a
  set marked complete is used for matching.

## Tests

```bash
pip install -r requirements-dev.txt
pytest                                   # everything
pytest tests/unit                        # pure business logic (no database needed)
pytest tests/api                         # API + database tests on a throw-away SQLite file
```

Optional inputs for the unit tests:

```bash
ML_MODEL_PATH=ml_models/tenderiq_domain_classification_pipeline.pkl pytest tests/unit/test_ml_predictor.py
TENDERIQ_DATASET_CSV=/path/to/tender_list_bangladesh.csv pytest tests/unit/test_csv_import.py
```

Test safety: `tests/api/conftest.py` forces `DATABASE_URL` to a temporary SQLite file before the app is imported,
so the tests never touch `tenderiq_db`. To run them against MySQL, create a separate database whose name contains
`test` (e.g. `tenderiq_test`) and set `TENDERIQ_TEST_DATABASE_URL=mysql+pymysql://user:pass@localhost/tenderiq_test`;
any other database name is refused. The tests drop and recreate all tables in that database.

Lint: `ruff check . && ruff format --check .`

## Frontend integration

The frontend in [`../frontend`](../frontend) already uses the real API: `frontend/src/services/http.ts` sends the
`X-CSRF-Token` header and refreshes expired sessions automatically.

1. In `frontend/.env` (copy of `frontend/.env.example`): `VITE_API_BASE_URL=http://localhost:8000` and `VITE_USE_MOCK_API=false`.
2. Start the API, then `npm run dev` in `frontend/`, and open <http://localhost:5173>.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `JWT_SECRET_KEY must be set to at least 32 random characters` | Generate one (see MySQL setup) and put it in `.env` |
| `check-db` fails with `Access denied` | Check `MYSQL_USER` / `MYSQL_PASSWORD`; confirm the grant with `SHOW GRANTS FOR 'tenderiq_user'@'localhost';` |
| `Can't connect to MySQL server on 'localhost'` | Start MySQL: `brew services start mysql` (or MySQL.app) |
| `alembic upgrade head` says a table already exists | The database already has tables with these names. Back up and inspect them; nothing is overwritten automatically |
| Every POST returns 403 `csrf_failed` | The frontend is not sending `X-CSRF-Token`; check that `frontend/src/services/http.ts` sets `withXSRFToken`, `xsrfCookieName` and `xsrfHeaderName` |
| Signed in, but requests return 401 | Open the frontend at `localhost:5173` when the API is `localhost:8000` (not a mix of `localhost` and `127.0.0.1`); check `CORS_ORIGINS` |
| `GET /api/ml/status` shows `sha256 mismatch` | Wrong or modified model file; copy the release file again |
| Model refused because of scikit-learn version | Install the pinned version: `pip install scikit-learn==1.6.1` |
| Scanned PDF gives no requirements | Install Tesseract, restart the worker, and use **Retry** on the job (`POST /api/admin/jobs/{id}/retry`) |
| Uploaded PDF stays `uploaded` | The worker is not running: `python -m app.cli worker` |
| Matching says "requirements not reviewed" | An admin must review every proposed requirement and click **Mark set complete** |
| `ModuleNotFoundError` | Activate the virtual environment: `source .venv/bin/activate` |

## Further documentation

* [`docs/api/API.md`](../docs/api/API.md) — endpoint reference
* [`docs/reports/BACKEND_IMPLEMENTATION_SUMMARY.md`](../docs/reports/BACKEND_IMPLEMENTATION_SUMMARY.md) — what was built, test status, known limitations and pending tasks
