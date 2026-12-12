# Project structure — TenderIQ Bangladesh

A guide to the folders of this repository: what each one holds, how the parts connect, and where to find
things. For setup and commands see [`README.md`](README.md); for what is finished see
[`PROJECT_STATUS.md`](PROJECT_STATUS.md); for every single file see [`INVENTORY.md`](INVENTORY.md).

## 1. The project in one picture

```text
 e-GP portal (public tender search + eContracts award list)
        │  scraping (Colab notebooks, later the daily scraper)
        ▼
 research/     ── data collection, cleaning, EDA, feature engineering, domain model, award analysis
        │  released model (.pkl) + canonical dataset + award CSV
        ▼
 backend/      ── FastAPI + MySQL: tenders, companies, PDF requirements, eligibility matching,
        │         ML domain suggestions, contract-award insights, TiQO chatbot, daily e-GP scraper
        │  REST API (JSON)
        ▼
 frontend/     ── React web app: Company Dashboard and Admin Dashboard

 docs/            proposal, architecture, API, database, chatbot, operations, user guide
 visualizations/  diagrams (use case, architecture, ER, workflow), EDA charts, model result charts
```

## 2. Top-level folders

| Folder | What it is | Main contents |
|---|---|---|
| [`research/`](research/README.md) | The **data-science** part: how the data was collected and how the model was built | `notebooks/` (main notebook, organized copy, award notebook, 9 stage notebooks, scraping notebooks), `datasets/`, `model_evaluation/`, `reports/`, `experiments/` |
| [`backend/`](backend/README.md) | The **server**: business logic, database and API | `app/` (source code), `migrations/` (database versions), `tests/`, `ml_models/` (released model), `data/` (canonical tender dataset, award CSV), `scripts/`, `deploy/` |
| [`frontend/`](frontend/README.md) | The **web application** users see | `src/pages/` (company and admin pages), `src/components/`, `src/services/` (API calls), `src/types/` |
| [`docs/`](docs/README.md) | **Documentation** of the design and operation | proposal, architecture, API, database, chatbot, operations, user guide, reports |
| [`visualizations/`](visualizations/README.md) | **Diagrams and charts** for the report and presentation | `architecture/`, `workflow/` (draw.io), `data_analysis/` (EDA charts), `model_results/` |
| [`data/`](data/README.md) | **Local archive** of the original files (not published to GitHub) | `raw/` — first notebooks, sample tender PDFs, original diagrams |

## 3. Where to find …

| Looking for | It is in |
|---|---|
| The trained ML model | `backend/ml_models/tenderiq_domain_classification_pipeline.pkl` (+ `domain_labels.json`) |
| How the model was trained and evaluated | `research/notebooks/TenderIQ_Bangladesh_Data_Processing_Organized.ipynb` (Part 17), `research/model_evaluation/`, `research/reports/MODEL_OVERFITTING_CHECK.md` |
| Notebooks | `research/notebooks/` |
| The tender dataset | `backend/data/tender_list_bangladesh.csv` (11,117 rows) |
| Contract award data (who won) | `backend/data/awards/egp_awards_clean_5000.csv`, built by `research/notebooks/TenderIQ_eGP_Award_Intelligence.ipynb` |
| Source code | `backend/app/` (Python) and `frontend/src/` (TypeScript / React) |
| Tests | `backend/tests/unit/` (pure logic) and `backend/tests/api/` (API + database) |
| Database tables and their history | `backend/app/models/` and `backend/migrations/versions/` (0001 initial → 0004 contract awards) |
| Reports | `research/reports/` (data science) and `docs/reports/` (implementation) |
| Diagrams | `visualizations/architecture/` and `visualizations/workflow/` |
| Experiments that were tried and not released | `research/experiments/` |

## 4. Inside the backend (`backend/app/`)

| Folder | Role |
|---|---|
| `api/routes/` | HTTP endpoints: auth, tenders, eligibility, tracking, company, admin, ml, chat, awards |
| `services/` | Business logic used by the endpoints (one service per area) |
| `domain/` | Pure rules without web or database code: CSV parsing, matching rules, requirement extraction, keyword rules, award parsing |
| `models/` | Database tables (SQLAlchemy) |
| `schemas/` | Request / response formats (camelCase JSON for the frontend) |
| `ml/` | Loading and checking the released domain model |
| `chat/` | TiQO: intent examples and model, entity extraction |
| `pdf/`, `workers/` | PDF text extraction (with OCR fallback) and the background worker |
| `scraping/` | Daily collection from the public e-GP search |
| `core/` | Settings, database connection, security, logging, errors |
| `cli.py` | Administration commands (create admin, import tenders / awards, scrape, worker) |

## 5. Inside the frontend (`frontend/src/`)

| Folder | Role |
|---|---|
| `pages/company/` | Company Dashboard, Tender Discovery and details, Eligibility, Saved & Tracked, Profile, Documents |
| `pages/admin/` | Admin Dashboard, Tender Management and details, Dataset Import, PDF Upload, Requirement Review, Users, Statistics |
| `pages/shared/` | Pages for both roles: Market Insights, Settings |
| `components/` | Reusable UI: award cards, charts, chat widget, layout, badges, form controls |
| `services/` | API calls (real backend) and demo implementations (`mocks/`) |
| `types/` | TypeScript types matching the API |

## 6. Cleanup note (6 Dec 2026)

Six empty folders at the top level — `models/`, `notebooks/`, `reports/`, `src/`, `tests/` and a folder named
`requirements.tex/` — were removed. They were placeholders from the first project skeleton (13 Oct 2026) and never
held files; their contents live in the folders listed in section 3 (for example the model in
`backend/ml_models/`, notebooks in `research/notebooks/`, tests in `backend/tests/`). Git does not store empty
folders, so they were never part of the GitHub repository either.
