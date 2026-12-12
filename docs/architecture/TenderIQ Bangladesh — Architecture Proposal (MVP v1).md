# TenderIQ Bangladesh — Architecture Proposal (MVP v1)

Nov 14, 2026 · @MD AFFHAN ANWAR BHUIYAN

## Recommendation

Build TenderIQ as **one Python backend (FastAPI) plus one React web app, on one PostgreSQL database**. Host it entirely on free tiers: Supabase for the database, sign-in and file storage; Render for the API; Cloudflare Pages for the website. Every paid service is optional, and each piece can move to a paid host later without rewriting code.

| Layer | Choice | One-line reason |
| --- | --- | --- |
| Frontend | React + TypeScript + Vite, Tailwind CSS, TanStack Query | Static site, free to host, the most widely documented UI stack |
| Backend | Python 3.13, FastAPI, SQLAlchemy 2 + Alembic, Pydantic | Same language as the model and PDF tools; automatic API docs |
| Database | PostgreSQL (Supabase Free) | Real constraints for duplicate-proof IDs; full-text search built in |
| Authentication | Supabase Auth (email + password, email verification) | Free; the backend only verifies its tokens |
| ML serving | In-process scikit-learn **1.6.1**, loaded once with checksum check | Model is under 2 MB and needs milliseconds per batch |
| PDF processing | pdfplumber + pypdfium2; Tesseract OCR (English + Bangla) for scanned pages | Works with no LLM; permissive licences |
| Background jobs | Postgres `jobs` table + one worker loop | No Redis or paid queue needed |
| LLM (optional) | Provider-neutral adapter, **off by default** | Extraction works without it; output is always "unverified" until reviewed |
| File storage | Supabase Storage (private bucket) | 1 GB free; S3-style API, easy to move |
| Deployment | Docker image on Render Free; static site on Cloudflare Pages; GitHub Actions CI | $0, deploy on push |

The design follows your seven decisions:

- The three-label matching rules.
- Discovery and classification across all 10 domains, with matching and document work first for IT Services and Software.
- $0 hosting for one developer.
- LLM support as an optional component.
- scikit-learn pinned at 1.6.1.
- Manual PDF upload.
- Every title variant preserved.

## Technology choices

Each pick favours what one developer can build, debug and explain in 8 weeks, over what a large team would choose.

| Layer | Pick | Alternatives considered | Why this pick |
| --- | --- | --- | --- |
| Frontend | React + Vite (TypeScript) | Next.js; Streamlit (original proposal); Laravel Blade | A static build needs no server, so free hosting has no limits on it. Streamlit cannot do multi-company accounts and role-based pages well. Next.js adds server rendering this app doesn't need. |
| UI kit | Tailwind CSS + shadcn/ui components | Material UI, Bootstrap | You copy in only the components you use; clean, accessible defaults |
| Data fetching | TanStack Query + generated API client from FastAPI's OpenAPI | Hand-written fetch calls | Caching, loading and error states for free; the frontend's types match the backend |
| Backend | FastAPI | Django, Laravel (PHP) | The model, PDF and OCR libraries are Python, so one language avoids a second service. Automatic `/docs` page helps your report and testing. |
| ORM / migrations | SQLAlchemy 2 + Alembic | Django ORM, raw SQL | Versioned schema changes; works with any Postgres host |
| Database | PostgreSQL 15+ | SQLite, MySQL | `PRIMARY KEY` / `ON CONFLICT` upserts, JSONB for evidence, built-in full-text search, row locking for the job queue |
| Auth | Supabase Auth | Own JWT with fastapi-users; Firebase Auth | No password storage in your code; free 50,000 monthly users. The backend verifies the token and enforces company roles itself, so auth can be swapped later. |
| Jobs | Postgres `jobs` table + worker loop | Celery + Redis, RQ | Zero extra services; enough for tens of documents a day |
| PDF text | pdfplumber (MIT) + pypdfium2 (Apache/BSD) | PyMuPDF | PyMuPDF is faster but AGPL-licensed, which can force you to open-source the whole app if it's ever commercial |
| OCR | Tesseract 5 with `eng` + `ben` language data | Cloud OCR APIs | Free, offline, and keeps documents private. It is slow on 0.1 CPU, so it can also run on your laptop (see Deployment). |
| LLM | Adapter: Gemini, OpenAI, Anthropic or local Ollama | Hard-wiring one vendor | Optional and swappable; rules-based extraction is the default |
| Storage | Supabase Storage | Cloudflare R2 (10 GB free), local disk | Same account as DB and auth. Render's disk is wiped on every restart, so local storage is not an option. |
| Hosting | Render (API), Cloudflare Pages (web) | Hugging Face Spaces, Koyeb, Vercel | Render runs any Docker image free. Cloudflare Pages gives unlimited static bandwidth. |
| Testing | pytest, Vitest, Playwright (a few end-to-end flows) | — | Covers import, matching rules and the main user journeys |

## System architecture

The browser talks only to the FastAPI backend. The backend alone reads the database and storage, runs the model and schedules document jobs. This keeps every permission check in one place.

Mermaid source, for your report or README:

```mermaid
flowchart LR
  subgraph Client
    U[Company user / Admin<br/>Browser]
  end
  subgraph CF[Cloudflare Pages - free]
    FE[React + Vite SPA]
  end
  subgraph RD[Render - free Docker web service]
    API[FastAPI API /api/v1]
    ML[Domain classifier<br/>sklearn 1.6.1, loaded once]
    MT[Matching engine]
    WK[Job worker<br/>text, OCR, extraction]
  end
  subgraph SB[Supabase - free]
    AUTH[Supabase Auth]
    DB[(PostgreSQL)]
    ST[(Storage<br/>private PDFs)]
  end
  LLM[[Optional LLM API<br/>off by default]]
  LAP[Developer laptop<br/>import CLI, batch OCR]
  SRC[/e-GP handover CSVs<br/>checksummed/]

  U --> FE
  FE -- sign in --> AUTH
  FE -- JWT + REST --> API
  API -- verify JWT --> AUTH
  API --> DB
  API --> ST
  API --> ML
  API --> MT
  WK --> DB
  WK --> ST
  WK -. only if enabled .-> LLM
  SRC --> LAP
  LAP -- validated upsert --> DB
  LAP -. heavy OCR jobs .-> DB
```

## Database

The schema has four groups: **tenders** (imported and preserved), **companies** (entered by users), **documents and requirements** (evidence), and **matching**. Every value that drives an eligibility decision points back to its evidence, whether a page and quote in a tender PDF or a company's uploaded proof.

```mermaid
erDiagram
  IMPORT_BATCHES ||--o{ STAGING_TENDER_ROWS : loads
  TENDERS ||--o{ TENDER_TITLE_VARIANTS : "has all titles"
  STAGING_TENDER_ROWS ||--o| TENDER_TITLE_VARIANTS : "source row"
  TENDERS ||--o{ TENDER_DOMAINS : "labelled with"
  DOMAINS ||--o{ TENDER_DOMAINS : ""
  TENDERS ||--o{ TENDER_REVISIONS : "changes logged"
  TENDERS ||--o{ TENDER_DOCUMENTS : "attached PDFs"
  TENDER_DOCUMENTS ||--o{ DOCUMENT_PAGES : "text per page"
  TENDER_DOCUMENTS ||--o{ EXTRACTION_RUNS : "processed by"
  EXTRACTION_RUNS ||--o{ TENDER_REQUIREMENTS : produces
  TENDERS ||--o{ TENDER_REQUIREMENTS : "requires"
  USERS ||--o{ COMPANY_MEMBERS : "belongs to"
  COMPANIES ||--o{ COMPANY_MEMBERS : ""
  COMPANIES ||--o{ COMPANY_DOMAINS : "works in"
  DOMAINS ||--o{ COMPANY_DOMAINS : ""
  COMPANIES ||--o{ COMPANY_PROJECTS : "past contracts"
  COMPANIES ||--o{ COMPANY_FINANCIALS : "per fiscal year"
  COMPANIES ||--o{ COMPANY_CREDENTIALS : "licences, certs"
  COMPANIES ||--o{ COMPANY_FILES : "proof uploads"
  COMPANIES ||--o{ MATCH_RESULTS : ""
  TENDERS ||--o{ MATCH_RESULTS : ""
  MATCH_RESULTS ||--o{ MATCH_CHECKS : "one per requirement"
  TENDER_REQUIREMENTS ||--o{ MATCH_CHECKS : ""
  ML_MODELS ||--o{ TENDER_DOMAINS : "predicted by"

  TENDERS {
    bigint tender_id PK "e-GP ID"
    text canonical_title
    text canonical_title_status "auto | reviewed | verified_on_portal"
    text organization
    text method_scope "NCT | ICT"
    text method_code "OTM | OSTETM | QCBS | IC | SFB"
    text method_raw
    timestamptz published_at
    timestamptz closing_at
    timestamptz first_seen_at
    timestamptz last_seen_at
  }
  TENDER_REQUIREMENTS {
    uuid id PK
    bigint tender_id FK
    text req_type "experience_years, turnover, ..."
    text operator ">=, <=, =, has"
    numeric value_num
    text value_text
    text unit "BDT, years, count"
    bool is_mandatory
    text evidence_quote
    int page_no
    text method "rule | llm | manual"
    text verification "unverified | verified | rejected"
  }
  MATCH_RESULTS {
    uuid id PK
    uuid company_id FK
    bigint tender_id FK
    text label "relevant | possibly_relevant | not_eligible"
    jsonb explanation
    text engine_version
    timestamptz computed_at
  }
```

| Entity | Holds | Key rule |
| --- | --- | --- |
| `import_batches` | One row per imported file: name, SHA-256, counts inserted / updated / flagged | An import is re-runnable; the same file twice changes nothing |
| `staging_tender_rows` | All 11,117 rows exactly as delivered, plus batch and row number | Never edited; the permanent trace to source |
| `tenders` | One row per `tender_id` (10,583), with cleaned dates and normalised method | `tender_id` is the primary key, so duplicates are impossible |
| `tender_title_variants` | Every distinct title seen for a tender, with its source row | Variants are never deleted; exactly one is marked canonical |
| `tender_revisions` | Old values when a later import changes a tender | Amendments are kept, not overwritten |
| `domains` | The 10 domains, in `domain_labels.json` order with their model index | Seeded once; the model index is fixed |
| `tender_domains` | (tender, domain, procurement type, source, score, model version) | Unique per source; sources are `egp_category`, `model_v1`, `admin` |
| `ml_models` | Version, file SHA-256, scikit-learn version, label order, metrics | The service refuses to start on a mismatch |
| `tender_documents` | Uploaded PDF: storage key, SHA-256, pages, uploader, status | The same file is never stored twice for one tender |
| `document_pages` | Text per page and how it was obtained (text layer or OCR, with OCR confidence) | Lets reviewers jump to the page |
| `extraction_runs` | Which extractor ran (rules v1, or LLM provider/model/prompt version) and when | Every requirement records how it was found |
| `tender_requirements` | One structured requirement with quote, page, mandatory flag and verification status | Only `verified` rows can produce Not Eligible |
| `users`, `company_members` | Supabase user ID mirrored; membership with role (owner, member) | A user acts only within their companies |
| `companies` | Name, type, district, year established, profile completeness | Sensitive fields are visible only to members |
| `company_domains` | Domains the company works in (self-selected; model suggestions shown separately) | Drives domain fit |
| `company_projects` | Past contracts: client, domain, value (BDT), dates, completed?, proof file | Feeds experience and similar-contract checks |
| `company_financials` | Per fiscal year: turnover, liquid assets, credit line (BDT), proof file | Feeds financial checks |
| `company_credentials` | Trade licence, TIN, VAT/BIN, ISO and other certificates, with expiry and proof | Expired means fail only if the expiry date is recorded |
| `company_files` | Proof uploads in a private bucket | Never shared with other companies or sent to an LLM |
| `match_results`, `match_checks` | Overall label per company × tender, plus one check per requirement with outcome and reason | Stores engine version so results can be explained later |
| `jobs` | Queued background work: type, payload, status, attempts, error | Picked with `FOR UPDATE SKIP LOCKED` |
| `audit_log` | Who changed what, when: verification, canonical title, imports | Required for evidence-based decisions |

Size check: 11,117 staged rows plus tenders, variants and links come to well under 50 MB with indexes. This leaves room in Supabase's 500 MB free database. PDFs live in Storage, not the database.

## Backend

The backend is a **modular monolith**: one deployable FastAPI app, split into modules that each own their tables. Each module has the same four files: `router.py` (HTTP), `schemas.py` (request/response shapes), `service.py` (rules) and `repository.py` (database). Routers never contain business rules, so the matching engine and importer can be tested without HTTP.

| Module | Responsibility |
| --- | --- |
| `core` | Settings, database session, JWT verification, role checks, logging, error format |
| `ingestion` | CSV import CLI: checksum, staging, validation gate, upsert, title variants, revisions |
| `tenders` | Search, filters, detail, title variants, canonical-title review |
| `ml` | Model registry, checksum-verified loading, prediction, bulk tagging |
| `companies` | Profile, members, domains, projects, financials, credentials, proof files |
| `documents` | PDF upload, storage, page text, OCR status |
| `extraction` | Rule extractor (default), optional LLM extractor, requirement review |
| `matching` | Requirement checks, three-label decision, explanations, recompute triggers |
| `admin` | Import history, review queues, job monitor, model info |
| `jobs` | Queue table, worker loop, retries |
| `audit` | Append-only change log |

API v1, all under `/api/v1`. Role: **P** public, **U** any signed-in user, **M** member of that company, **A** platform admin.

| Method & path | Role | Purpose |
| --- | --- | --- |
| `GET /health` | P | Liveness, model loaded, DB reachable |
| `GET /me` | U | Current user and their companies |
| `POST /companies` | U | Create company; creator becomes owner |
| `GET/PATCH /companies/{id}` | M | Read or update profile |
| `GET/POST/PATCH/DELETE /companies/{id}/projects` | M | Past contracts |
| `…/financials`, `…/credentials`, `…/domains` | M | Same pattern for each profile section |
| `POST /companies/{id}/files` | M | Upload a proof document (private) |
| `POST /companies/{id}/members` | M (owner) | Invite a member |
| `GET /tenders` | U | Search: `q`, `domain`, `method`, `organization`, `status=open/closed`, `closing_before`, paging |
| `GET /tenders/{tender_id}` | U | Detail with domains (by source), documents, verified requirements |
| `GET /tenders/{tender_id}/titles` | U | All recorded title variants |
| `POST /tenders/{tender_id}/documents` | A (MVP) | Upload a PDF and attach it to the tender ID |
| `GET /documents/{id}` | A | Processing status, pages, OCR info |
| `POST /documents/{id}/extract` | A | Queue extraction (`method=rules` or `llm`, if enabled) |
| `GET /tenders/{tender_id}/requirements` | U | Requirements; non-admins see verified ones, plus a count of pending ones |
| `PATCH /requirements/{id}` | A | Edit, verify or reject, with a reviewer note |
| `GET /companies/{id}/matches` | M | Match list, filterable by label, domain or closing date |
| `GET /companies/{id}/matches/{tender_id}` | M | Full explanation: every check, evidence and missing item |
| `POST /companies/{id}/matches/recompute` | M | Queue a re-run after a profile change |
| `POST /ml/domain/predict` | U | Predict domains for up to 500 titles or a business description |
| `GET /admin/imports`, `GET /admin/jobs` | A | Import batches and job queue |
| `GET /admin/review/titles`, `POST /admin/review/titles/{tender_id}` | A | Canonical-title review queue and decision |
| `GET /admin/review/requirements` | A | Unverified requirements queue |
| `GET /admin/models` | A | Loaded model version, checksum, label order, metrics |

Conventions:

- Errors use one JSON shape with a code.
- Lists are paginated, at most 100 per page.
- Writes that touch evidence record an `audit_log` entry.
- The OpenAPI schema is exported in CI to generate the frontend client.
- In the MVP only admins upload tender PDFs. Company upload is a later feature, once there is a review step to catch wrong attachments.

## Frontend

The frontend is a single-page React app with three areas: public, company workspace and admin. Routes are guarded by role, and every label in the UI says where its information came from.

| Area | Page (route) | What it shows | MVP? |
| --- | --- | --- | --- |
| Public | Landing (`/`) | What TenderIQ does; data limitations stated | Yes |
| Public | Sign up / Sign in (`/auth`) | Supabase Auth forms, email verification | Yes |
| Company | Onboarding wizard (`/onboarding`) | 5 steps: company, domains, projects, financials, credentials; can save and resume | Yes |
| Company | Dashboard (`/app`) | Counts by label, open tenders closing in 7 days, profile completeness, missing data that blocks matches | Yes |
| Company | Tender search (`/app/tenders`) | Full-text search with filters for domain, method, organisation, open/closed and closing date | Yes |
| Company | Tender detail (`/app/tenders/:id`) | Metadata, all title variants, domains with source badges, documents, verified requirements with quotes, my match | Yes |
| Company | Matches (`/app/matches`) | Tabs for Relevant, Possibly Relevant and Not Eligible; sort by closing date | Yes |
| Company | Match explanation (`/app/matches/:tenderId`) | Requirement checklist: pass, fail or unknown, with evidence and what to add | Yes |
| Company | Profile sections (`/app/company/*`) | Edit projects, financials, credentials, domains, proof files | Yes |
| Company | Members (`/app/company/members`) | Invite and remove members | Later |
| Admin | Imports (`/admin/imports`) | Batch history, counts, flagged rows | Yes |
| Admin | Title review (`/admin/titles`) | Conflicting variants side by side, with similarity, e-GP search shortcut and decision | Yes |
| Admin | Documents (`/admin/documents`) | Upload a PDF to a tender ID, processing status, page viewer | Yes |
| Admin | Requirement review (`/admin/requirements`) | Extracted value beside its page and quote; verify, edit or reject | Yes |
| Admin | Model info (`/admin/model`) | Version, checksum, metrics, with the caveat that labels are category-derived | Yes |

Shared components: `AppShell`, `ProtectedRoute(role)`, `DataTable`, `FilterBar`, `TenderCard`, `DomainBadge(source)`, `MatchLabelBadge`, `RequirementChecklist`, `EvidenceQuote(page, text)`, `FileUploader`, `StatusPill`, `EmptyState`, `ConfirmDialog`.

Wording rules in the UI:

- "Portal category" for e-GP labels.
- "AI-suggested domain" for model output.
- "Unverified" on any extracted requirement until an admin verifies it.
- "Based on a partial e-GP sample" on the search page.

The UI is in English for the MVP. Text uses i18n keys so Bangla can be added later.

## ML integration

The existing model is served exactly as delivered: the same file, the same scikit-learn 1.6.1, never re-saved. My compatibility test loaded it on 1.9.1 and it predicted correctly, but with a version warning. That is not enough to justify an upgrade, so the pin stands.

- **Environment:** a `requirements.lock` pins `scikit-learn==1.6.1` with numpy and scipy versions it supports. The ML code imports only what prediction needs, with no pandas at runtime.
- **Registry folder:** `ml/models/domain_v1/` holds the original `.pkl`, `domain_labels.json`, `final_metrics.json`, `release_manifest.json` and a new `model.yaml` (SHA-256, sklearn version, label order). The original files are copied byte for byte, never edited.
- **Startup checks:** the app fails fast unless all of these hold:
  - the file SHA-256 equals `88b8e60f…`;
  - `sklearn.__version__ == 1.6.1`;
  - there are 10 labels;
  - the loaded classifier has 10 estimators;
  - a fixed set of 8 smoke-test titles returns the expected domains.
- **Safe loading:** the allowlisted unpickler only lets `sklearn`, `numpy`, `scipy` and `joblib` classes through. Models are never loaded from uploads or URLs.
- **Prediction output:** domain list, per-domain margin score, `model_version`, and `low_confidence = true` when no score is above 0. About 0.5% of titles fall in that case; they return the top-scoring domain flagged as low confidence.
- **Scores, not percentages:** LinearSVC has no probabilities, so the UI shows High / Medium / Low bands from the margin. A calibrated percentage is a future option.
- **Where predictions are used:**
  1. Bulk-tag all 10,583 tenders once after import (`source = model_v1`).
  2. Tag each new tender on import.
  3. Suggest domains from a company's business description during onboarding; the user confirms.
- **Never overwrites e-GP labels.** Discovery filters can use portal categories, model suggestions or both. Matching uses portal category OR an admin-confirmed domain by default, and model-only domains add "Possibly Relevant" at most.
- **Future retraining** happens only with verified labels and the recovered training code. It would produce `domain_v2` alongside v1, compared on the same verified test set before switching.

## PDF intelligence workflow

A PDF becomes evidence in five stages, and only a human-verified requirement can count against a company. The LLM step is a side branch: when it is off, the rule path still produces the same kind of output.

```mermaid
flowchart TD
  A[Admin uploads PDF<br/>and enters tender ID] --> B{Tender ID exists?<br/>PDF valid, under 20 MB?}
  B -- no --> X[Reject with reason]
  B -- yes --> C[Store in private bucket<br/>key = tender_id / sha256]
  C --> D[Job: extract text per page<br/>pdfplumber]
  D --> E{Page has a text layer?}
  E -- no --> F[OCR with Tesseract eng+ben<br/>record confidence]
  E -- yes --> G[Page text saved]
  F --> G
  G --> H[Locate qualification sections<br/>headings + keywords]
  H --> I[Rule extractor v1<br/>patterns for amounts, years, certificates]
  H -. optional, if enabled .-> J[LLM extractor<br/>JSON schema + quote + page]
  I --> K[Validate each value<br/>quote found on page, units, ranges]
  J --> K
  K -- fails --> L[Discard, log reason]
  K -- passes --> M[Requirement saved<br/>status = unverified]
  M --> N{Admin review}
  N -- verify / edit --> O[status = verified]
  N -- reject --> P[status = rejected]
  O --> Q[Matching engine re-runs<br/>for affected companies]
```

Requirement types for the IT Services / Software MVP:

| Type | Example of what is captured | Compared against |
| --- | --- | --- |
| `general_experience_years` | Minimum years in business | `companies.year_established` |
| `similar_contracts` | Count and minimum value of similar completed contracts in the last N years | `company_projects` in a matching domain |
| `avg_annual_turnover` | Minimum average turnover over N years, in BDT | `company_financials` |
| `liquid_assets` | Minimum liquid assets or credit line, in BDT | `company_financials` |
| `licence_or_registration` | Trade licence, TIN, VAT/BIN | `company_credentials` |
| `certification` | ISO 9001 / 27001, vendor partnership, manufacturer authorisation | `company_credentials` |
| `key_personnel` | Required roles or qualifications | Later (not in the MVP profile) |
| `tender_security` | Bid security amount | Shown for information; not an eligibility check |

Validation before a requirement is saved:

- The quote must appear in that page's text.
- Amounts are parsed with Bangladeshi units (lakh, crore, Tk, BDT) into a whole BDT number.
- Years must be 0–50.
- Each requirement is marked mandatory or not. If unclear, it is saved as mandatory = unknown, which never produces Not Eligible.

The real Bangladesh standard tender document layout must be confirmed on your first sample PDFs before the patterns are finalised. Section names and form numbers are not assumed here.

## Matching engine

The engine follows your rules literally. **Not Eligible** needs a demonstrated failure. **Relevant** needs everything mandatory to be known and passing. Every other case is **Possibly Relevant**. Missing information can never cause a failure.

**Step 1 — Candidates.** For a company, consider tenders that are open (closing time in the future) and share at least one domain with the company. Domain sources:

- e-GP portal category or admin-confirmed: domain fit is **established**.
- Model suggestion only: domain fit is **suggested**.
- Tenders with no domain overlap at all get no label and are not shown in Matches; they remain findable in search.

**Step 2 — Check each requirement.** Every requirement linked to the tender gets one outcome.

| Outcome | When | Example explanation |
| --- | --- | --- |
| `pass` | Requirement is **verified** and the company's recorded value meets it | "Average turnover BDT 2.4 crore ≥ required BDT 1.5 crore (FY2023-24 to FY2025-26)" |
| `fail` | Requirement is **verified**, **mandatory = yes**, and the company's recorded value for the exact period/type does not meet it | "Liquid assets BDT 20 lakh < required BDT 50 lakh (p. 14)" |
| `unknown` | Requirement unverified or rejected; mandatory flag unclear; or company value missing, outside the required period, or expired without a recorded renewal | "Add turnover for FY2024-25 to evaluate" |

**Step 3 — Decide the label.**

```mermaid
flowchart TD
  S[Candidate tender for a company] --> F{Any mandatory check = fail?}
  F -- yes --> NE[Not Eligible<br/>show failed check and its evidence]
  F -- no --> D{Domain fit established?<br/>portal or admin domain}
  D -- no, model only --> PR[Possibly Relevant]
  D -- yes --> R{Requirement set reviewed as complete<br/>AND every mandatory check = pass?}
  R -- yes --> RL[Relevant]
  R -- no --> PR
```

Why "requirement set reviewed as complete": a tender with no processed PDF has zero requirements. Without this flag it would pass "all requirements" by default and wrongly show as Relevant. An admin sets the flag after reviewing a tender's documents, so most tenders stay Possibly Relevant until their PDF is processed. That is the honest result.

**Step 4 — Store and explain.** Save the label, every check, the engine version and a list of "what would change this result". For example, "Upload ISO 27001 certificate" or "Admin has not yet verified 3 requirements".

Recompute is queued when a company profile changes, a requirement is verified or edited, a tender's requirement set is marked complete, or a new tender is imported. Matching is plain Python over at most a few thousand candidates per company, so it runs in seconds.

Domain priority: matching checks are built and tested for IT Services and Software first. The same engine runs for the other 8 domains, so their tenders show Possibly Relevant until their requirement types are covered.

## Canonical titles

Every title ever seen is kept in `tender_title_variants` with its source row. The tender displays one **canonical** title, chosen automatically at first and then confirmed by a person. Nothing is deleted or overwritten. Only the `is_canonical` pointer moves, and each move is logged.

1. **Import:** each distinct title for a tender becomes a variant. It is linked to its staging row, carries the original text, and stores a display copy that has been cleaned. The cleaning only replaces non-breaking spaces and repairs garbled characters where the fix is certain; the original text is never changed.
2. **Auto-pick:** for the 10,560 tenders with one title, that title is canonical with status `auto`. For the 23 tenders with conflicting titles, the longest variant is picked provisionally and the tender enters the review queue as `needs_review`.
3. **Review:** the admin page shows the variants side by side with their similarity score, categories and source rows. A button copies the tender ID for a manual search on e-GP. The admin picks one variant, or records "both are valid lots/amendments" with a note.
4. **Source verification:** when the admin has checked the title on e-GP, status becomes `verified_on_portal`, with date and reviewer. Otherwise it becomes `reviewed`.
5. **Later imports:** a new title for a known ID is added as a variant and logged in `tender_revisions`. It never replaces a reviewed canonical title automatically; it re-opens review instead.
6. **Search and matching:** full-text search covers all variants, so a company can find a tender by any recorded title. The model tags the canonical title, and stores scores for each variant during review.

## Authentication and security

Supabase proves who a user is. The backend decides what that user may do, on every request, from the database.

**Authentication**

- **Sign-up and sign-in:** email + password with email verification, handled by Supabase Auth. The frontend keeps the session; the backend never sees passwords.
- **Each API call:** sends a Supabase JWT. The backend verifies its signature, expiry and audience, then loads the user's memberships.
- **Platform admin:** a flag in the backend's own `users` table, set by you through a CLI command. There is no self-service admin sign-up.

**Authorisation**

- Company data is reachable only through `/companies/{id}/…`. Every handler checks membership via one shared dependency, and tests prove a member of company A gets 404 for company B.
- Supabase's own data APIs are not used by the frontend. Tables stay behind the backend, and row-level security is switched on with no public policies, as a second lock.
- Admin routes require the admin flag; imports run only from the CLI with the database URL.

**Data protection**

- Storage buckets are private. Files are served through short-lived signed URLs after a permission check.
- Company financials, credentials and proof files are never sent to an LLM and never appear in logs.
- Secrets live only in host environment variables: DB URL, Supabase keys, LLM key. Nothing secret goes in Git, and a `.env.example` documents them.
- Store identifiers like TIN or trade licence numbers only if a check needs the number itself. Otherwise store "has valid TIN: yes, expiry date" plus the proof file.

**Input and file safety**

- Every request body is validated by Pydantic.
- PDFs: limited to 20 MB, checked by magic bytes, never executed, parsed in the worker with a timeout and a page cap (e.g. 300).
- Uploads are hashed, so duplicates are refused.
- The pickle loader is allowlisted, and only the checksummed model is loaded.

**Web basics**

- HTTPS everywhere, provided by the hosts.
- CORS allows only the frontend's domain.
- Login and upload endpoints are rate-limited.
- Security headers are set.
- Dependency checks run in CI (pip-audit, npm audit).

**Integrity**

- Primary keys and unique constraints sit on every natural key.
- Imports are upserts that write revisions.
- Verification changes go to `audit_log`.
- Daily database dump by a GitHub Actions job to a private artifact, because Supabase Free has no point-in-time recovery.

## Deployment

The whole system runs at $0. The cost is a cold start of about a minute after idle periods, plus slow OCR on the free CPU. Both are acceptable for a demo and a university evaluation, but not for paying customers.

| Service | Free-tier facts that matter | Effect on TenderIQ | First paid step |
| --- | --- | --- | --- |
| Render web service (API + worker in one container) | 512 MB RAM, 0.1 CPU; spins down after 15 min without traffic and takes about a minute to wake; 750 instance hours/month; disk is wiped on restart or redeploy ([Render docs](https://render.com/docs/free)) | First request after idle is slow. Files must go to Supabase Storage. OCR of a long scanned PDF may take many minutes. | Starter, about US$7/month: 0.5 CPU, no spin-down |
| Supabase (Postgres, Auth, Storage) | 500 MB database, 1 GB file storage, 5 GB egress, 50,000 monthly users, 2 projects; paused after 7 days without activity ([Supabase pricing summary](https://www.jetadmin.io/blog/supabase-pricing-2026-guide-to-plans-limits-and-real-world-costs/)) | Plenty for 10.6k tenders and a few hundred PDFs. Must be restored by hand if idle for a week. No point-in-time backups. | Pro, US$25/month: 8 GB DB, 100 GB storage, no pause |
| Cloudflare Pages (frontend) | 500 builds/month, 1 at a time; unlimited static requests and bandwidth ([Cloudflare Pages](https://pages.cloudflare.com/)) | Easily enough; deploy on each push to `main` | Rarely needed |
| GitHub + Actions | Free for public repos; limited monthly minutes for private repos | CI tests, OpenAPI export, nightly DB dump | Only if minutes run out |

How it fits together:

- **One Docker image** holds FastAPI, the worker loop, Tesseract (`eng` + `ben`) and the pinned ML stack. The same image runs on Render, on your laptop and in CI, so "works on my machine" equals "works in production".
- **The worker runs inside the API container**, as a background thread with concurrency 1, because Render's free plan has no free background workers. For heavy OCR, run the same image on your laptop with `worker` mode against the Supabase database. Jobs are claimed with row locks, so both can run safely.
- **Bulk import** of the 11,117 rows runs from your laptop with the CLI, not over HTTP.
- **Environments:** `local` uses Docker Compose with Postgres and a fake storage folder. `production` uses Render, Supabase and Cloudflare. A second Supabase project could serve as staging if needed.
- **Keeping it alive:** the nightly backup job touches the database, which also prevents the 7-day Supabase pause. API cold starts are accepted rather than worked around.

Migration path, in order of need:

1. Render Starter (\~US$7/mo) to remove cold starts.
2. Supabase Pro (US$25/mo) for backups and no pause.
3. A separate worker service, or a small VPS, for OCR volume.

Because the backend uses plain Postgres, JWT and S3-style storage, each step is a configuration change, not a rewrite.

## Optional LLM: cost and privacy

The LLM is a second extractor behind a feature flag (`LLM_PROVIDER=none` by default). It proposes requirements in the same schema as the rule extractor. Its output enters the same validation and admin review, and it is never shown as confirmed.

**How it is used**

- Only the pages the rules flagged as qualification sections are sent, not the whole PDF.
- The prompt asks for strict JSON: type, operator, value, unit, mandatory, plus an exact quote and page number for each item.
- An item is discarded if its quote isn't found on that page.
- Each run records provider, model, prompt version, token counts and cost estimate in `extraction_runs`.

**Cost**

- **Rough estimate:** Gemini 3.1 Flash-Lite, the cheapest model in the part of Google's pricing page I checked,, costs US$0.25 per million input tokens and US$1.50 per million output tokens on the paid tier ([Gemini API pricing](https://ai.google.dev/pricing?hl=en)). Sending about 10 pages (\~8,000 tokens) and getting \~1,000 tokens back costs about US$0.0035 per tender. That works out to roughly US$0.35 per 100 tenders. This is my calculation, not a quoted price.
- **Free tier:** Google also offers a Gemini free tier with lower rate limits. Its pricing page marks free-tier content as "used to improve our products" and paid-tier content as not used.

**Privacy**

| Data | Sent to an LLM? | Reason |
| --- | --- | --- |
| Tender PDF pages | Yes, if enabled | Public procurement documents; low risk even on a free tier |
| Company profile, financials, proof files | **Never** | Commercially sensitive; matching happens in your own code |
| User emails, names | Never | Not needed |

**Provider options**

| Option | Cost | Privacy | Notes |
| --- | --- | --- | --- |
| None (default) | $0 | Best | Rules + admin review only |
| Gemini free tier | $0 | Content may be used by Google | Fine for public tender text only; rate-limited |
| Paid API (Gemini, OpenAI, Anthropic, etc.) | Pay per token, cents per hundred tenders | Not used for training on paid terms (check each provider) | Needs a billing account |
| Local model via Ollama on your laptop | $0 | Stays on your machine | Slower; quality varies; run with the laptop worker |

The extraction report compares rules-only, rules + LLM, and the hand-filled reference values for your sample PDFs. This shows whether the LLM earns its place.

## Risks and assumptions

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| Sample PDFs differ a lot in layout, so rules miss requirements | High | Many tenders stay Possibly Relevant | Start with 20–30 IT/Software PDFs; measure recall; admin can add requirements manually; LLM as a fallback |
| Scanned PDFs are slow or poor to OCR on 0.1 CPU | High | Long processing, low-quality text | Laptop worker; store OCR confidence; flag low-confidence pages for review |
| One developer, 8 weeks | Medium | Scope slips | Strict MVP list (below); matching for IT/Software only; weekly demo checkpoints |
| Free-tier pause, sleep or policy change | Medium | Demo outage | Nightly job keeps DB active; documented paid upgrade path; Docker image runs anywhere |
| Company data entered wrongly or out of date | Medium | Wrong Not Eligible | Show the company's own value in every failed check; "last updated" dates; proof uploads |
| Users read "Possibly Relevant" as "eligible" | Medium | Bad bid decisions | Plain explanations and visible "unverified" markers; disclaimer on match pages |
| Domain model errors (Hardware vs IT Services vs Software) | Medium | Wrong candidates | Portal category stays primary; model-only domains cap at Possibly Relevant |
| e-GP terms restrict automated collection | Unknown | No automatic updates | Manual upload and CSV import only until terms are confirmed |
| scikit-learn 1.6.1 unavailable for a future Python | Low (this term) | Model can't load | Pin Python 3.13 in Docker; retrain path documented for later |

**Assumptions to confirm**

1. Dataset timestamps are Bangladesh time (UTC+6).
2. A company's own recorded value counts as reliable enough to show a failed check, with the value and its date displayed. If you want proof uploads before any failure, the rule tightens to "fail needs proof".
3. Tenders with no domain overlap are left out of Matches rather than labelled.
4. Only admins attach PDFs in the MVP.
5. Amounts are stored as whole BDT.
6. The UI is English-only for the MVP.

**MVP vs future**

| MVP (8 weeks) | Future |
| --- | --- |
| Import, tender search for all 10 domains, model tagging | Automatic e-GP collection, if permitted |
| Company sign-up, profile, proof uploads | Company-side PDF upload; team invitations |
| Admin PDF upload, text + OCR, rule extraction, review | Calibrated confidence; retrained domain model on verified labels |
| Optional LLM extractor behind a flag | Requirement coverage for all 10 domains |
| Three-label matching with explanations (IT Services, Software) | Email alerts for new Relevant tenders; Bangla UI |
| Title-variant review | Analytics: win-rate tracking, organisation trends |

## Roadmap

The roadmap has eight one-week milestones, each ending in something you can demo. Data and backend come first, so the UI is built on real data, and document work starts in week 5, by which time sample PDFs should be in hand.

&#91;embedded content: MVP roadmap · 8 weekly milestones and the demo gate\]

| Milestone | Delivers | Done when |
| --- | --- | --- |
| M1 Foundation + data import | Repo, Docker, schema, import CLI, title variants | Acceptance criteria in "First milestone" pass |
| M2 Tender API + ML service | Search/filter/detail endpoints; checksum-verified model; bulk tagging | 10,583 tenders searchable; every tender has model domains stored beside portal domains |
| M3 Auth + company profiles | Supabase Auth, roles, company CRUD with projects, financials, credentials, proof files | Cross-company access tests return 404 |
| M4 Discovery + onboarding UI | React app: sign-in, onboarding wizard, tender search and detail | A new user can sign up, build a profile and find IT tenders |
| M5 PDF upload, text + OCR | Admin upload to tender ID, storage, job queue, page text, OCR | Your sample PDFs all reach "text ready", with OCR pages flagged |
| M6 Extraction + admin review | Rule extractor for IT/Software requirement types; review UI; optional LLM behind a flag | Extraction precision/recall measured on the hand-filled sample |
| M7 Matching + explanations | Engine, stored checks, Matches and explanation pages, recompute triggers | Rule tests cover every label path, including "missing never fails" |
| M8 Harden, deploy, evaluate | Security checks, Render + Supabase + Cloudflare deploy, backups, final report | Public demo URL; evaluation report with honest limits |

The roadmap leaves no slack week. If a milestone slips, the optional LLM extractor and the members page are cut first. The matching rules and the evidence trail are never cut.

## Project folder structure

The project is one Git repository with the backend, frontend, ML assets and preserved source data side by side. The handover files are copied into `data/source/` and `ml/models/domain_v1/` unchanged and marked read-only. Everything the app needs is derived from them by scripts.

```text
tenderiq-bd/
├── README.md
├── docker-compose.yml          # local Postgres + api + worker
├── .env.example
├── .github/workflows/          # ci.yml, nightly-backup.yml
├── docs/
│   ├── architecture.md         # this proposal
│   ├── audit-report.md
│   ├── adr/                    # one file per decision (e.g. 001-sklearn-pin.md)
│   └── api/openapi.json        # exported by CI
├── data/
│   ├── source/                 # READ-ONLY handover copies + SHA256SUMS
│   │   ├── tender_list_bangladesh.csv
│   │   ├── metadata_intelligence_dataset.csv
│   │   └── reports/             # duplicate, conflict, review, evidence files
│   └── samples/pdfs/           # git-ignored; your collected tender PDFs
├── ml/
│   └── models/domain_v1/       # original .pkl, labels, metrics, manifest, model.yaml
├── backend/
│   ├── Dockerfile              # python 3.13 + tesseract eng/ben
│   ├── pyproject.toml
│   ├── requirements.lock       # scikit-learn==1.6.1 pinned
│   ├── alembic/                # migrations
│   ├── app/
│   │   ├── main.py
│   │   ├── core/               # config, db, security, errors, logging
│   │   ├── modules/
│   │   │   ├── ingestion/      # each module: router, schemas, service, repository, models
│   │   │   ├── tenders/
│   │   │   ├── ml/
│   │   │   ├── companies/
│   │   │   ├── documents/
│   │   │   ├── extraction/     # rules/, llm/ (adapters), validators
│   │   │   ├── matching/
│   │   │   ├── admin/
│   │   │   └── audit/
│   │   ├── jobs/               # queue + worker loop
│   │   └── cli.py              # import-tenders, tag-tenders, make-admin, run-worker
│   └── tests/                  # unit, integration (real Postgres), fixtures
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── app/                # router, providers, auth guard
        ├── api/                # generated client
        ├── components/         # shared UI
        ├── features/           # tenders/, matches/, company/, onboarding/, admin/
        ├── lib/                # supabase client, formatting (BDT, dates)
        └── i18n/
```

## First milestone: foundation and data import (week 1)

By the end of week 1, the full handover dataset is in a local Postgres database, with zero duplicate tender IDs and every original row and title preserved. A test suite proves this. No UI yet.

**Scope**

- Repository skeleton as above, plus Docker Compose with Postgres, a backend Dockerfile with the pinned `requirements.lock`, and CI that runs tests.
- Alembic migration for the tender-side tables: `import_batches`, `staging_tender_rows`, `tenders`, `tender_title_variants`, `tender_revisions`, `domains`, `procurement_types`, `tender_domains`, `ml_models`, `audit_log`.
- `cli import-tenders` with the following steps:
  1. Checksum check against the release manifest.
  2. Staging load.
  3. Category split into domain and procurement type.
  4. Method normalisation.
  5. ISO dates in Asia/Dhaka.
  6. Upsert.
  7. Title variants with auto-canonical.
  8. Validation gate.
- Copy of the model release into `ml/models/domain_v1/` with `model.yaml`, plus a loader smoke test on scikit-learn 1.6.1. Serving is not wired up until milestone 2.

**Acceptance criteria**

- [ ] Import finishes and reports 11,117 staged rows, 10,583 tenders and 11,117 tender–category links.
- [ ] 10,606 title variants: 10,583 tenders plus one extra for each of the 23 conflicts. The exact count is computed by the test, not assumed.
- [ ] 23 tenders flagged `needs_review`; 0 variants deleted or edited.
- [ ] Re-running the same import changes 0 rows.
- [ ] A deliberately duplicated ID in a test file causes an update and a revision, never a second tender row.
- [ ] Every `tenders` row traces to at least one staging row.
- [ ] Source CSVs' SHA-256 values are unchanged after the import.
- [ ] Model loads under scikit-learn 1.6.1 with no version warning, and the 8 smoke titles return their expected domains.
- [ ] `docker compose up` works from a fresh clone, following the README.

**What I need from you before starting:** your approval of this proposal, and the answers in the next section. Nothing is coded until then.

## Approval and open questions

Development starts only after your explicit approval. Answers to these points would let milestone 1 begin without guesses:

- [ ] Approve the stack and architecture as written, or name the parts to change.
- [ ] Assumption 2: may a company's own recorded value produce Not Eligible, or must it have a proof file first?
- [ ] Assumption 3: leave tenders with no domain overlap out of Matches?
- [ ] Confirm the timestamps are Bangladesh time (UTC+6).
- [ ] Public or private GitHub repository? Public gives unlimited free CI minutes, but data files must then stay out of Git. The proposal keeps them git-ignored either way.
- [ ] Start date for week 1. The roadmap assumes Monday 16 Nov 2026.
- [ ] Still to send: training notebook, collection script, and 20–30 IT/Software tender PDFs before week 5.

**Sources** (checked 14 Nov 2026)

- [Render — Deploy for Free](https://render.com/docs/free)
- [Supabase pricing guide, 2026 (JetAdmin)](https://www.jetadmin.io/blog/supabase-pricing-2026-guide-to-plans-limits-and-real-world-costs/)
- [Cloudflare Pages plans](https://pages.cloudflare.com/)
- [Gemini API pricing](https://ai.google.dev/pricing?hl=en)
- TenderIQ handover archive and audit report (this project)
