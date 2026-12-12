# Database

TenderIQ uses **MySQL 8** (`utf8mb4`) through SQLAlchemy 2. The schema is created by the Alembic migrations
[`0001_initial_schema`](../../backend/migrations/versions/20261115_0001_initial_schema.py),
[`0002_egp_scraper`](../../backend/migrations/versions/20261123_0002_egp_scraper.py) and
[`0003_chatbot`](../../backend/migrations/versions/20261123_0003_chatbot.py), which mirror the models in [`backend/app/models`](../../backend/app/models). The design diagram is
[`visualizations/architecture/TenderIQ_6_ER_Diagram.drawio`](../../visualizations/architecture/TenderIQ_6_ER_Diagram.drawio);
where it differs from the migration, the migration is authoritative.

## Tables (23, plus `alembic_version`)

| Area | Table | Key relationships / constraints |
|---|---|---|
| Accounts | `users` | `company_id` → companies (unique: one company per user) |
| | `refresh_tokens` | `user_id` → users; token stored as SHA-256 hash |
| | `login_attempts` | failed-login throttling |
| Companies | `companies` | |
| | `company_domains` | `company_id` → companies |
| | `company_projects` | `company_id` → companies |
| | `company_financials` | `company_id` → companies; unique (company_id, fiscal_year) |
| | `company_credentials` | `company_id` → companies |
| | `company_documents` | `company_id` → companies, `uploaded_by` → users; private storage key |
| Tenders | `import_batches` | `imported_by` → users |
| | `tenders` | unique `egp_tender_id`; e-GP portal status columns added by `0002` |
| | `tender_source_records` | `tender_id` → tenders, `import_batch_id` → import_batches; unique (tender_id, row_hash) |
| | `tender_domains` | `tender_id` → tenders; unique (tender_id, domain, source); source = portal / rule / model / admin (`rule` added by `0002`) |
| | `tender_documents` | `tender_id` → tenders; unique (tender_id, version_no) |
| | `tender_document_pages` | `document_id` → tender_documents; unique (document_id, page_no) |
| | `tender_requirements` | `tender_id` → tenders, `document_id` → tender_documents, `reviewed_by` → users |
| Matching | `tender_matches` | `company_id` → companies, `tender_id` → tenders (history kept) |
| | `tender_match_checks` | `match_id` → tender_matches, `requirement_id` → tender_requirements |
| Tracking | `tracked_tenders` | unique (company_id, tender_id); status saved / preparing / submitted / won / lost |
| Operations | `jobs` | `document_id` → tender_documents; PDF extraction queue |
| | `activities` | `company_id` → companies, `actor_user_id` → users |
| | `scrape_runs` | one row per e-GP scraper run (added by `0002`) |
| Chat | `chat_messages` | `user_id` → users (cascade delete); message, intent, confidence, reply, time (added by `0003`) |

## Commands

```bash
cd backend && source .venv/bin/activate
python -m app.cli check-db     # read-only: version, revision, existing tables
alembic upgrade head           # create / upgrade the schema
alembic current                # show the applied revision
```

`alembic downgrade base` drops every TenderIQ table and its data — do not run it on a database you want to keep.
