# TenderIQ Bangladesh

**Tender intelligence and preliminary eligibility matching for Bangladesh public procurement (e-GP).**

TenderIQ Bangladesh is a full-stack web platform built as a Software Engineering project (SE-331, Daffodil International
University). It turns public tender notices from the Bangladesh e-GP portal into a searchable dataset, classifies each
tender into procurement domains with a machine-learning model, and — for tenders with administrator-reviewed requirements — gives
companies a transparent, rule-based preliminary check of whether they meet the tender's qualification requirements.

> **Important:** eligibility results are *preliminary*. The platform does not guarantee procurement eligibility or
> tender success, and uploaded company documents are recorded as uploaded, not independently verified.

**Project status:** runs locally on a development machine (API, worker, MySQL and frontend). It is **not deployed**
to any server, and it contains **no LLM or generative-AI features**: domain classification is a classical
scikit-learn model, and requirement extraction and eligibility matching are rule-based. See
[`PROJECT_STATUS.md`](PROJECT_STATUS.md) for what is done, partly done and planned.

---

## Contents

1. [Objectives](#objectives)
2. [Key features](#key-features)
3. [System architecture](#system-architecture)
4. [Technology stack](#technology-stack)
5. [Repository structure](#repository-structure)
6. [Setup](#setup)
7. [Running the application](#running-the-application)
8. [Dataset](#dataset)
9. [Machine-learning model](#machine-learning-model)
10. [Testing](#testing)
11. [Limitations and future work](#limitations-and-future-work)
12. [Documentation index](#documentation-index)

---

## Objectives

* Give companies one place to search, filter and track Bangladesh public tenders.
* Classify tenders into 10 procurement domains so companies see the opportunities relevant to them.
* Turn tender PDFs into structured qualification requirements, with an administrator reviewing every extracted item.
* Explain, requirement by requirement, how a company profile compares with an IT/Software tender — without hiding
  missing or unverified information.

## Key features

**Company users**
* Self-registration (one company per account), login, logout, password change.
* Company profile: details, business domains, past projects, financial years, credentials (trade licence, TIN, VAT, certifications).
* Supporting-document upload, list and delete (PDF/JPG/PNG) with private storage; owner-only download is available through the API.
* Tender search with text search, domain, procurement method, organization, open/closed status, publication and
  closing date filters, sorting, pagination and facets.
* Tender detail page; the API also returns source provenance (each valid CSV row is stored verbatim as a source record).
* Preliminary eligibility check for tenders of every domain (IT Services and Software only until 6 Dec 2026), with per-requirement outcome
  (Pass / Fail / Missing / Unverified), explanation, evidence and tender page reference; result history is kept.
* Saved and tracked tenders through one status field: saved → preparing → submitted → won / lost.
* Company dashboard.
* **TiQO** chat assistant (see below).

**Administrators** (accounts created from the command line only)
* Dashboard, tender statistics and activity log.
* CSV import; existing tenders are never overwritten. The frontend checks the file in the browser (required columns, valid rows, duplicate IDs) before uploading. The server-side preview (`POST /api/admin/imports/preview`: validation, duplicates, title conflicts and already-imported rows) is available through the API only, not in the frontend UI.
* Domain correction for any tender.
* Tender PDF upload; a background worker extracts text (pdfplumber, with Tesseract OCR for scanned pages) and **proposes** requirements.
* Requirement review: edit, approve or reject proposed requirements with page evidence, then mark the set complete (adding a requirement manually is available through the API).
* Tender details page for administrators (all domain labels with their source, import records, PDFs, links to the admin actions).
* Company-user activation/deactivation.
* **TiQO** chat assistant (see below).
* Through the API: extraction job list and retry, model status and title-based domain prediction.

**Daily e-GP collection** (command line + macOS launchd, no UI yet)
* Every day at 02:00 the scraper reads new notices from the public e-GP search (newest first, 3 s between requests) and stores them; existing tenders are never overwritten, only their e-GP status (Live, Re-Tendered, Contract Awarded, …) is updated.
* New tenders get keyword-rule domain labels from the project's 295 search keywords (plus 9 documented additions); titles that match no keyword stay unclassified. Every run is recorded (`python -m app.cli scrape-history`) and saved as a CSV snapshot in private storage. See [`docs/operations/egp_scraper.md`](docs/operations/egp_scraper.md).

**TiQO chat assistant** (company users and administrators)
* Answers questions in Bangla, Banglish and English: open tenders by domain or name, deadlines, details and reviewed requirements by tender ID, tenders closing soon or published today, the user's eligibility result and saved tenders, how to apply, and for administrators pending reviews and the last scraper run.
* No LLM and no external API: an intent classifier (character + word TF-IDF, LinearSVC) trained on 606 example questions, plus rules for tender IDs; every figure comes from the database. Questions below the confidence threshold get suggestions instead of a guess.
* Domain questions list only tenders whose title supports the domain, because the original collection labels also include tenders that the e-GP keyword search matched outside the title.
* Every exchange is stored in `chat_messages`; each page load or sign-in starts a fresh conversation. See [`docs/chatbot/TIQO_CHATBOT.md`](docs/chatbot/TIQO_CHATBOT.md).

**Security**
* Argon2id password hashing; JWT access token in an HttpOnly cookie (15 min); opaque, single-use refresh token (7 days) stored as a SHA-256 hash, with reuse detection.
* Double-submit CSRF protection, role-based access, failed-login throttling, CORS limited to configured origins.
* The ML model file is verified by SHA-256 before it is loaded.

## System architecture

```mermaid
flowchart LR
    U[Browser<br/>React + Vite :5173] -- "HTTP(S) / JSON<br/>HttpOnly cookies + CSRF header" --> API[FastAPI :8000]
    API -- SQLAlchemy --> DB[(MySQL 8<br/>tenderiq_db)]
    API -- "jobs table" --> W[PDF worker<br/>python -m app.cli worker]
    W -- "proposed requirements" --> DB
    W --> FS[(Private storage<br/>backend/storage/private)]
    API --> FS
    API --> ML[Domain classifier<br/>backend/ml_models]
    API --> CB[TiQO intent model<br/>app/chat, trained at start-up]
    S[Daily scraper 02:00<br/>python -m app.cli scrape-egp] -- "public tender search" --> EGP[(e-GP portal)]
    S -- "new tenders, status" --> DB
```

Local development uses plain HTTP on `localhost`; HTTPS is needed only once the platform is deployed.

Backend layers: **routes** (`app/api/routes`) → **services** (`app/services`) → **domain rules** (`app/domain`, plain
Python) with **models** (`app/models`, SQLAlchemy 2), **schemas** (`app/schemas`, Pydantic v2), **ML** (`app/ml`),
**PDF extraction** (`app/pdf`), the **chat assistant** (`app/chat`), the **e-GP scraper** (`app/scraping`) and the **worker / CLI**
(`app/workers`, `app/cli.py`).

The diagram shows what is implemented. The architecture proposals in [`docs/architecture`](docs/architecture) also
describe parts that were **not built**: cloud object storage (Cloudflare R2), hosting, and LLM-assisted requirement
extraction. [`docs/architecture/README.md`](docs/architecture/README.md) lists the differences.

The design diagrams (use case, workflow, architecture, activity, sequence, ER) are draw.io files in
[`visualizations/architecture`](visualizations/architecture) and [`visualizations/workflow`](visualizations/workflow);
open them with [diagrams.net](https://app.diagrams.net) or the draw.io desktop app.

## Technology stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI 0.115, Uvicorn, Pydantic 2.11, SQLAlchemy 2.0, Alembic 1.15, PyMySQL |
| Security | argon2-cffi (Argon2id), PyJWT, cryptography |
| Database | MySQL 8 (utf8mb4); SQLite only for automated tests |
| PDF / OCR | pdfplumber, pypdfium2, pytesseract + Tesseract OCR |
| Machine learning | scikit-learn 1.6.1 (TF-IDF + One-vs-Rest LinearSVC), NumPy, SciPy, joblib |
| Frontend | React 19, TypeScript 5.8, Vite 7, Tailwind CSS 4, React Router 7, Axios |
| Research | Jupyter / Google Colab notebooks, pandas, matplotlib, scikit-learn |

Exact versions: [`backend/requirements.txt`](backend/requirements.txt) and [`frontend/package.json`](frontend/package.json).

## Repository structure

A folder-by-folder guide with a "where to find …" table is in [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md).

```text
TenderIQ_Bangladesh/
├── backend/                 FastAPI application
│   ├── app/                 api, chat, core, domain, ml, models, pdf, schemas, scraping, services, workers, cli.py
│   ├── migrations/          Alembic migrations: 0001 initial schema (21 tables), 0002 e-GP scraper, 0003 chatbot, 0004 contract awards
│   ├── tests/               unit/ (pure logic) and api/ (HTTP + database) tests
│   ├── ml_models/           released domain classifier (.pkl) and label order
│   ├── data/                tender_list_bangladesh.csv — canonical dataset (11,117 rows); awards/ — e-GP contract awards
│   ├── scripts/             guarded_import.py — one-time verified dataset import
│   ├── deploy/macos/        launchd schedule for the daily scraper
│   └── storage/             private uploads, scraper snapshots and logs (only .gitkeep is in Git)
├── frontend/                React + Vite + TypeScript client (src/, configuration)
├── research/                main processing notebook (+ organized copy), award notebook, stage and scraping
│                            notebooks, datasets, model evaluation, reports, experiments (see research/README.md)
├── visualizations/          draw.io diagrams, EDA charts, model result charts
├── docs/                    proposal, architecture, API, database, user guide, operations, reports, Colab workflow
├── data/raw/                local archive of the original files (not in Git; see data/README.md)
├── PROJECT_STRUCTURE.md     folder guide
├── PROJECT_STATUS.md        what is done, partly done and planned
└── INVENTORY.md             every committed file, plus the files kept only locally
```

Not in Git (kept locally only): `.env` files, `backend/.venv`, `frontend/node_modules`, `frontend/dist`,
uploaded files in `backend/storage/private`, the original research archive `data/raw/`, the master notebooks with
outputs, sample tender PDFs and backup CSVs. [`INVENTORY.md`](INVENTORY.md) lists them.

## Setup

### Prerequisites

* macOS or Linux, **Python 3.12**, **Node.js 20.19+ or 22.12+** with npm, **MySQL 8**
* Optional, for scanned PDFs: Tesseract (`brew install tesseract`)

### 1. Database

```sql
CREATE DATABASE IF NOT EXISTS tenderiq_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'tenderiq_user'@'localhost' IDENTIFIED BY 'choose-a-password';
GRANT ALL PRIVILEGES ON tenderiq_db.* TO 'tenderiq_user'@'localhost';
```

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env        # then set MYSQL_PASSWORD and a new JWT_SECRET_KEY:
python -c "import secrets; print(secrets.token_urlsafe(48))"

python -m app.cli check-db  # read-only connection check
alembic upgrade head        # create the tables
python -m app.cli create-admin --email admin@example.com   # password is prompted
```

### 3. Dataset import (once)

```bash
python -m app.cli import-tenders data/tender_list_bangladesh.csv --dry-run   # preview, writes nothing
python -m app.cli import-tenders data/tender_list_bangladesh.csv             # import
```

`scripts/guarded_import.py` is an alternative that imports only if the model is verified and the dry-run matches the
expected figures. Importing never overwrites existing tenders.

### 4. Frontend

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_BASE_URL=http://localhost:8000, VITE_USE_MOCK_API=false
```

## Running the application

Three terminals:

```bash
# 1. API (http://localhost:8000, interactive docs at /docs)
cd backend && source .venv/bin/activate && uvicorn app.asgi:app --reload --port 8000

# 2. PDF extraction worker
cd backend && source .venv/bin/activate && python -m app.cli worker

# 3. Frontend (http://localhost:5173)
cd frontend && npm run dev
```

Open **http://localhost:5173** (use `localhost`, not `127.0.0.1`, so the session cookies are sent). Company users
register in the app; the administrator signs in at `/admin/login`.

Daily e-GP collection: after `alembic upgrade head`, run `python -m app.cli scrape-egp` by hand or install the 02:00 schedule
described in [`docs/operations/egp_scraper.md`](docs/operations/egp_scraper.md).

Full backend configuration, environment variables and troubleshooting: [`backend/README.md`](backend/README.md).
Frontend details: [`frontend/README.md`](frontend/README.md).

## Dataset

| Item | Value |
|---|---|
| File | `backend/data/tender_list_bangladesh.csv` |
| Rows | 11,117 (11,116 valid; 1 row rejected because its title is empty) |
| Unique tenders | 10,582 — 501 tender IDs were returned by the keyword searches of more than one domain; each valid row is stored as a separate source record |
| Columns | serial_no, tender_id, tender_title, organization, category, procurement_method, publication_date, closing_date, source_url |
| Domains | 10 project-defined domains (not e-GP categories): Construction & Civil Works, Electrical & Power Equipment, Hardware, IT Services, Industrial Machinery, Medical Equipment, Office Equipment & Furniture, Pharmaceuticals & Medical Supplies, Software, Vehicles & Transportation |
| Source | Tender notices from the public search pages of the Bangladesh e-GP portal (<https://www.eprocure.gov.bd>), collected with project-defined keyword searches per domain (see `research/notebooks`). The `category` column is `<domain> - <procurement nature>`: the domain comes from the keyword search, the nature (Goods, Works, Services, Physical Services) from the portal |

Provenance: on import, every valid row is stored verbatim (all columns, as JSON) in `tender_source_records`, linked to its
tender and import batch. Rows that fail validation are rejected and not stored, and a row identical to one already
stored for the same tender (same SHA-256 of the raw row, for example on re-import) is not stored twice.

Limitations: the dataset is a keyword-search sample, not complete national coverage; `source_url` is the generic e-GP
search page; 23 tender IDs have two title versions (22 are truncations); domain labels are
*collection labels* — the domain whose keyword search returned the tender — and were not checked against tender documents. Collection, cleaning and EDA are documented in
[`research/README.md`](research/README.md) and the notebooks.

Data rights: the notices remain the publications of the respective government procuring entities and the e-GP portal.
This repository does not grant any additional rights to the data; check the portal's terms before reusing it.

## Machine-learning model

| Item | Value |
|---|---|
| Task | Multi-label classification: tender title → one or more of the 10 domains |
| Pipeline | TF-IDF (1–2 grams, ≤ 15,000 features) → One-vs-Rest LinearSVC (balanced class weights) |
| Data split | 8,466 training / 2,116 test tenders (80/20, random_state 42) |
| Test results | micro F1 0.935 · macro F1 0.941 · weighted F1 0.935 · Hamming loss 0.014 |
| 5-fold CV | micro F1 0.927 ± 0.004 · macro F1 0.930 ± 0.008 |
| Overfitting check | train 0.992 vs test 0.935; no harmful overfitting (more regularisation lowers validation). Test micro F1 on titles not seen in training: **0.927** ([report](research/reports/MODEL_OVERFITTING_CHECK.md)) |
| Weakest domains | Hardware (F1 0.886), Software (0.895), IT Services (0.915) |
| File | `backend/ml_models/tenderiq_domain_classification_pipeline.pkl` (1.8 MB, scikit-learn 1.6.1) |
| SHA-256 | `88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69` |

How it is used: the backend checks the SHA-256 and scikit-learn version before loading the model, and stores its
suggestions with a LinearSVC decision margin (not a probability). Filtering uses the collection labels unless an
administrator sets a domain. **The model only suggests domains — it is not an eligibility model.** Eligibility
matching is entirely rule-based.

The metrics measure agreement with the keyword-search collection labels on held-out data. Titles often contain the
search keyword, so the model partly re-learns those keyword rules; the metrics are not independently validated
real-world accuracy. Charts: [`visualizations/model_results`](visualizations/model_results); evaluation files:
[`research/model_evaluation`](research/model_evaluation).

## Testing

```bash
cd backend && source .venv/bin/activate
pytest                                   # all backend tests
pytest tests/unit                        # pure business logic, no database
pytest tests/api                         # API + database on a temporary SQLite file (never touches tenderiq_db)
TENDERIQ_DATASET_CSV=data/tender_list_bangladesh.csv pytest tests/unit/test_csv_import.py   # include full-dataset test

cd frontend
npm run typecheck                        # TypeScript check
npm run build                            # production build
```

The backend suite (154 tests: 152 passed and 2 skipped on the development Mac, 23 Nov) covers authentication and sessions,
authorization, CSRF, tender filters, CSV import, the ML loader, PDF extraction (including OCR when Tesseract is installed),
requirement review, eligibility rules, tracking, the e-GP scraper, the chat assistant and the migrations. The frontend has no automated test suite yet; it is checked by type-checking and building.

## Limitations and future work

Current limitations
* Requirement extraction is rule-based (regular expressions on English text); unusual wording, tables and Bangla text may be missed — that is why every requirement is reviewed by an administrator.
* Eligibility rules cover eight requirement types (experience, similar contracts, turnover, liquid assets, trade licence, TIN, VAT, certifications); conditions such as joint ventures, key personnel or bid security are not checked.
* Company documents are not verified by anyone; Pass only means a document of the right type was uploaded.
* The daily scraper collects new tenders only from 22 Nov 2026 onwards (no backfill), runs only while the Mac is on, and labels them with
  local keyword rules. These rule labels agree exactly with the original collection labels for 75.6% of the original tenders; most new
  tenders (food, agriculture, forestry, …) fall outside the 10 domains and stay unclassified. The status of older tenders is not re-checked.
* Files are stored on the local disk; no general rate limiting, email verification or password reset.
* Not deployed and not production-hardened: HTTPS, hosting, process management, backups and monitoring are still required.
* No LLM or generative-AI components; the architecture proposal's LLM-assisted extraction was not built.
* TiQO understands 16 kinds of question and no follow-up questions; its example set is small (606 questions written by the project team), so real questions outside that wording may not be understood. The Tender Discovery domain filter still uses the stored collection labels.
* Retraining gives an equivalent but not identical model: terms tied at the 15,000-feature limit are chosen differently in different environments. The released model's evaluation was reproduced exactly ([dataset lineage and reproducibility report](research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md)).

Planned improvements
* Frontend automated tests and end-to-end tests.
* Administrator verification of uploaded company documents.
* Password reset, email verification and general rate limiting.
* Better extraction (tables, Bangla OCR) and more requirement types.
* S3-compatible storage (for example Cloudflare R2, as in the proposal) and a deployment configuration.
* Optional LLM-assisted requirement extraction, still with administrator review (proposed, not started).
* Monthly proposal of new domains from unclassified tenders and a monthly candidate model, both activated only after review (planned).

## Documentation index

| Topic | Location |
|---|---|
| Project status | [`PROJECT_STATUS.md`](PROJECT_STATUS.md) |
| Backend setup and configuration | [`backend/README.md`](backend/README.md) |
| API reference | [`docs/api/API.md`](docs/api/API.md) (interactive: `http://localhost:8000/docs`) |
| Database | [`docs/database/README.md`](docs/database/README.md) |
| User guide | [`docs/user_guide/README.md`](docs/user_guide/README.md) |
| Proposal and architecture | [`docs/project_overview`](docs/project_overview), [`docs/architecture`](docs/architecture) |
| Research and ML | [`research/README.md`](research/README.md) |
| Editing notebooks in Google Colab | [`docs/colab_github_workflow.md`](docs/colab_github_workflow.md) |
| File inventory | [`INVENTORY.md`](INVENTORY.md) |
| TiQO chat assistant (design, intents, evaluation, limitations) | [`docs/chatbot/TIQO_CHATBOT.md`](docs/chatbot/TIQO_CHATBOT.md) |
| Daily e-GP scraper (operation, schedule, troubleshooting) | [`docs/operations/egp_scraper.md`](docs/operations/egp_scraper.md) |
| Dataset lineage and ML reproducibility | [`research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md`](research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md) |
| Backend implementation report | [`docs/reports/BACKEND_IMPLEMENTATION_SUMMARY.md`](docs/reports/BACKEND_IMPLEMENTATION_SUMMARY.md) |

---

No open-source licence has been selected.
