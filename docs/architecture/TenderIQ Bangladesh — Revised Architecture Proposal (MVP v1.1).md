# TenderIQ Bangladesh — Revised Architecture Proposal (MVP v1.1)

Nov 15, 2026 · @MD AFFHAN ANWAR BHUIYAN

## Executive summary

v1.1 replaces Supabase with a portable **MySQL 8 + FastAPI-managed auth + S3-compatible storage** design, separates the worker from the API, and adds a real backup and restore plan. The matching rules now allow self-reported company values to produce a *preliminary* Not Eligible, always labelled as unverified. This is an architecture document only. Nothing has been coded, created or changed in the project.

Key decisions in this revision:

| Area | v1.1 decision | Extra cost |
| --- | --- | --- |
| Database | MySQL 8 (target 8.4 LTS), InnoDB, `utf8mb4`, SQLAlchemy 2 + `mysqlclient` driver, Alembic | $0 on the recommended host |
| Auth | FastAPI-managed: Argon2id passwords, short-lived JWT access cookie, rotating refresh token stored hashed in MySQL, CSRF protection, email verification | $0 (free email tier, or admin approval as fallback) |
| Files | Storage interface with two backends: local private folder (development) and Cloudflare R2 (production); signed URLs valid for minutes | $0 within 10 GB |
| Worker | Separate `run-worker` process from the same Docker image; MySQL `jobs` table with `SKIP LOCKED` claims, leases, retries, dead-letter state | $0 (your laptop first) |
| Backups | Host's automatic backup, plus a nightly encrypted logical dump to separate storage; daily/weekly/monthly retention; monthly automated restore test | $0 within free limits |
| Tender ID | String, not integer: `VARCHAR(32)` with a binary NO PAD collation, preserved exactly; checked against the real data (all 10,583 IDs are 3–7 digits today) | — |
| Import | Counts computed from the files and compared to a versioned dataset profile; nothing hard-coded; stops on integrity discrepancies | — |
| Dates | Raw strings kept; parsed as "time as listed on e-GP"; no timezone applied until the source semantics are confirmed | — |
| Matching | Check outcomes Pass / Fail / Missing / Unverified, plus a separate evidence-quality tag on the company value | — |
| Hosting | Recommended: Oracle Cloud Always Free (MySQL HeatWave + one Arm VM) + Cloudflare Pages + R2. Fallback: about US$5/month managed MySQL. | $0 recommended; needs your decision |

Three decisions are still yours, listed at the end:

- Whether to open an Oracle Cloud account. It requires card verification.
- How the frontend and API share a site for secure cookies.
- Confirmation of the Unverified outcome definition.

## Final technology stack

The stack is the one you confirmed. The table adds the specific supporting choices, why each fits, what else exists, and what each costs.

| Layer | Recommendation | Why it fits | Alternatives | Trade-offs | Cost |
| --- | --- | --- | --- | --- | --- |
| Frontend | React + Vite + TypeScript, Tailwind CSS v4, shadcn/ui, TanStack Query, React Router | Static build, so hosting is free; shadcn/ui gives a professional dashboard look with components you own | Next.js | No server rendering; SEO doesn't matter for a logged-in tool | $0 |
| API client | Generated from FastAPI's OpenAPI schema (`openapi-typescript`) | Frontend types always match the backend | Hand-written fetch calls | One extra build step | $0 |
| Backend | Python 3.13, FastAPI, Pydantic v2 | Same language as the model, PDF and OCR tools | Django, Laravel | Fewer built-in admin tools than Django | $0 |
| ORM / migrations | SQLAlchemy 2 (sync), Alembic with MySQL dialect | Mature MySQL support; reviewed, versioned schema changes | Raw SQL, Django ORM | MySQL DDL is not transactional, so every migration needs a tested downgrade or forward fix | $0 |
| MySQL driver | `mysqlclient` (C driver); `PyMySQL` as a pure-Python fallback | Fast and the SQLAlchemy-recommended default | PyMySQL, aiomysql/asyncmy (async) | Needs MySQL client libraries in the Docker image; async not needed at this scale | $0 |
| Database | MySQL 8 (8.4 LTS locally and in CI), InnoDB, `utf8mb4` | Your decision; supports `SKIP LOCKED`, enforced `CHECK` constraints, JSON, FULLTEXT | PostgreSQL (rejected), MariaDB | No partial indexes or transactional DDL; workarounds described below | $0 (Oracle Always Free) or about US$5/mo |
| Auth | FastAPI-managed: `argon2-cffi` (Argon2id), `PyJWT`, HttpOnly cookies, refresh tokens in MySQL | Fully under your control; no external user store | Auth0, Clerk, Keycloak | You own password reset, lockout and email verification code | $0 |
| Email | Transactional email over an HTTPS API with a free tier (provider to be picked at M3) | Needed for verification and password reset | SMTP relay; admin approval only | Free tiers have daily caps; some hosts block SMTP ports, so use the HTTPS API | $0 |
| Storage | `StorageBackend` interface: `LocalPrivateStorage` (dev), `S3Storage` targeting Cloudflare R2 (prod) | S3 API is portable; R2 has no egress fees | Backblaze B2, OCI Object Storage, MinIO | Signed-URL logic must work the same on both backends | $0 within R2 free tier |
| Jobs | MySQL `jobs` table + `run-worker` CLI | No Redis or broker to host | Celery + Redis, RQ, Dramatiq | Lower throughput; fine for tens of documents a day | $0 |
| PDF text | `pdfplumber` (MIT) + `pypdfium2` (Apache-2.0 / BSD-3) | Permissive licences; good text and table access | PyMuPDF (AGPL-3.0 or paid licence) | Somewhat slower than PyMuPDF; licensing explained in the PDF section | $0 |
| OCR | Tesseract 5 + `pytesseract`, `eng` + `ben` data | Free, offline, private | Cloud OCR APIs | Slow on small CPUs; Bangla accuracy varies | $0 |
| ML | Existing pipeline, scikit-learn 1.6.1 with the training environment's numpy / scipy / joblib pins | Byte-identical serving of the delivered model | Retraining (not justified) | Locked to versions with wheels for your CPU architecture | $0 |
| LLM (optional) | Provider adapter, disabled by default | Optional per your decision | — | Costs and privacy terms vary by provider | $0 off; cents per 100 tenders if enabled |
| Containers | Docker, Docker Compose; one image with `api`, `worker`, `cli` commands | Same artefact on laptop, CI and server | Separate images | Larger image because OCR is included | $0 |
| CI | GitHub Actions: lint, tests against a real MySQL 8.4 service, OpenAPI export, image build, monthly restore test | Catches MySQL-specific issues early | — | Private repos have monthly minute limits | $0 |

## System architecture

The API only answers requests and queues work. Workers do anything slow. Workers can run in two places: on your laptop at first, and later inside the cloud network, both claiming jobs from the same MySQL `jobs` table. The browser reaches the API through the same site as the web app, so login cookies stay first-party.

```mermaid
flowchart LR
  U[Browser<br/>company user or admin]

  subgraph CF[Cloudflare - free]
    FE[Static React app<br/>Cloudflare Pages]
    PX[Same-site /api proxy<br/>Pages Function]
    R2D[(R2 bucket: documents<br/>private)]
    R2B[(R2 bucket: backups<br/>encrypted, private)]
  end

  subgraph OCI[Oracle Cloud Always Free]
    subgraph VM[Arm VM - Docker Compose]
      API[FastAPI API<br/>auth, REST, enqueue jobs]
      W2[Worker container<br/>later, optional]
      BK[Backup timer<br/>dump, encrypt, upload]
    end
    DB[(MySQL HeatWave 8.x<br/>private subnet, InnoDB)]
  end

  subgraph LAP[Your laptop]
    W1[Worker: run-worker<br/>same Docker image]
    CLI[CLI: import-tenders,<br/>verify-model]
  end

  LLM[[Optional LLM API<br/>off by default]]
  MAIL[[Email API<br/>verification, reset]]
  GH[GitHub Actions<br/>CI + monthly restore test]

  U --> FE
  U -- /api/* with HttpOnly cookies --> PX
  PX -- HTTPS --> API
  API --> DB
  API -- signed URLs only --> R2D
  API --> MAIL
  W1 -- SSH tunnel, least-privilege DB user --> DB
  W1 -- scoped token --> R2D
  W2 --> DB
  W2 --> R2D
  W1 -. if enabled .-> LLM
  CLI -- SSH tunnel --> DB
  BK --> DB
  BK --> R2B
  GH -- download + decrypt + restore into a test MySQL --> R2B
```

If you choose the US$5/month managed-MySQL fallback instead of Oracle, the picture is the same with two changes. The API runs on Render's free tier, which has cold starts. The laptop worker connects to the managed database over TLS with an IP allow-list instead of an SSH tunnel.

## MySQL 8 ER diagram

The diagram shows all 27 requested entities and four supporting ones: `dataset_profiles`, `user_sessions`, `email_tokens` and `backup_runs`. Key columns are shown for the tables where the design changed most. Every table uses a `BIGINT UNSIGNED AUTO_INCREMENT` surrogate key `id`, except `domains` and `procurement_types`, which use small fixed IDs.

```mermaid
erDiagram
  DATASET_PROFILES ||--o{ IMPORT_BATCHES : "checked against"
  IMPORT_BATCHES ||--o{ STAGING_TENDER_ROWS : loads
  TENDERS ||--o{ STAGING_TENDER_ROWS : "traced to"
  TENDERS ||--o{ TENDER_TITLE_VARIANTS : "all titles"
  STAGING_TENDER_ROWS ||--o{ TENDER_TITLE_VARIANTS : "first seen in"
  TENDERS ||--o{ TENDER_REVISIONS : "changes"
  IMPORT_BATCHES ||--o{ TENDER_REVISIONS : "caused by"
  TENDERS ||--o{ TENDER_DOMAINS : "labelled"
  DOMAINS ||--o{ TENDER_DOMAINS : ""
  PROCUREMENT_TYPES ||--o{ TENDER_DOMAINS : ""
  ML_MODELS ||--o{ TENDER_DOMAINS : "predicted by"
  TENDERS ||--o{ TENDER_DOCUMENTS : "versions"
  TENDER_DOCUMENTS ||--o| TENDER_DOCUMENTS : "replaces"
  TENDER_DOCUMENTS ||--o{ DOCUMENT_PAGES : pages
  TENDER_DOCUMENTS ||--o{ EXTRACTION_RUNS : "processed by"
  EXTRACTION_RUNS ||--o{ TENDER_REQUIREMENTS : proposes
  TENDERS ||--o{ TENDER_REQUIREMENTS : requires
  USERS ||--o{ USER_SESSIONS : "refresh tokens"
  USERS ||--o{ EMAIL_TOKENS : "verify, reset"
  USERS ||--o{ COMPANY_MEMBERS : "member of"
  COMPANIES ||--o{ COMPANY_MEMBERS : ""
  COMPANIES ||--o{ COMPANY_DOMAINS : "works in"
  DOMAINS ||--o{ COMPANY_DOMAINS : ""
  COMPANIES ||--o{ COMPANY_PROJECTS : "past contracts"
  COMPANIES ||--o{ COMPANY_FINANCIALS : "per fiscal year"
  COMPANIES ||--o{ COMPANY_CREDENTIALS : "licences, certificates"
  COMPANIES ||--o{ COMPANY_FILES : "proof uploads"
  COMPANY_FILES ||--o{ COMPANY_FINANCIALS : "proves"
  COMPANY_FILES ||--o{ COMPANY_CREDENTIALS : "proves"
  COMPANY_FILES ||--o{ COMPANY_PROJECTS : "proves"
  COMPANIES ||--o{ MATCH_RESULTS : ""
  TENDERS ||--o{ MATCH_RESULTS : ""
  MATCH_RESULTS ||--o{ MATCH_CHECKS : "one per requirement"
  TENDER_REQUIREMENTS ||--o{ MATCH_CHECKS : ""
  USERS ||--o{ AUDIT_LOG : "actor"

  TENDERS {
    bigint id PK
    varchar source_system "egp"
    varchar egp_tender_id "UNIQUE with source_system, utf8mb4_0900_bin"
    text canonical_title_display
    varchar canonical_title_status "provisional, reviewed, verified_on_source"
    varchar requirement_set_status "none, extracting, in_review, review_complete"
    varchar method_scope
    varchar method_code
    datetime published_at_listed "time as listed on e-GP"
    datetime closing_at_listed
    datetime closing_at_utc "NULL until timezone confirmed"
  }
  TENDER_DOCUMENTS {
    bigint id PK
    bigint tender_id FK
    int version_no
    bigint replaces_document_id FK
    varchar original_filename
    char sha256
    varchar storage_key
    varchar status
    bigint uploaded_by FK
    datetime uploaded_at
  }
  TENDER_REQUIREMENTS {
    bigint id PK
    bigint tender_id FK
    bigint extraction_run_id FK
    varchar req_type
    varchar operator
    decimal value_num
    varchar unit
    varchar mandatory "yes, no, unknown"
    text evidence_quote
    int page_no
    varchar review_status "unverified, verified, rejected, superseded"
  }
  COMPANY_FINANCIALS {
    bigint id PK
    bigint company_id FK
    varchar fiscal_year "e.g. 2024-25"
    char currency "BDT"
    decimal turnover
    decimal liquid_assets
    decimal credit_line
    varchar data_status "self_reported"
    bigint proof_file_id FK
    varchar proof_status "none, uploaded, verified, rejected"
    datetime updated_at
  }
  MATCH_CHECKS {
    bigint id PK
    bigint match_result_id FK
    bigint requirement_id FK
    bigint company_id FK
    bigint tender_id FK
    varchar outcome "pass, fail, missing, unverified"
    varchar operator
    decimal required_value_num
    decimal company_value_num
    varchar company_evidence "self_reported, proof_uploaded, proof_verified"
    json evidence_detail
    varchar engine_version
    datetime evaluated_at
  }
  BACKUP_RUNS {
    bigint id PK
    varchar kind "daily, weekly, monthly, restore_test"
    varchar status
    char sha256
    datetime started_at
  }
  JOBS {
    bigint id PK
    varchar job_type
    varchar idempotency_key "UNIQUE"
    json payload
    varchar status "queued, running, succeeded, failed, dead, cancelled"
    smallint priority
    int attempts
    int max_attempts
    datetime run_after
    varchar locked_by
    char lease_token
    datetime lease_expires_at
  }
```

## Schema and relationships

Every table was re-designed for MySQL 8, not renamed from v1. Evidence and source rows are append-only: they are never cascade-deleted, and corrections create new rows that point at the old ones.

**MySQL conventions used throughout**

| Topic | Rule | Why |
| --- | --- | --- |
| Engine, charset | InnoDB; `utf8mb4` with `utf8mb4_0900_ai_ci` for text, `utf8mb4_0900_bin` for identifiers and hashes | Full Unicode, including Bangla, for text. Identifiers compare exactly, byte for byte, with no padding. |
| Keys | `BIGINT UNSIGNED AUTO_INCREMENT` primary keys; a separate `public_id CHAR(26)` (ULID) on users, companies and documents for URLs | Fast joins; URLs don't reveal row counts |
| Status fields | `VARCHAR(24)` + `CHECK (col IN (...))` instead of `ENUM` | MySQL enforces `CHECK` since 8.0.16, and adding a value doesn't rewrite the table the way changing an `ENUM` does |
| Money | `DECIMAL(18,2)` + `currency CHAR(3)` (BDT for the MVP) | No floating-point rounding |
| System times | `DATETIME(6)` stored in UTC (`created_at`, `updated_at`) | `TIMESTAMP` stops at 2038 and silently converts by session time zone |
| Source times | Raw string + `DATETIME` "as listed" + nullable UTC column (see Import) | No timezone is assumed |
| JSON | MySQL `JSON` type only where the shape varies: job payloads, check evidence detail, import reports, audit diffs. Never used for anything filtered or joined on. | Queryable when needed, without hiding core fields |
| "Only one current row" | A generated column that equals the key only when current (else `NULL`) plus a `UNIQUE` index on it | MySQL has no partial unique indexes, and multiple `NULL`s are allowed in a unique index |
| Search | InnoDB `FULLTEXT` on titles and organisation | Built-in. Words under 3 characters (`innodb_ft_min_token_size`), such as "IT", are not indexed, so the domain filter covers those. |
| Isolation | Default `REPEATABLE READ`; job claims and imports use `READ COMMITTED` transactions | Fewer gap locks during queue claims and bulk upserts |

**Tender and ingestion**

| Table | Key columns | Unique / check | Indexes (purpose) | Foreign keys (on delete) |
| --- | --- | --- | --- | --- |
| `dataset_profiles` | version, source file names, expected SHA-256s, expected counts JSON, timezone status | `UNIQUE(version)` | — | — |
| `import_batches` | profile\_id, file name, file SHA-256, started/finished, status, computed counts JSON, report JSON | `None on the hash: re-importing the same file is allowed and must change nothing` | `(file_sha256), (started_at)` history | profile → RESTRICT |
| `staging_tender_rows` | batch\_id, source\_row\_no, raw columns exactly as text, row SHA-256, parse status, tender\_id (nullable until accepted) | `UNIQUE(batch_id, source_row_no)` | `(raw_tender_id)`, `(tender_id)` traceability | batch → RESTRICT; tender → RESTRICT |
| `tenders` | source\_system, egp\_tender\_id, display title, title status, requirement\_set\_status, method fields, listed/UTC dates, first/last seen batch | `UNIQUE(source_system, egp_tender_id)`; `CHECK` on statuses | `FULLTEXT(canonical_title_display, organization)`; `(closing_at_listed)`; `(method_code)`; `(requirement_set_status)` | — |
| `tender_title_variants` | tender\_id, title\_raw (exact), title\_display (cleaned copy), title\_sha256, first\_staging\_row\_id, seen\_count, is\_canonical, canonical\_key (generated), review fields | `UNIQUE(tender_id, title_sha256)`; `UNIQUE(canonical_key)` gives one canonical per tender | `FULLTEXT(title_display)`; `(review_status)` queue | tender → RESTRICT; staging row → RESTRICT |
| `tender_revisions` | tender\_id, batch\_id, field, old\_value, new\_value, detected\_at | — | `(tender_id, detected_at)` | both → RESTRICT |
| `domains` | id 1–10, name, model\_index (0–9 in `domain_labels.json` order) | `UNIQUE(name)`, `UNIQUE(model_index)` | — | — |
| `procurement_types` | Goods, Works, Services, Physical Services | `UNIQUE(name)` | — | — |
| `tender_domains` | tender\_id, domain\_id, procurement\_type\_id (nullable), source (`egp_category`, `model`, `admin`), model\_id, score, confirmed\_by | `UNIQUE(link_key) on a generated column CONCAT_WS(':', tender_id, domain_id, IFNULL(procurement_type_id,0), source, IFNULL(model_id,0)); a plain composite unique would let duplicates through, because MySQL treats NULLs as distinct` | `(domain_id, source, tender_id)` matching candidates | tender, domain, model → RESTRICT |
| `ml_models` | name, version, file SHA-256, sklearn/numpy/scipy/joblib versions, label order JSON, metrics JSON, loaded\_at | `UNIQUE(name, version)` | — | — |

**Company**

| Table | Key columns | Unique / check | Indexes | Foreign keys |
| --- | --- | --- | --- | --- |
| `users` | public\_id, email, password\_hash (Argon2id string), email\_verified\_at, is\_platform\_admin, failed\_logins, locked\_until, disabled\_at | `UNIQUE(email)` (stored lower-cased) | — | — |
| `user_sessions` | user\_id, refresh\_token\_hash (SHA-256), family\_id, expires\_at, revoked\_at, replaced\_by\_id, user\_agent, ip | `UNIQUE(refresh_token_hash)` | `(user_id, revoked_at)` | user → CASCADE (sessions have no evidence value) |
| `email_tokens` | user\_id, purpose, token\_hash, expires\_at, used\_at | `UNIQUE(token_hash)` | `(user_id, purpose)` | user → CASCADE |
| `companies` | public\_id, legal\_name, type, district, year\_established, profile\_completeness, archived\_at | — | `(archived_at)` | — |
| `company_members` | company\_id, user\_id, role (`owner`, `member`) | `UNIQUE(company_id, user_id)` | `(user_id)` authorisation lookups | company, user → RESTRICT |
| `company_domains` | company\_id, domain\_id, source (`self`, `model_suggested_confirmed`) | `UNIQUE(company_id, domain_id)` | `(domain_id)` | RESTRICT |
| `company_projects` | company\_id, title, client, client\_type, domain\_id, contract\_value, currency, start/end dates, completed, data\_status, proof\_file\_id, proof\_status | `CHECK(end_date >= start_date)` | `(company_id, domain_id, end_date)` similar-contract checks | company, domain, file → RESTRICT |
| `company_financials` | company\_id, fiscal\_year, currency, turnover, liquid\_assets, credit\_line (nullable), data\_status, proof\_file\_id, proof\_status, updated\_at, updated\_by | `UNIQUE(company_id, fiscal_year)`; amounts ≥ 0 | `(company_id, fiscal_year)` | RESTRICT |
| `company_credentials` | company\_id, credential\_type, identifier (optional, masked in UI), issuer, issue\_date, expiry\_date (nullable), recorded\_status, proof\_file\_id, proof\_status | `CHECK(expiry_date IS NULL OR expiry_date >= issue_date)` | `(company_id, credential_type)` | RESTRICT |
| `company_files` | public\_id, company\_id, purpose, original\_filename, mime, size, sha256, storage\_key, uploaded\_by, uploaded\_at, review\_status, reviewed\_by | `UNIQUE(company_id, sha256)` | `(review_status)` proof review queue | company, user → RESTRICT |

**Document intelligence**

| Table | Key columns | Unique / check | Indexes | Foreign keys |
| --- | --- | --- | --- | --- |
| `tender_documents` | public\_id, tender\_id, version\_no, replaces\_document\_id, is\_current, current\_key (generated), original\_filename, mime, size, sha256, storage\_key, page\_count, status, uploaded\_by, uploaded\_at, replacement\_reason | `UNIQUE(tender_id, version_no)`; `UNIQUE(tender_id, sha256)` refuses the same file twice; `UNIQUE(current_key)` | `(status)` processing; `(tender_id, is_current)` | tender, replaced doc, user → RESTRICT |
| `document_pages` | document\_id, page\_no, text, text\_source (`text_layer`, `ocr`), ocr\_confidence, ocr\_engine\_version, char\_count | `UNIQUE(document_id, page_no)` | `FULLTEXT(text)` admin search; `(ocr_confidence)` low-quality review | document → RESTRICT |
| `extraction_runs` | document\_id, extractor (`rules`, `llm`), extractor\_version, provider/model/prompt\_version, status, started/finished, token counts, cost\_estimate, job\_id | — | `(document_id, started_at)` history | document → RESTRICT |
| `tender_requirements` | tender\_id, document\_id, extraction\_run\_id, req\_type, operator, value\_num, value\_text, unit, period\_years, mandatory, evidence\_quote, page\_no, quote\_verified, review\_status, reviewed\_by/at, review\_note, supersedes\_id | `CHECK` on enums; `CHECK(page_no >= 1)` | `(tender_id, review_status)` matching and review queue; `(review_status, created_at)` admin queue | tender, document, run, user → RESTRICT |

**Matching and operations**

| Table | Key columns | Unique / check | Indexes | Foreign keys |
| --- | --- | --- | --- | --- |
| `match_results` | company\_id, tender\_id, label, domain\_fit (`established`, `suggested`), requirement\_set\_status\_at\_eval, has\_self\_reported\_basis, engine\_version, computed\_at, is\_current, current\_key (generated) | `UNIQUE(current_key)` keeps one current result per pair | `(company_id, is_current, label)` match list; `(tender_id)` recompute fan-out | company, tender → RESTRICT |
| `match_checks` | match\_result\_id, requirement\_id, company\_id, tender\_id, outcome, operator, required\_value\_num/text, company\_value\_num/text, company\_record\_ref (table + id), company\_evidence, proof\_status, requirement\_review\_status, explanation, evidence\_detail JSON, engine\_version, evaluated\_at, company\_value\_updated\_at | `UNIQUE(match_result_id, requirement_id)` | `(company_id, outcome)` dashboard "what's missing" | result, requirement → RESTRICT |
| `jobs` | see Background worker | `UNIQUE(idempotency_key)` | `(status, run_after, priority, id)` claiming; `(status, lease_expires_at)` recovery | — |
| `audit_log` | actor\_user\_id, action, entity\_type, entity\_id, before JSON, after JSON, ip, at | — | `(entity_type, entity_id, at)`; `(actor_user_id, at)` | actor → SET NULL only after a user is purged |
| `backup_runs` | kind, status, file name, size, sha256, started/finished, verified\_at, error | — | `(kind, started_at)` | — |

**Delete and retention policy**

- **Default is `ON DELETE RESTRICT`.** Nothing that holds source data or evidence is removed because a related row changed. Companies and files are archived (`archived_at`), not deleted.
- **`CASCADE` only for rows with no evidence value**: `user_sessions` and `email_tokens`.
- **Replacing a document or re-running extraction** adds new rows. Older requirements become `superseded`, and their match checks stay readable.

| Data | Retention |
| --- | --- |
| Staging rows, title variants, revisions, documents, pages, extraction runs, requirements | Kept for the life of the tender record |
| `match_results` / `match_checks` | Current result kept; history kept 180 days, then purged by a job |
| `jobs` | Succeeded: 30 days. Failed or dead: 180 days. |
| `audit_log` | At least 3 years; append-only, no updates or deletes from the app |
| Sessions and email tokens | Purged 30 days after expiry |
| Company account closure | Soft-archive. After a 30-day grace period, private files and financial values are purged; audit entries keep only IDs. |

**Which indexes serve which job**

- **Tender search:** FULLTEXT on variant titles and organisation, plus `tenders(closing_at_listed)`, `tenders(method_code)` and `tender_domains(domain_id, source, tender_id)` for filters.
- **Company matching:**
  - `company_domains(domain_id)` and `tender_domains(domain_id, source, tender_id)` to find candidates;
  - `tender_requirements(tender_id, review_status)` for the checks;
  - `match_results(company_id, is_current, label)` for the list.
- **Job claiming:** `jobs(status, run_after, priority, id)` makes `SKIP LOCKED` scan only ready rows. `jobs(status, lease_expires_at)` finds abandoned work.
- **Review queues:**
  - `tender_title_variants(review_status)`;
  - `tender_requirements(review_status, created_at)`;
  - `company_files(review_status)`;
  - `document_pages(ocr_confidence)`.

## Tender ID strategy

Tender IDs are stored as **exact strings**, never as numbers. Today's data happens to be all digits, but nothing guarantees future e-GP IDs, or other sources, will be. A string costs nothing and removes the risk of silent conversion.

**What the real files contain** (checked read-only on 15 Nov 2026, every value read as text)

| Check | Main CSV | Metadata CSV | Other handover CSVs (8 files) |
| --- | --- | --- | --- |
| Rows checked | 11,117 | 11,117 | All rows |
| Digits only | Yes, all | Yes, all | Yes, all |
| Length range | 3–7 characters (1 of 3, 31 of 4, 171 of 5, 3,454 of 6, 7,460 of 7) | Same | 5–7 |
| Leading zeros | 0 | 0 | 0 |
| Leading/trailing spaces | 0 | 0 | 0 |
| Non-ASCII characters | 0 | 0 | 0 |
| Values written as decimals (`123.0`) | 0 | — | — |

**Design**

| Element | Decision | Reason |
| --- | --- | --- |
| Column | `tenders.egp_tender_id VARCHAR(32) CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin NOT NULL` | 32 is over 4× today's longest ID. A binary NO PAD collation means `'123'` ≠ `'123 '` and case is significant, so two different IDs can never collapse. (`ascii_bin` and `utf8mb4_bin` are PAD SPACE and would ignore trailing spaces.) |
| Uniqueness | `UNIQUE(source_system, egp_tender_id)` | Prevents duplicates; leaves room for a second data source without collisions |
| Allowed format | `CHECK (egp_tender_id REGEXP '^[A-Za-z0-9][A-Za-z0-9._/-]{0,31}$')` | Accepts letters and common punctuation if they appear; rejects whitespace and control characters |
| Raw value | `staging_tender_rows.raw_tender_id` keeps the cell exactly as read, including any spaces or BOM | Full traceability |
| Normalisation policy | **No transformation.** The accepted ID equals the raw cell. A raw value with leading or trailing whitespace, internal spaces, or a decimal suffix is **rejected to review**, not trimmed. | Trimming or casting could merge two real tenders |
| Reading CSVs | Every column read as text (`dtype=str`, `keep_default_na=False`), with the UTF-8 BOM handled explicitly | Stops pandas turning IDs into floats or `NaN` |
| Sorting | Optional `egp_tender_id_num BIGINT UNSIGNED NULL`, filled by the importer only for all-digit IDs, used for sorting only, never as a key | Natural numeric order in lists |
| Foreign keys | Other tables reference `tenders.id`, the surrogate key, not the string | Smaller indexes; the ID string lives in one place |

**How it will be tested**

- Round trip: every ID read from the source equals the stored value byte for byte, for all rows.
- Edge-case fixtures go through the full import:
  - `00123` vs `123` stay separate;
  - `ABC-12/3` is accepted;
  - ` 123  ` and `1.23E+06` are rejected and reported;
  - a BOM before the first header cell is handled.
- The database itself refuses a duplicate `(source_system, egp_tender_id)`; the test inserts one directly.
- Leading zeros survive export, API JSON (always a string) and URLs.

## Import and validation workflow

The importer computes every count from the files, compares them with a **versioned dataset profile**, and only commits when the comparison passes. The audit figures (11,117 rows, 10,583 IDs, 534 duplicate rows, 23 conflicting titles) become the expected values in profile `egp-handover-2026-11-12`. They are data in a profile, never constants in code.

**Workflow** (`cli import-tenders --profile <version> --dry-run`, then `--commit`)

1. **Verify checksums.** SHA-256 of each file must match the profile; a mismatch stops the import.
2. **Read without modifying.** Source files are opened read-only, and every column is read as text.
3. **Stage raw rows.** Every row goes into `staging_tender_rows` exactly as read, with row number and row hash.
4. **Validate tender IDs.** Apply the ID policy above; rejected rows are listed with a reason.
5. **Find duplicate IDs** and group rows by ID.
6. **Find distinct title variants** per ID, compared on exact bytes. Each has a SHA-256 of the raw title.
7. **Flag conflicting titles**: IDs with more than one distinct raw title.
8. **Normalise procurement methods** with an explicit mapping table (e.g. `NCT, OTM` and `NCT OTM` both become scope NCT, method OTM). Unknown spellings are reported as unmapped and stop the import.
9. **Split categories** into domain and procurement type on the last `-`, but only if both parts match the lookup tables. Otherwise the category is reported as unmapped.
10. **Parse dates** into "as listed" values; no timezone is applied (next subsection).
11. **Upsert tenders** keyed on `(source_system, egp_tender_id)`.
12. **Link variants and source rows**, so every tender traces to its staging rows.
13. **Record revisions** when a known tender's values differ from the last import.
14. **Run validation checks** (table below).
15. **Write a detailed report** to `import_batches.report` and a Markdown file, listing every count, every rejected or flagged row, and the profile comparison.

**Computed counts and how discrepancies are handled**

| Count | Computed from | If it differs from the profile |
| --- | --- | --- |
| Total source rows | File | **Stop** if the checksum matched (impossible unless the reader is wrong); report if a new file |
| Unique tender IDs | Accepted rows | **Stop** for the same file; for a new file, require an approved new profile |
| Duplicate rows | Rows minus unique IDs | Same as above |
| Conflicting-title IDs | Step 7 | Report; new conflicts go to review, never block |
| Distinct title variants | Step 6 | Report |
| Tender–category links | Distinct (ID, category) pairs | Report; must equal links written |
| Invalid or missing IDs | Step 4 | **Stop** if more than the profile allows (0 today) |
| Invalid dates | Step 10 | **Stop** if more than allowed (0 today) |
| Unmapped categories or methods | Steps 8–9 | **Stop**; the mapping must be extended deliberately |
| Inserted / updated / unchanged / rejected | Step 11 | Must add up to the accepted unique IDs; a gap is a **stop** |

**Idempotency.** Re-running the same file produces:

- 0 inserted;
- 0 updated;
- 0 new variants;
- 0 revisions.

The batch and its staging rows are still recorded as an audit of the run. Unique keys on tenders, variants `(tender_id, title_sha256)` and links make duplicates impossible even if the code is wrong. A changed record writes a `tender_revisions` row with old and new values, then updates the current fields; nothing historical is overwritten.

**Title handling**

- **Raw titles are never edited or deleted.** Cleaning (non-breaking spaces, garbled characters) produces a separate `title_display` copy only.
- **New tenders with one title:** that title is canonical, with `canonical_title_status = provisional`.
- **Conflicting titles:** if a conflict exists in the actual source, the tender is flagged `needs_review`. A provisional canonical title is chosen only so the UI has something to show: the most frequent variant, then the earliest seen. The UI labels it "Provisional title — multiple versions on record". Length is not treated as evidence.
- **Review:** the reviewer picks a variant or records "multiple valid". Reviewer, date, decision and explanation are stored on the variant and in `audit_log`.
- **Source verification is a separate step.** `verified_on_source` is set only when someone has checked the title on e-GP and recorded the date.

**Dates and Bangladesh time**

What the files show:

- Publication values look like `09-Nov-2026 20:00,`, with a trailing comma in every row. Closing values look like `25-Nov-2026 13:00`.
- Neither has a timezone marker.
- Times cluster on office hours: publication most often 10:00 and 12:00, closing most often 12:00 and 14:00.

That pattern is consistent with Bangladesh local time but does not prove it. So:

| Stage | What is stored | What is shown |
| --- | --- | --- |
| Now (unconfirmed) | Raw string; `*_at_listed DATETIME` parsed with the exact pattern `%d-%b-%Y %H:%M` after removing only a single trailing comma; `*_at_utc = NULL`; `dataset_profiles.timezone_status = 'unconfirmed'` | "25 Nov 2026, 13:00 (as listed on e-GP)". Open/closed is computed against current Bangladesh time. Tenders within 24 hours of closing show "Closing soon — confirm the deadline on e-GP". |
| Investigation | Compare at least 10 tenders' listed times with e-GP's own pages and documentation; record the evidence in `docs/adr/` | — |
| After confirmation | One migration fills `*_at_utc` using the IANA zone `Asia/Dhaka` (not a fixed +6, so historical rules are applied correctly); status becomes `confirmed_asia_dhaka` | All times in Bangladesh time with the label "BST (UTC+6)" |

Unparseable or impossible dates (closing before publication, a year outside 2000–2100) are flagged for review, never guessed.

## Matching rules and evidence model

Each requirement check records two separate things: the **outcome** (did the company's value meet the tender's requirement?) and the **evidence quality** of the company value (self-reported, proof uploaded, or proof verified). This lets a self-reported value produce a preliminary Not Eligible, as you decided, while the UI always shows how strong the basis is.

**Check outcomes**

| Outcome | Exactly when | Counts toward the label? |
| --- | --- | --- |
| **Pass** | The requirement is admin-**verified**, and the company's recorded value for the right period or type meets it | Yes |
| **Fail** | The requirement is admin-verified, **mandatory = yes**, and the company's recorded value for the exact period or type does not meet it. For credentials, the tender requires a valid credential and an expiry date is recorded and has passed. | Yes: produces Not Eligible |
| **Missing** | The company has not recorded the value, or the recorded data does not cover the required period (e.g. one fiscal year missing from a 3-year average), or a credential has no expiry date recorded where validity matters | No: never becomes Fail |
| **Unverified** | The tender requirement is not yet admin-verified, or its mandatory flag is unknown. A provisional comparison may be shown for information only. | No |

**Evidence quality on the company side** (`company_evidence`): `self_reported` (no proof file), `proof_uploaded` (file attached, not reviewed) or `proof_verified` (an admin checked the file). A rejected proof falls back to `self_reported` with a note. Evidence quality never changes the outcome; it changes the wording and badges.

**Overall label**

```mermaid
flowchart TD
  S[Open tender with company-domain overlap] --> F{Any mandatory check = Fail?}
  F -- yes --> NE[Not Eligible - preliminary<br/>show failed requirement, both values, comparison,<br/>evidence quality of the company value]
  F -- no --> D{Domain fit established?<br/>portal category or admin-confirmed}
  D -- no, AI suggestion only --> PR[Possibly Relevant]
  D -- yes --> C{requirement_set_status = review_complete?}
  C -- no --> PR
  C -- yes --> M{Every mandatory check = Pass?<br/>no Missing, no Unverified}
  M -- no --> PR
  M -- yes --> RL[Relevant<br/>badge if any passing value is self-reported]
```

- **Not Eligible**: at least one mandatory Fail. The explanation shows:
  - the requirement and its quote and page;
  - the tender's required value and operator;
  - the company's recorded value and its fiscal year;
  - the comparison;
  - the evidence-quality tag.
- **Possibly Relevant**: no mandatory Fail, but domain fit is only an AI suggestion, or the requirement set isn't fully reviewed, or a mandatory check is Missing or Unverified. The page lists exactly what would change the result.
- **Relevant**: no Fail; domain fit established; requirement set reviewed complete; every mandatory check Pass. If any passing value is self-reported, the label carries "Includes self-reported information".

**Wording rules (fixed text, i18n keys)**

- On every match page: "Preliminary assessment by TenderIQ. This is not a decision of the procuring entity and does not replace reading the tender documents."
- On a Fail or Pass based on unverified company data: "Based on self-reported company information — not independently verified."
- On a Fail backed by verified proof: "Based on the company's verified records — still a preliminary comparison, not an official disqualification."

**Scope**

- **Matches list:** open tenders that share at least one domain with the company. Tenders with no overlap are excluded from Matches but stay fully searchable in discovery.
- **Full checks:** requirement types are built and tested for IT Services and Software first. Tenders in the other 8 domains appear in Matches as Possibly Relevant until their requirement types are covered. Discovery and classification still cover all 10 domains.

**What each `match_checks` row stores**

- requirement, company, tender and result IDs;
- outcome;
- operator;
- required value (number and/or text, unit, period);
- company value, plus a reference to the exact company record (table + id) and that record's `updated_at`;
- `company_evidence` and `proof_status`;
- the requirement's review status at evaluation time;
- plain-English explanation;
- `evidence_detail` JSON (e.g. the three fiscal-year turnovers used in an average, with their proof IDs);
- engine version and evaluation time.

Old results stay readable after recomputation, so any past label can be explained.

## Background worker

The worker is a separate process, `tenderiq run-worker`, started from the same Docker image as the API with a different command. The API never runs OCR, extraction, bulk tagging or matching inside a request. It writes a `jobs` row and returns `202 Accepted` with the job ID, which the UI polls.

**Job types**

| Job type | What it does | Idempotency key |
| --- | --- | --- |
| `extract_text` | Page text from the PDF text layer | `extract_text:doc:{document_id}` |
| `ocr_pages` | OCR for pages without a text layer | `ocr_pages:doc:{document_id}:engine:{tesseract_version}` |
| `extract_requirements` | Rules extractor, or LLM if enabled and requested | `extract_req:doc:{id}:{extractor}:{version}` |
| `classify_tenders` | Model tagging for a batch or a single tender | `classify:{batch_or_tender}:model:{model_version}` |
| `recompute_matches` | Matching for one company, or for all companies affected by one tender | `match:{scope}:{id}:{trigger_event_id}` |
| `purge_expired` | Retention clean-up | `purge:{date}` |

Bulk CSV import stays a CLI command, not a job. It is run deliberately by you, with a dry run first.

**`jobs` table**: `id`, `job_type`, `idempotency_key` (UNIQUE), `payload` JSON, `status` (`queued`, `running`, `succeeded`, `failed`, `dead`, `cancelled`), `priority` (higher first), `attempts`, `max_attempts` (default 5), `run_after`, `created_at`, `started_at`, `heartbeat_at`, `completed_at`, `locked_by` (worker identity: host + process ID + random suffix), `lease_token` (random per claim), `lease_expires_at`, `last_error` (text, truncated), `error_history` JSON, `result` JSON, `created_by`.

**Claiming a job atomically** (MySQL 8 supports `SKIP LOCKED` from 8.0.1; behaviour is verified by a concurrency test in CI)

```sql
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;
SELECT id FROM jobs
 WHERE status = 'queued' AND run_after <= UTC_TIMESTAMP(6)
 ORDER BY priority DESC, id
 LIMIT 1
 FOR UPDATE SKIP LOCKED;
UPDATE jobs
   SET status = 'running', attempts = attempts + 1,
       locked_by = :worker, lease_token = :token,
       started_at = UTC_TIMESTAMP(6), heartbeat_at = UTC_TIMESTAMP(6),
       lease_expires_at = UTC_TIMESTAMP(6) + INTERVAL 5 MINUTE
 WHERE id = :id;
COMMIT;
```

This is illustrative SQL for the design, not implementation code. The `(status, run_after, priority, id)` index keeps the locked scan small. A second worker skips the locked row instead of waiting, so two workers never claim the same job.

**Safety rules**

- **Fencing.** Every later write (heartbeat, result, completion) includes `WHERE id = :id AND lease_token = :token`. A worker that lost its lease, for example after a laptop sleep, updates 0 rows and stops without writing results.
- **Heartbeat.** Every 60 seconds the worker extends `lease_expires_at` by 5 minutes. Long OCR jobs process page by page, so heartbeats keep flowing.
- **Recovery.** A reaper, run by every worker each minute, returns `running` jobs whose lease expired to `queued`, or moves them to `dead` if `attempts >= max_attempts`. The reaper also uses `SKIP LOCKED`.
- **Retry with backoff.** `run_after = now + min(30 s × 2^attempts, 1 h)` plus random jitter. Errors marked permanent (corrupt PDF, file missing) go straight to `failed` without retrying.
- **Idempotent handlers.** Results are written as new rows tied to the job: a new `extraction_runs` row, and pages upserted on `(document_id, page_no)`. A retried job reaches the same end state and never duplicates or overwrites earlier evidence.
- **Dead letters.** `dead` and `failed` jobs stay visible in the admin Jobs page, with error history, a Retry button (re-queue with attempts reset and the action audited) and Cancel.
- **Admin visibility.** The Jobs page shows counts by status, oldest queued age, active workers (from recent heartbeats) and per-job timeline. A dashboard banner appears when the oldest queued job is over 1 hour old, for example because no worker is running.

**Where workers run**

| Stage | Worker location | How it reaches the database and files | Limits |
| --- | --- | --- | --- |
| MVP | Your laptop: `docker compose run worker` | SSH tunnel through the cloud VM (or a managed bastion) to MySQL. A dedicated MySQL user `tenderiq_worker` may only touch jobs, document, page, extraction and requirement tables. An R2 token is scoped to the documents bucket. | Jobs wait while the laptop is off or offline. Long OCR needs the laptop awake. Home network drops are handled by leases and fencing. |
| Later, $0 | A `worker` container on the same Oracle VM | Inside the private network; no tunnel | Shares the VM's free CPU and RAM with the API; concurrency is limited to 1 |
| Later, paid | A separate hosted worker | Same image and command | Only when volume or budget justify it |

**Laptop credential handling**

- Secrets are kept in a local `.env.worker` that is git-ignored and readable only by your user account, or in your OS keychain.
- The SSH key is used only for the tunnel, with a passphrase.
- The worker's DB user and R2 token can be revoked from the server in minutes if the laptop is lost.
- Workers never hold the API's JWT signing key or the backup decryption key.

## Backup and disaster recovery

There are two independent backup layers, plus an automated restore test. Targets for the MVP are a **recovery point objective (RPO) of 24 hours**, meaning at most one day of data lost, and a **recovery time objective (RTO) of 4 hours** to be serving again.

| # | Requirement | Design |
| --- | --- | --- |
| 1 | Automated consistent backups | **Layer 1:** the host's own automatic backup. Oracle's Always Free MySQL HeatWave enables it with a fixed 1-day retention ([Oracle docs](https://docs.oracle.com/en-us/iaas/mysql-database/doc/creating-always-free-db-system.html)). **Layer 2:** a nightly logical dump at 02:30 Bangladesh time, run by a systemd timer on the VM inside the private network. |
| 2 | Dump method | `mysqldump --single-transaction --routines --triggers --events --hex-blob --set-gtid-purged=OFF`. `--single-transaction` gives a consistent snapshot of InnoDB tables without locking the app. MySQL Shell `util.dumpInstance()` is the faster parallel alternative if the database grows. |
| 3 | Encryption | Compress with zstd, then encrypt with `age` to a public key. Only the public key lives on the server; the private key is kept offline by you and as a GitHub Actions secret for the restore test. |
| 4 | Remote, separate storage | A dedicated private bucket, `tenderiq-backups`, on Cloudflare R2: a different provider from the database host. It has its own write-only credentials, separate from the documents bucket. Uploaded files are never overwritten (date-stamped names). |
| 5 | Retention | 7 daily + 4 weekly (Sunday) + 6 monthly (1st of month), enforced by a prune step and R2 lifecycle rules. Expected size is a few tens of MB compressed per dump, well inside R2's 10 GB free storage. |
| 6 | Integrity | SHA-256 of the encrypted file is computed before upload, stored in `backup_runs` and as a sidecar `.sha256` object, and re-verified by downloading after upload. |
| 7 | Notifications | Every run writes a `backup_runs` row (status, size, hash, duration, error) shown on the admin dashboard. A failure, or no successful run in 26 hours, raises a dashboard banner and an email to you through the same email API used for verification. |
| 8 | Restore instructions | `docs/runbooks/restore.md` covers: provision MySQL 8.4 → download the dump → verify hash → decrypt → load → run `cli verify-db` (row counts against `backup_runs`, FK check, sample traceability) → point the app at it. Also a separate procedure for restoring R2 documents from the mirror. |
| 9 | Periodic restore test | A monthly GitHub Actions workflow downloads the latest backup, verifies and decrypts it, restores into a throwaway MySQL 8.4 service container, runs `verify-db`, and records the result as a `restore_test` run. Before release, you also do one manual restore drill (M8). |
| 10 | RPO / RTO | RPO 24 h (nightly dump), with an optional extra dump after each bulk import. RTO 4 h for one person following the runbook. Both are reasonable for a pre-revenue MVP and would tighten with paid point-in-time recovery. |

**Documents.** PDFs and proof files in R2 are written once under content-addressed keys and never overwritten. A weekly `rclone` copy mirrors the documents bucket to a second location: a Backblaze B2 or OCI Object Storage free tier, or an encrypted external drive. A database restore without the files would leave dangling evidence.

**Never committed to Git:** database dumps, company financial data, proof documents, secrets, production `.env` files, or the backup private key. These are enforced by `.gitignore`, a pre-commit secret scanner and a CI check.

**Free-tier limits and what changes if storage costs money**

- R2 is free up to 10 GB-month of storage, 1 million write and 10 million read operations a month, with free egress ([Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/)).
- Above that, storage is billed at US$0.015 per GB-month. At this project's size, that is cents.
- If no free bucket is available, the fallback is encrypted dumps on your laptop plus an external drive. That is weaker, because it depends on you remembering, and it would be documented as a risk.

A scheduled backup touches the database, but it is **not** a reliable way to stop a free host from pausing or reclaiming resources. Hosts define "idle" on their own terms and change them; Oracle's rule for compute instances is described under Deployment.

## Authentication and security

Authentication is fully FastAPI-managed, with users and sessions stored in MySQL as you preferred. A third-party provider is not recommended for the MVP. Auth0 or Clerk would store users outside MySQL, add a vendor and free-tier caps, and still need the same company-role checks in the backend. Self-hosted Keycloak needs its own server and memory, which the free VM can't spare.

**Authentication design**

| Element | Design | Reason |
| --- | --- | --- |
| Passwords | Argon2id via `argon2-cffi`, at least OWASP's baseline (19 MiB memory, 2 iterations, 1 lane), tuned upward if login stays under \~300 ms. Re-hash on login when parameters change. Minimum 10 characters; check against a common-password list. | Memory-hard hashing; no plaintext ever stored or logged |
| Access token | JWT (HS256, server-side secret), 15-minute expiry, claims: user ID, session ID, issued and expiry times. Sent as an `HttpOnly; Secure; SameSite=Lax; Path=/api` cookie. | JavaScript can't read it, which limits damage from XSS |
| Refresh token | Random 256-bit value in a separate `HttpOnly` cookie limited to `Path=/api/auth/refresh`, 14-day expiry. Only its SHA-256 hash is stored in `user_sessions`. **Rotated on every use.** Reuse of an old token revokes the whole session family (theft detection). | Long sessions without long-lived JWTs; server-side logout and revocation |
| CSRF | `SameSite=Lax`, plus a double-submit CSRF token: a readable cookie whose value must be echoed in an `X-CSRF-Token` header on every POST, PUT, PATCH or DELETE | Defence in depth for cookie-based auth |
| Same-site requirement | The API must be served from the same site as the web app. Recommended: a Cloudflare Pages Function proxies `/api/*` to the backend, so the browser sees one origin and there is no CORS. Alternative: a custom domain with `app.` and `api.` subdomains, about US$10/year. | Cross-site cookies are blocked by many browsers |
| Email verification | Signed one-time token (hashed in `email_tokens`), 24-hour expiry, sent through a free-tier transactional email API. Fallback if email isn't set up: new accounts wait for admin approval. | Works without a paid service |
| Password reset | One-time token, 30-minute expiry, all sessions revoked after reset; same response whether or not the email exists | Prevents account enumeration |
| Lockout and rate limits | Per-account failure counter with temporary lock (e.g. 10 failures → 15 minutes), plus per-IP limits on login, registration, reset and upload | Slows guessing attacks |
| Platform admin | No self-registration. Granted only by `cli make-admin <email>` on the server, and recorded in `audit_log`. | Your requirement |

**Authorisation**

- Every company route goes through one dependency: it loads the company by `public_id`, checks `company_members` for the current user and role, and returns **404**, not 403, to non-members, so private companies can't be discovered.
- Roles:
  - `owner`: edit everything.
  - `member`: read and edit the profile, but can't change membership. Invitations are outside the MVP.
  - Platform admin: tenders, documents, reviews and jobs. Admins see company data only through explicit, audited proof-review screens.
- An automated test suite walks every company endpoint as a member of company A against company B's IDs.

**Files**

- Uploads stream through the API:
  - size limit (tender PDFs 25 MB, proof files 10 MB);
  - magic-byte type check (PDF, PNG, JPEG only);
  - SHA-256;
  - storage under a random key.
- Downloads: the API checks permission, then issues an R2 pre-signed GET URL valid for 5 minutes, with `Content-Disposition: attachment`. Bucket objects are never public. Locally, the same interface serves files through an authenticated endpoint.
- PDFs are parsed only in the worker, with page and time limits, never in the API.

**Data protection**

- Company financials, credentials and proof files are never sent to an LLM, never written to logs, and excluded from error reports.
- Credential numbers (e.g. TIN) are optional and masked in the UI. The check usually needs only the fact and the expiry date.
- All traffic uses HTTPS. MySQL connections require TLS where the host supports it, and travel over the private network or the SSH tunnel.
- Least-privilege database users:
  - `tenderiq_api`: DML on app tables, no DDL.
  - `tenderiq_worker`: limited tables.
  - `tenderiq_migrate`: DDL, used only by Alembic.
  - `tenderiq_backup`: read-only plus the privileges dumps need.
- Secrets live in host environment variables or a local `.env` that is never committed. A `.env.example` documents names only.

**Web hardening**

- Security headers: CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy`.
- Strict Pydantic validation on every request.
- Dependency audits in CI (`pip-audit`, `npm audit`).
- Error responses never include stack traces.
- `audit_log` records logins, admin actions, verifications and data exports.

## ML integration and model security

The delivered model is served byte-for-byte, under the same library versions it was trained with. It does one thing: suggest procurement domains from a tender title. It does not read PDFs, extract requirements or judge eligibility, and the UI never implies otherwise.

**Dependency pins** (from `08_Environment/environment_info.txt` in the handover)

| Package | Pinned version | Status |
| --- | --- | --- |
| Python | 3.13 (training: 3.13.18) | Docker base image pinned by digest |
| scikit-learn | **1.6.1** | Fixed by your decision; never upgraded silently |
| numpy | 2.4.6 | Same as training; must be confirmed in the clean-Docker smoke test |
| scipy | 1.16.3 | Same as training; confirm in smoke test |
| joblib | 1.6.0 | Same as training; confirm in smoke test |
| pandas, nltk | Not needed at runtime | Import CLI only (pandas 2.2.3) or not at all |

Two things are not yet verified and are part of milestone 1:

- **Architecture.** Ready-made packages (wheels) for this exact combination must exist for **linux/arm64** if the Oracle Arm VM is used, as well as linux/amd64.
- **Clean load.** The model must load with **no** `InconsistentVersionWarning` in a fresh container. My earlier test used scikit-learn 1.9.1 and showed the warning; it was not a 1.6.1 test.

If arm64 wheels are missing, the API runs on an amd64 VM shape instead. The model is never re-saved.

**Trust boundary**

- A `.pkl` file is executable code in practice: loading it can run instructions chosen by whoever made it. The allowlisted unpickler from the audit narrows what can run, but it is **not** a security guarantee, because allowed library classes can still be combined in unexpected ways.
- The real protection is **provenance**. TenderIQ loads exactly one artefact: the file whose SHA-256 is `88b8e60f2c849b07f317ea27f8b8b87042c37b7f5659660548d8112639093b69`. That hash is recorded in the data-science release manifest you handed over, and copied into `ml/models/domain_v1/model.yaml` and `docs/adr/` on the date of handover.
- The file is part of the reviewed repository or Docker image, read-only, and checked at every start-up.
- **Never loaded:** model files uploaded through the app, downloaded from URLs, or found anywhere outside the registry folder. There is no endpoint that accepts a model.

**Start-up checks** (the service refuses to start on any failure)

1. File SHA-256 matches the manifest.
2. Installed versions of scikit-learn, numpy, scipy and joblib equal the pins.
3. `domain_labels.json` has 10 labels in the recorded order, matching the `domains.model_index` seed.
4. The loaded object is a `Pipeline(TfidfVectorizer → OneVsRestClassifier(LinearSVC))` with 10 estimators.
5. A fixed set of 8 smoke-test titles returns the recorded expected domains.

**Serving**

- **Batch tagging:** runs as `classify_tenders` jobs in the worker. Results go to `tender_domains` with `source = model`, the model ID and per-domain margin scores.
- **API predictions:** small on-demand predictions, such as suggesting domains from a company's description, run in the API process. They take milliseconds.
- **No probabilities:** LinearSVC returns margins. These are shown as High / Medium / Low bands, never percentages.
- **No label:** titles with no positive margin (about 0.5% of the 10,583 audited titles) get the top domain flagged `low_confidence`.

**Keeping sources distinct**

- `tender_domains.source` separates `egp_category`, `model` and `admin`.
- UI badges read "Portal category", "AI-suggested" and "Admin-confirmed".
- Only portal or admin domains establish domain fit; model-only domains cap a tender at Possibly Relevant.

**What the metrics mean.** Test micro-F1 0.935 and 5-fold CV micro-F1 0.927 measure agreement with e-GP portal categories. They do not measure real-world understanding of tenders or eligibility accuracy, and the Model Info page says so.

## PDF intelligence workflow

In the MVP, an admin uploads each PDF manually and attaches it to a tender ID, because the dataset has no reliable direct document URLs. Every version and every extraction is kept. Requirements stay `unverified` until an admin reviews them.

```mermaid
flowchart TD
  A[Admin chooses tender by e-GP ID<br/>uploads PDF + reason if replacing] --> B{Tender exists? PDF magic bytes?<br/>under 25 MB? sha256 new for this tender?}
  B -- no --> X[Reject with reason]
  B -- yes --> C[Store in private bucket<br/>new tender_documents row, version n+1<br/>previous version: is_current = false, kept]
  C --> D[Job extract_text<br/>pdfplumber per page]
  D --> E{Text layer usable?}
  E -- no --> F[Job ocr_pages<br/>pypdfium2 render + Tesseract eng+ben<br/>confidence per page]
  E -- yes --> G[document_pages saved]
  F --> G
  G --> H[Job extract_requirements<br/>rules v1 default]
  H -. only if LLM flag on and admin requests .-> L[LLM extractor<br/>tender pages only, strict JSON]
  H --> V[Validate: quote found on page,<br/>units parsed to BDT, ranges, mandatory flag]
  L --> V
  V -- fails --> R[Logged as rejected proposal]
  V -- passes --> Q[tender_requirements<br/>review_status = unverified]
  Q --> AD{Admin review}
  AD -- verify / edit --> OK[verified]
  AD -- reject --> NO[rejected]
  OK --> RS[Admin marks requirement set<br/>review_complete]
  RS --> M[Job recompute_matches]
```

**Versions and history**

- A corrected or replacement PDF becomes version n+1, with `replaces_document_id`, original filename, SHA-256, upload time, uploader, status and reason.
- The old version stays downloadable.
- Its extraction runs and requirements are marked `superseded`, never deleted, and the tender's `requirement_set_status` returns to `in_review`.
- Re-running extraction on the same version creates a new `extraction_runs` row.

**`requirement_set_status` on each tender**

- `none`: no documents.
- `extracting`: jobs running.
- `in_review`: proposals waiting for review.
- `review_complete`: an admin confirmed that every requirement in the current documents has been reviewed, and recorded who and when.

Only `review_complete` lets a tender be labelled Relevant.

**Requirement types for IT Services and Software (MVP)**

- General experience (years).
- Similar contracts (count, minimum value, period).
- Average annual turnover (BDT, years).
- Liquid assets or credit line (BDT).
- Licences and registrations (trade licence, TIN, VAT/BIN).
- Certifications (e.g. ISO 9001/27001, vendor partnerships).
- Key personnel: recorded but not matched in the MVP.
- Tender security: informational only.

Patterns are written only after reading your sample PDFs. Section names and form numbers are not assumed.

**Optional LLM extractor (off by default)**

- Behind the feature flag `LLM_EXTRACTION_ENABLED=false`; also needs an explicit admin action per document.
- Receives only tender PDF page text. It never receives company financials, credentials, proof documents or any private company information. The adapter has no access to company tables.
- Must return the same JSON schema as the rules extractor, with an exact quote and page number for every item. Items whose quote isn't found verbatim on that page are rejected.
- Its output is always a proposal (`unverified`). It can never set `verified`.
- Every run records provider, model, prompt version, tokens and estimated cost.
- Cost and privacy are as in v1: cents per hundred tenders on a paid API. Free tiers of some providers may use submitted content to improve their products, which is acceptable only because tender documents are public.

**PDF library licensing**

| Library | Licence | Implication | Recommendation |
| --- | --- | --- | --- |
| pdfplumber (with pdfminer.six) | MIT | Use freely in open or closed software | **Default** for text and tables |
| pypdfium2 (PDFium) | Apache-2.0 / BSD-3 | Use freely; keep the licence notices | **Default** for rendering pages for OCR |
| Tesseract | Apache-2.0 | Use freely | **Default** OCR |
| PyMuPDF | AGPL-3.0, or a paid commercial licence from Artifex | AGPL requires you to offer the complete source of the whole application to anyone who uses it over a network. Acceptable for an open-source university project; a problem for a closed commercial product unless a licence is bought. | Optional, only if the repository is public and you accept AGPL terms |

## Frontend page structure and MVP scope

The frontend is a modern SaaS dashboard: shadcn/ui components on Tailwind CSS v4, with a left sidebar, top bar and content area, and light and dark themes. It is English-only for the MVP, with every string behind an i18n key (`react-i18next`) so Bangla can be added later without touching components.

| Area | Page (route) | Contents | MVP |
| --- | --- | --- | --- |
| Public | Landing (`/`) | What TenderIQ does; stated data limits (partial e-GP sample, preliminary assessments) | Yes |
| Public | Sign up, sign in, verify email, reset password (`/auth/*`) | Forms with server-side errors; verification status | Yes |
| Company | Onboarding wizard (`/onboarding`) | Company → domains (with AI suggestions to confirm) → past contracts → financials → credentials and proof; save and resume | Yes |
| Company | Dashboard (`/app`) | Counts by label; open tenders closing within 7 days; profile completeness; "Missing information blocking matches" | Yes |
| Company | Tender discovery (`/app/tenders`) | All 10 domains; full-text search; filters for domain (by source), method, organisation, open/closed, closing date; "Based on a partial e-GP sample" note | Yes |
| Company | Tender detail (`/app/tenders/:egpId`) | Metadata with listed-time label; all title variants; domain badges by source; current and previous documents; verified requirements with quote and page; my match | Yes |
| Company | Matches (`/app/matches`) | Tabs for Relevant, Possibly Relevant and Not Eligible; only tenders with domain overlap; evidence-quality badges | Yes |
| Company | Match explanation (`/app/matches/:egpId`) | Requirement-by-requirement checklist: outcome, required vs recorded value, comparison, evidence quality, what would change the result; fixed disclaimer text | Yes |
| Company | Company profile (`/app/company/*`) | Contracts, financials by fiscal year, credentials with expiry, proof files with review status | Yes |
| Company | Members and invitations | Owner invites colleagues | Later |
| Admin | Overview (`/admin`) | Job health, backup status, review queue counts, last import | Yes |
| Admin | Imports (`/admin/imports`) | Batch reports, profile comparison, flagged rows | Yes |
| Admin | Title review (`/admin/titles`) | Variants side by side, decision, explanation, source-verification date | Yes |
| Admin | Documents (`/admin/documents`) | Upload or replace PDF for a tender ID, version history, page viewer with OCR confidence | Yes |
| Admin | Requirement review (`/admin/requirements`) | Proposal beside its page and highlighted quote; verify, edit or reject; mark set complete | Yes |
| Admin | Proof review (`/admin/proofs`) | Company proof files awaiting verification (audited access) | Yes |
| Admin | Jobs (`/admin/jobs`) | Status counts, workers seen, failed and dead jobs with retry or cancel | Yes |
| Admin | Model info (`/admin/model`) | Version, checksum, pins, metrics with their caveat | Yes |
| — | Analytics (trends, win rates) | — | Later |

Shared building blocks: app shell, `ProtectedRoute(role)`, data table with server-side paging, filter bar, `DomainBadge(source)`, `MatchLabelBadge`, `EvidenceQualityBadge`, `RequirementChecklist`, `EvidenceQuote(page)`, `ListedTime`, file uploader with progress, job status pill, empty and error states, confirm dialog.

## Free-first deployment and cost limits

Free managed MySQL has become scarce in 2026. The only genuine MySQL 8 InnoDB option at $0 that I found is Oracle Cloud's Always Free tier, so that is the recommendation, with a US$5/month fallback. Nothing free is permanent or production-grade. Every piece runs from the same Docker image and standard MySQL dumps, so moving hosts is a configuration change.

**MySQL hosting**

| Option | Free capability | Limits and risks | Verdict |
| --- | --- | --- | --- |
| **Oracle Cloud MySQL HeatWave Always Free** | Single-node MySQL with 50 GB storage and 50 GB backup storage ([Oracle](https://www.oracle.com/mysql/free/)); MySQL Enterprise 8.0 and higher on InnoDB | Card required to sign up. Reachable only from inside Oracle's network, so it needs the VM, a bastion or a tunnel ([Oracle architecture guide](https://docs.oracle.com/en/solutions/choose-mysql-architecture)). Always created on the latest version, so it may be newer than 8.4 and must be tested. Automatic backup retention fixed at 1 day. Connection limits not yet confirmed. | **Recommended** |
| Aiven for MySQL | Free MySQL can no longer be created; existing free services are powered off and deleted on 21 Dec 2026 ([Aiven](https://aiven.io/docs/products/mysql/howto/mysql-free-tier-migration-options)) | Developer plan about US$5/month ([Aiven](https://aiven.io/free-mysql-database)) | **Paid fallback** |
| TiDB Cloud Starter | MySQL-compatible; 5 GiB row storage and 50M request units per month per instance ([PingCAP](https://www.pingcap.com/products/tidbcloud/pricing/)) | Not MySQL 8 or InnoDB. Locking differs, for example no gap locks ([TiDB docs](https://docs.pingcap.com/tidb/v4.0/pessimistic-transaction)), so the `SKIP LOCKED` queue and other assumptions would need re-validation. | Not recommended |
| PlanetScale | Free plan removed ([CloudInsight](https://cloudinsight.cc/en/blog/free-cloud-database)) | — | Not viable |
| Self-hosted MySQL 8.4 in Docker on the free VM | Full control | You patch it and own every backup; uses the VM's limited RAM | Backup option if HeatWave isn't available in your region |

**Other components**

| Component | Recommended | Free-tier facts | Limits that matter | Paid upgrade |
| --- | --- | --- | --- | --- |
| API host | Oracle Always Free Arm VM running Docker Compose (API + backup timer; worker later) | Always on, so no cold starts | Oracle may reclaim an Always Free instance if, over 7 days, 95th-percentile CPU, network and (Arm) memory use all stay under 20% ([Oracle](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm)). A quiet demo API could qualify. "Out of capacity" errors happen when creating Arm VMs. Reported allowances have been reduced in 2026, so check the console. | Pay-as-you-go account (no reclamation), or Render Starter |
| API host, alternative | Render free web service | 512 MB RAM, 0.1 CPU; sleeps after 15 minutes idle and takes about a minute to wake; disk wiped on restart ([Render](https://render.com/docs/free)) | Cold starts; needs the managed-MySQL fallback because it can't reach Oracle's private network | Starter about US$7/month removes sleep |
| Frontend | Cloudflare Pages | 500 builds/month, unlimited static requests and bandwidth ([Cloudflare](https://pages.cloudflare.com/)) | — | Rarely needed |
| Same-site API proxy | Pages Function forwarding `/api/*` | Draws on the Workers free allowance of 100,000 requests/day ([analysis](https://temps.sh/blog/cloudflare-pages-free-tier-limits-2026)) | Fine for an MVP; very large uploads may need direct-to-API routing with a custom domain | Custom domain about US$10/year |
| Private files | Cloudflare R2, bucket `tenderiq-documents` | 10 GB-month, 1M write and 10M read operations per month, free egress ([Cloudflare](https://developers.cloudflare.com/r2/pricing/)) | Free tier applies to Standard storage only | US$0.015 per GB-month above 10 GB |
| Backups | R2 bucket `tenderiq-backups` + HeatWave automatic backup | Shares the 10 GB | Separate credentials; different provider from the database | Same as above |
| Worker | Your laptop, later the VM | $0 | Availability; tunnel needed | Separate worker VM |
| CI | GitHub Actions | Free for public repos; capped minutes for private | Restore test about 5 minutes a month | — |

**Connection budget.** Connection limits on the free database are not yet confirmed, so pools are kept deliberately small:

- API: pool of 5, with 5 overflow;
- each worker: 2;
- CLI: 1;
- backup: 1.

That totals 14 or fewer. It will be checked against the host's `max_connections` at setup.

**Monthly cost**

| Scenario | Monthly cost | When |
| --- | --- | --- |
| Recommended free-first | **$0** | MVP and evaluation, if the Oracle account is approved |
| No Oracle account | About **US$5** (managed MySQL), plus $0 Render free with cold starts | If card verification or region availability fails |
| Comfortable demo | About **US$12** (US$5 MySQL + US$7 Render Starter), plus optional US$10/year domain | Showing it to companies without cold starts |

## Eight-week roadmap

The infrastructure risks come first: MySQL quirks, the job queue, backups and auth. Hosting problems then surface in week 2, not week 8. The roadmap assumes week 1 starts Monday 23 Nov 2026, after your review. If it starts later, every date moves by the same amount.

&#91;embedded content: MVP v1.1 roadmap · 8 weekly milestones, the PDF dependency and the demo gate\]

| Milestone | Delivers | Proven by |
| --- | --- | --- |
| M1 Schema, import, model check | Repo, Docker Compose with MySQL 8.4, Alembic schema for tender and ingestion tables, dataset profile, import CLI (dry run and commit), model registry and clean-container smoke test | M1 acceptance criteria |
| M2 Worker, backups, tender API | `jobs` table, `run-worker`, reaper, admin jobs API; tender search and detail API; `classify_tenders` job; backup and restore scripts; provision Oracle Always Free (or fallback) and R2 | M2 criteria; first production backup restored in CI |
| M3 Auth, companies, storage | Registration, verification, login, refresh rotation, CSRF, lockout; company profile, financials, credentials, proof uploads; storage interface (local + R2) | M3 criteria; isolation suite |
| M4 Discovery + onboarding UI | React app shell, sign-in flows, onboarding wizard, tender search and detail, dashboard | Manual test script; Playwright happy paths |
| M5 PDF versions, text + OCR | Admin upload and replace with versions; text and OCR jobs; page viewer with confidence | All sample PDFs reach "text ready" on the laptop worker |
| M6 Extraction + review | Rule extractor for IT/Software types; quote validation; review UI; `requirement_set_status`; optional LLM behind a flag | Extraction precision and recall on hand-filled samples |
| M7 Matching + evidence UI | Engine, `match_checks`, Matches and explanation pages, recompute jobs, fixed disclaimers | M7 criteria |
| M8 Deploy, harden, evaluate | Production deploy, security headers and audit, manual restore drill, evaluation report with stated limits | Public demo URL; restore drill log |

If the schedule slips, cut in this order: the optional LLM extractor, the proof-review screen, then the dark theme. Never cut the evidence trail, the import validation, backups or company isolation.

## Milestone acceptance criteria

Every item you listed is assigned to the milestone that must prove it, with an automated test wherever possible. All tests run in CI against a real MySQL 8.4 service container, never against SQLite or mocks.

**Milestone 1: foundation, MySQL schema, import, model verification**

- [ ] A fresh clone runs `docker compose up`, applies migrations and passes the test suite on a clean machine, following only the README.
- [ ] Alembic migrations upgrade an empty MySQL 8.4 database to head, and downgrade one step, without errors. The schema matches the models (autogenerate shows no differences).
- [ ] Source CSVs' SHA-256 values are identical before and after import, and files are opened read-only.
- [ ] Every stored tender ID equals its raw source value byte for byte. ID edge-case fixtures behave as specified (leading zeros kept, whitespace rejected, no float conversion).
- [ ] No duplicate tenders: the database refuses a duplicate `(source_system, egp_tender_id)`, and repeated rows in the source map to one tender.
- [ ] Title variants preserved: every distinct raw title in the source exists exactly once per tender, unmodified; conflicting IDs are flagged `needs_review`.
- [ ] Import counts are computed from the files and compared with the dataset profile; a fixture with an altered row makes the import stop with a clear discrepancy report. No expected count appears in application code.
- [ ] Re-running an identical import reports 0 inserted, 0 updated, 0 new variants, 0 revisions.
- [ ] A changed fixture record creates a `tender_revisions` row and keeps the old value.
- [ ] Every tender links to at least one staging row, and every staging row is either linked or rejected with a reason.
- [ ] Foreign keys and unique constraints are enforced: tests attempt orphan inserts and duplicate keys and expect MySQL errors.
- [ ] The model file checksum and dependency pins check passes; the model loads under scikit-learn 1.6.1 in a clean container with no version warning; the 8 smoke titles return their recorded domains.

**Milestone 2: jobs, worker, backups, tender API**

- [ ] Two workers started against 50 queued jobs process each job exactly once (test asserts no job runs twice).
- [ ] A worker killed mid-job: its lease expires, the job is re-queued and completes once; the stale worker's late write is rejected by the lease token.
- [ ] Jobs exceeding max attempts move to `dead` and appear in the admin jobs API.
- [ ] A backup is produced, encrypted, checksummed and uploaded. The restore workflow restores it into a clean MySQL 8.4 database, and `verify-db` passes.

**Milestone 3: auth, companies, storage**

- [ ] No plaintext password in the database or logs (test scans both); hashes are Argon2id.
- [ ] Refresh rotation works; reusing an old refresh token revokes the session family.
- [ ] Company A's user gets 404 for every private endpoint of company B, including file downloads and signed-URL requests.
- [ ] Signed URLs expire after the configured time; storage objects are not publicly reachable.

**Milestone 7: matching**

- [ ] Recorded values and verified evidence are visibly distinguished: every check in the API and UI carries `company_evidence`, and self-reported results show the fixed wording.
- [ ] Missing information never becomes Fail: property-style tests remove each company field in turn and assert the outcome is `missing`, never `fail`.
- [ ] Every Not Eligible result includes the failed requirement, required value, recorded value, comparison, quote and page, and evidence-quality label. The test fails if any field is empty.
- [ ] Relevant appears only when the requirement set is `review_complete` and domain fit is established.

## Risks, assumptions and dependencies

**Decisions needed from you before implementation**

- [ ] **Hosting:** may I plan on an Oracle Cloud Always Free account (card verification needed, $0 if approved)? Or do you prefer the about US$5/month managed MySQL fallback from the start?
- [ ] **Same-site API:** a Cloudflare Pages Function proxy ($0, recommended), or a custom domain with `app.`/`api.` subdomains (about US$10/year)?
- [ ] **Unverified outcome:** confirm my reading. Unverified means the *tender requirement* is not yet admin-verified or its mandatory flag is unknown. Company-side proof status is shown as a separate evidence-quality tag rather than turning a check into Unverified. This is what lets self-reported values produce a preliminary Fail, as you decided.
- [ ] **Email:** is a free transactional-email account acceptable? If not, new accounts need admin approval instead of email verification.
- [ ] **Repository:** public (unlimited CI minutes; data and secrets git-ignored either way) or private?
- [ ] **Start date:** the roadmap assumes week 1 starts Monday 23 Nov 2026, after your review.

**Risks**

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Oracle account not approved, Arm capacity unavailable, or free allowance reduced again | Medium | No $0 MySQL | US$5/month fallback is designed in; everything is portable Docker plus standard dumps |
| Always Free VM reclaimed as idle | Medium | API offline until redeployed | No data lives on the VM; a scripted redeploy in under 1 hour; artificial load is not used to dodge the policy |
| HeatWave runs a MySQL version newer than 8.4 | Medium | Subtle behaviour differences | CI on 8.4 and a smoke suite on the host version at setup; no deprecated syntax |
| No arm64 wheels for the pinned ML stack | Low–medium | Model can't load on the Arm VM | Checked in M1; fallback to an amd64 VM shape |
| Laptop worker offline | High | Document jobs wait | Admin dashboard shows queue age; worker on the VM later |
| Rule extraction misses requirements on varied PDF layouts | High | Most tenders stay Possibly Relevant | Measure on samples; admins can add requirements by hand; optional LLM |
| Self-reported company values are wrong or out of date | Medium | Misleading preliminary Not Eligible | Evidence-quality labels, "last updated" dates, proof uploads, fixed disclaimer |
| Timezone of source dates turns out not to be Bangladesh time | Low–medium | Wrong open/closed status near deadlines | Times shown "as listed"; near-deadline warning; UTC filled only after confirmation |
| One developer, 8 weeks, a larger scope than v1 (auth, jobs, backups) | High | Slippage | Strict MVP list; cut order: LLM extractor → proof-review screen → dark theme |
| e-GP terms restrict automated collection | Unknown | No automatic updates | Manual upload and CSV import only |

**Unresolved assumptions** (not applied silently)

- Source timestamps are Bangladesh local time. This is unconfirmed and investigated before any UTC conversion.
- Bangladesh standard tender documents put qualification criteria in a predictable section. Not assumed; confirmed on your sample PDFs.
- Free-tier limits quoted here are as published or reported in November 2026, and can change.

**External dependencies (outstanding)**

| Item | Needed by | Status |
| --- | --- | --- |
| 20–30 real IT Services / Software tender PDFs | M5 (week 5) | Not received |
| Original training notebook and preprocessing code | Before any retraining (not MVP) | Not in handover |
| e-GP collection script, or a description of how rows were collected | Before adding new data | Not in handover |
| Evidence for source timezone semantics | Before UTC conversion | To investigate |
| e-GP terms on automated access | Before any automated download | Unknown |
| 270 manual-review rows | Before any accuracy claims | **All still Pending, none verified**; not used as ground truth |

The dataset is a partial, category-driven e-GP sample with generic search-page URLs, not proof of national coverage. Manual PDF upload stays the only document path until documents and collection permissions are confirmed.

## Changes compared with MVP v1

| Area | MVP v1 | MVP v1.1 | Why |
| --- | --- | --- | --- |
| Database | PostgreSQL (Supabase) | MySQL 8 (8.4 LTS target), InnoDB, `utf8mb4` | Your decision |
| Postgres features | JSONB, partial unique indexes, `ON CONFLICT` | MySQL `JSON`, generated-column unique keys, `INSERT … ON DUPLICATE KEY UPDATE`, `CHECK` constraints | MySQL equivalents |
| Auth | Supabase Auth | FastAPI-managed: Argon2id, JWT access cookie, rotating hashed refresh tokens, CSRF, email verification, CLI-only admin | No Supabase; your preferred direction |
| File storage | Supabase Storage | Storage interface: local private (dev), Cloudflare R2 (prod), 5-minute signed URLs | Independent and portable |
| Hosting | Render + Supabase + Cloudflare Pages | Oracle Always Free (HeatWave + Arm VM) + Cloudflare Pages + R2; US$5/month fallback | Free MySQL options re-evaluated |
| Worker | Thread inside the API container | Separate `run-worker` process; leases, heartbeats, fencing tokens, backoff, dead letters; laptop first | API stays light; OCR is heavy |
| Backups | Nightly GitHub Actions dump only | Host backup + nightly encrypted dump to separate storage, 7/4/6 retention, checksums, alerts, runbook, monthly automated restore test; RPO 24 h, RTO 4 h | A dump alone was insufficient |
| Tender ID | `BIGINT` | `VARCHAR(32)`, binary NO PAD collation, exact preservation, reject instead of trim, tested on real IDs | Avoids silent conversion |
| Import counts | Expected counts in acceptance criteria | Computed from files, compared with a versioned dataset profile, stop on integrity discrepancies | Counts are observations, not constants |
| Canonical title | Longest variant auto-picked | Provisional (most frequent, then earliest), clearly labelled; review and source verification are separate recorded steps | Length is not evidence |
| Dates | Assumed Bangladesh time (UTC+6) | Raw string + "as listed" time; UTC only after the source semantics are confirmed, via the `Asia/Dhaka` zone | Assumption unverified |
| Matching | Self-reported values could not produce Fail (open question) | Self-reported values can produce a **preliminary** Not Eligible with explicit evidence-quality labels; outcomes Pass / Fail / Missing / Unverified | Your decision |
| Requirement completeness | Admin flag mentioned | `requirement_set_status` with four states; only `review_complete` allows Relevant | Your requirement A |
| Documents | Single document per upload | Versioned documents with replacement links; superseded evidence kept | Your requirement C |
| Financials and credentials | Basic fields | Fiscal year, currency, data status, proof file, proof verification status; expiry-aware credential checks | Your requirements D and E |
| Integrity | Constraints listed briefly | Full PK, FK, unique, index, delete (`RESTRICT` by default) and retention policy | Your requirement F |
| PDF libraries | pdfplumber + pypdfium2 | Same default; PyMuPDF AGPL implications explained as an option | Licensing clarity |
| ML security | Allowlisted loader | Provenance-based trust boundary; allowlist is a secondary measure; dependency pins incl. numpy, scipy, joblib; clean-container smoke test | Allowlist isn't a guarantee |
| UI language | English (assumed) | English confirmed; i18n keys | Your decision |
| Roadmap | Jobs, backups, auth implicit | M2 adds the worker, queue and backup/restore; M3 adds auth and storage | Larger, safer scope |

**Sources** (checked 15 Nov 2026)

- [Oracle — MySQL HeatWave free](https://www.oracle.com/mysql/free/)
- [Oracle — Creating an Always Free DB system](https://docs.oracle.com/en-us/iaas/mysql-database/doc/creating-always-free-db-system.html)
- [Oracle — Always Free resources (idle reclamation)](https://docs.oracle.com/en-us/iaas/Content/FreeTier/resourceref.htm)
- [Oracle — Choose the right MySQL architecture on OCI](https://docs.oracle.com/en/solutions/choose-mysql-architecture)
- [Aiven — MySQL free tier migration options](https://aiven.io/docs/products/mysql/howto/mysql-free-tier-migration-options)
- [Aiven — Free MySQL database](https://aiven.io/free-mysql-database)
- [PingCAP — TiDB Cloud pricing](https://www.pingcap.com/products/tidbcloud/pricing/)
- [PingCAP — TiDB pessimistic transactions](https://docs.pingcap.com/tidb/v4.0/pessimistic-transaction)
- [CloudInsight — 2026 free cloud database list](https://cloudinsight.cc/en/blog/free-cloud-database)
- [Cloudflare — R2 pricing](https://developers.cloudflare.com/r2/pricing/)
- [Cloudflare Pages plans](https://pages.cloudflare.com/)
- [Cloudflare Pages free tier analysis (temps.sh)](https://temps.sh/blog/cloudflare-pages-free-tier-limits-2026)
- [Render — Deploy for free](https://render.com/docs/free)
- TenderIQ handover archive (read-only inspection on 14–15 Nov 2026) and the Existing Project Audit Report
