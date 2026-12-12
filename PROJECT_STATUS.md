# Project status

Last updated: 6 Dec 2026.

Legend — **Done**: implemented in source and covered by tests or a recorded run. **Partial**: implemented with known
gaps. **Planned**: not implemented. **Not started**: proposed in the design documents, but no work has been done.
**Not possible**: cannot be done with the files that exist. "Reported" means it was run on the development Mac and
reported there; it cannot be re-checked from the repository alone.

## Backend (FastAPI)

| Feature | Status | Evidence |
|---|---|---|
| Registration, login, logout, `me`, password change | Done | `app/api/routes/auth.py`, `tests/api/test_auth.py` |
| Argon2id hashing, JWT access cookie, rotating hashed refresh tokens, reuse detection | Done | `app/core/`, `app/services/auth_service.py`, tests |
| CSRF (double submit), roles, login throttling, CORS | Done | `app/api/csrf.py`, `deps.py`, `test_authorization.py` |
| Administrator creation (CLI only) | Done | `python -m app.cli create-admin` |
| Company profile, projects, financials, credentials, document upload/list/download/delete | Done | `routes/company.py`, `test_company_and_tracking.py` |
| Tender list (search, filters, sorting, pagination, facets) and detail with provenance | Done | `routes/tenders.py`, `test_tenders.py` |
| CSV preview and import (no overwrite, provenance, duplicate-file guard) | Done | `import_service.py`, `test_csv_import.py` (API + unit) |
| Domain classifier loading (SHA-256 + version check) and prediction | Done | `app/ml/predictor.py`, `test_ml_predictor.py` |
| PDF upload, worker extraction, OCR fallback | Done | `requirement_service.py`, `workers/pdf_worker.py`, `test_pdf_extractor.py`, `test_requirements_and_matching.py` |
| Requirement proposal (rules) and admin review | Partial | Works for 8 requirement types in English text; tables and Bangla text not handled |
| Eligibility matching (every domain since 6 Dec 2026, reviewed requirements only) | Partial | Rules for 8 types with Pass / Fail / Missing / Unverified; "similar contract" counts the company's projects in the tender's own domains; tenders without a domain cannot be matched; other conditions (JV, personnel, bid security, equipment) not checked; requirement extraction was tuned on IT/Software tender text |
| Tracking (saved → preparing → submitted → won / lost) | Done | `routes/tracking.py`, tests |
| Company and admin dashboards, statistics, activity log | Done | `dashboard_service.py`, tests |
| Job list and retry for failed extractions | Done (API only) | `routes/admin.py` |
| Admin verification of company documents, password reset, email verification, general rate limiting | Planned | — |
| LLM-assisted requirement extraction (described in the architecture proposal) | Not started | No LLM code in `backend/app` |
| Cloud object storage (Cloudflare R2 / S3) | Not started | Files are stored in `backend/storage/private` |
| Deployment (hosting, HTTPS, process manager, backups, monitoring) | Not started | Runs locally only |

## Contract award insights (e-GP eContracts list)

| Feature | Status | Evidence |
|---|---|---|
| Award collection notebook: 5,000 most recent awards from the public e-GP eContracts list (`POST /SearchNoaServlet`, 100 per page), cleaned, domains from the released model | Done (Colab, 6 Dec) | `research/notebooks/TenderIQ_eGP_Award_Intelligence.ipynb`; output `TenderIQ-BD/data/awards/egp_awards_clean_5000.csv` on Google Drive |
| `contract_awards` table (Alembic `0004_contract_awards`) and `import-awards` command (re-import skips known awards) | Implemented, not yet run on the Mac | `app/models/award.py`, `app/domain/awards.py`, `app/services/award_service.py`, `tests/unit/test_awards.py`, `tests/api/test_awards.py` |
| "Who usually wins" on tender pages (own award if signed, similar past contracts, typical value, winners, usual method) | Implemented, not yet run | `GET /api/awards/tenders/{id}`, `components/award/WhoUsuallyWins.tsx` (company and admin tender pages) |
| Market insights on the company dashboard (per business domain: contracts, companies, typical value, most wins, top-5 share, usual method) | Implemented, not yet run | `GET /api/awards/market`, `components/award/MarketInsights.tsx` |
| TiQO intent `market_winners` (42 examples; English / Banglish / Bangla) | Implemented; intent CV accuracy 0.789 with 17 intents (was 0.809 with 16) | `app/chat/intents.json`, `chat_service._market` |
| Limits | — | Winners only (no losing bidders), so nothing predicts who will win; 5,000 recent awards; titles are cut by the portal ("…"); 43% of awards fall outside the 10 domains ("Other") |

## Bid preparation (2026-12-06)

| Item | Status | Where |
|---|---|---|
| Bid preparation checklist on the company tender page: automatic items (profile complete, required document copies uploaded, eligibility checked) and five manual e-GP steps the company ticks; ticking tracks the tender as "Preparing bid", ticking "Offer submitted" marks it "Submitted" | Implemented (migration `0005_bid_checklist`) | `GET/PUT /api/tenders/{id}/bid-checklist`, `app/domain/bid_checklist.py`, `tracking_service`, `components/tracking/BidChecklist.tsx` |
| Direct e-GP link: opens the tender's own notice page (same POST form e-GP uses, `ViewTender.jsp`), plus "Copy ID" | Implemented | `components/tender/EgpTenderLink.tsx` (company and admin tender pages) |
| Deadline reminder: saved / preparing tenders closing within 72 hours shown on the company dashboard (in-app only, no e-mail) | Implemented | `CompanyDashboardOut.deadline_alerts`, `DashboardPage.tsx` |
| Limits | — | TenderIQ never submits bids (e-GP has no public API and needs the company's own account); ticks are self-reported |

## Engagement features (2026-12-06)

| Item | Status | Where |
|---|---|---|
| Calendar export: tracked deadlines (saved / preparing, open) as one .ics file; "Add to calendar" per tender; reminder one day before | Implemented (browser-side, works in demo mode) | `lib/ics.ts`, Saved & Tracked page, Bid preparation card |
| Eligibility report: "Print / Save as PDF" on the result page with a printed header (company, tender, dates) and disclaimer | Implemented (browser print; no PDF library) | `EligibilityPage.tsx`, print styles in `index.css` |
| Recommended for you: open tenders in the company's domains ranked by a transparent points scheme (domain, eligibility result, reviewed requirements, time left, saved); every point has a reason | Implemented | `engagement_service.recommendations`, `GET /api/recommendations`, dashboard |
| New tender alert: open tenders in the company's domains added since "Mark as seen" (first visit: last 7 days) | Implemented (migration `0006_engagement`) | `engagement_service.new_tenders`, dashboard |
| Compare: up to three tenders side by side (dates, method, requirements, eligibility, typical award value, top winner, bid preparation) | Implemented | `/app/compare`, `lib/compare.ts` |
| Label accuracy check: administrator labels random tenders blind; exact / overlap rates by label source and precision / recall by domain | Implemented; needs about 100 checks per source for a usable estimate | `/admin/label-check`, `label_audit_service` |
| E-mail digest: deadline reminders (once per tender), new tenders, top recommendations; SMTP or `.eml` files in `storage/private/outbox`; company switch in Settings | Implemented | `python -m app.cli send-notifications [--dry-run]`, `notification_service` |

## Company self-review (2026-12-06)

| Item | Status | Where |
|---|---|---|
| A company uploads the tender notice PDF on the tender page; the worker extracts the requirements; the PDF and proposals also go to the administrator's review queue | Implemented (migration `0007_self_review`) | `POST /api/tenders/{id}/tender-pdf`, `self_review_service` |
| The company marks each extracted requirement correct / wrong (enters the amount when the PDF reading found none) and runs a check labelled "Self-reviewed requirements"; decisions are per company and never shown to others | Implemented | `GET/PUT /api/tenders/{id}/self-review`, `SelfReviewPanel.tsx`, `tender_matches.basis` |
| No PDF: "Ask the administrator to review"; the admin sees "Requested by companies" (count, PDF or not) on Requirement Review | Implemented | `POST /api/tenders/{id}/review-request`, `GET /api/admin/review-requests` |
| Once the administrator completes the requirement set, every company's check uses the admin-reviewed set (basis "admin") | Implemented | `match_service.availability` |

## E-mail codes (2026-12-06)

| Item | Status | Where |
|---|---|---|
| Registration e-mail verification: a 6-digit code (10 minutes, 5 tries, resend after 60 s) is e-mailed; company features stay locked until it is entered | Implemented (migration `0008_email_otp`; existing users marked verified) | `/verify-email`, `POST /api/auth/verify-email`, `otp_service` |
| Forgot password: code by e-mail, new password, all sessions signed out; the answer never reveals whether an address has an account | Implemented | `/forgot-password`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password` |
| Delivery: SMTP (Gmail with an App Password) or `.eml` files in `storage/private/outbox` when `SMTP_HOST` is empty | Implemented | `app/core/mailer.py`, `.env.example` |
| Security | — | only an HMAC of each code is stored; a new code cancels the old one; codes are single-use |

## Company verification (2026-12-06)

| Item | Status | Where |
|---|---|---|
| Administrator reviews each company's trade licence and TIN (and VAT if uploaded): view the file, approve, or reject with a reason; the company is e-mailed | Implemented (migration `0009_document_review`; existing documents start as pending) | `/admin/verification`, `verification_service` |
| Until trade licence and TIN are approved the company can browse, complete the profile and upload documents; eligibility checks, tender PDF upload, review requests, tracking and the e-mail digest are locked | Implemented (`REQUIRE_COMPANY_VERIFICATION`, default true) | `VerifiedCompany` dependency, `availability` reason `company_not_verified` |
| Company sees the state of each required document (and the rejection reason) on Dashboard and Documents | Implemented | `VerificationStatus.tsx` |
| Limits | — | the administrator judges the document by eye; there is no link to the RJSC / NBR registers |

## TiQO update (2026-12-06)

| Item | Status | Where |
|---|---|---|
| 5 new question types: recommendations, company verification (admin: queue), bid checklist, eligibility help (PDF upload / self-review), account help (OTP, password); review requests in admin pending reviews; deadlines in saved tenders | Implemented; 22 intents, 1,056 examples; CV 0.793 model only (was 0.789 with 17), 0.805 with cue rules | `app/chat/intents.json`, `chat_service` |
| Follow-up context: a question without a tender ID uses the tender of the previous answer (30 minutes) | Implemented (migration `0010_chat_context`) | `chat_messages.context_tender` |
| 3-4 suggested next questions after every reply | Implemented | `chat_service._follow_ups` |

## Daily e-GP collection

| Feature | Status | Evidence |
|---|---|---|
| Scraper of the public e-GP search (newest first, cutoff, rate limit, retries, verified TLS) | Done | `app/scraping/`, `app/services/scrape_service.py`, `tests/unit/test_egp_*.py`, `tests/api/test_egp_scrape.py` |
| Keyword-rule domain labels (source `rule`) from the notebook's 295 keywords plus 9 documented additions | Done | `app/domain/keyword_rules.py`, `domain_keywords.json`; agreement with original labels measured (75.6% exact) |
| e-GP status per tender, scraper run log (`scrape_runs`), CSV snapshot per run | Done | Alembic `0002_egp_scraper` |
| Daily schedule at 02:00 on macOS (launchd) | Done | `deploy/macos/`, `scripts/run_daily_scrape.sh`, `docs/operations/egp_scraper.md` |
| Scraper runs in the admin UI | Planned | Command line only (`scrape-history`) |
| Monthly new-domain proposals from unclassified tenders | Planned | — |
| 9 new domains (Food & Dietary Supplies, Agriculture & Livestock, Water Supply & Sanitation, Laboratory & Scientific Equipment, Cleaning, Laundry & Facility Services, Consultancy & Professional Services, Education, Training & Sports, Clothing, Uniforms & Textiles, Printing & Publications) and round-2 keywords for the existing 10 | Implemented 6 Dec; apply with `apply-keyword-rules` | Chosen by clustering the 3,026 unclassified titles of 13 daily scrapes: 2,516 labelled, 510 left for administrators. `MODEL_DOMAINS` (10, released model) vs `DOMAINS` (19) in `app/domain/constants.py`; keyword lists in `domain_keywords.json` → `additions` |
| Monthly candidate model with approval before activation | Planned | — |
| Re-checking the status of older tenders | Planned | Status is updated only when a tender appears in a run |

## TiQO chat assistant

| Feature | Status | Evidence |
|---|---|---|
| Intent model (char + word TF-IDF, LinearSVC) on 606 examples, 16 intents, Bangla / Banglish / English; cue rules for tender IDs; −0.3 confidence threshold | Done | `app/chat/`, `tests/unit/test_chat_nlu.py`; CV accuracy 0.809, 89.2% correct of answered in-scope examples ([report](docs/chatbot/TIQO_CHATBOT.md)) |
| Answers from the database for every intent, role guards, Bangla replies to Bangla questions | Done | `app/services/chat_service.py`, `tests/api/test_chat.py` |
| Domain search limited to tenders whose title supports the domain | Done | `_search_domain`, test with mislabelled tenders |
| Chat API and storage (`chat_messages`, Alembic `0003_chatbot`) | Done | `routes/chat.py`, `models/chat.py` |
| Chat widget for company users and administrators, formal English suggestions, fresh conversation per page load | Done | `frontend/src/components/chat/` |
| Follow-up questions, viewing / deleting stored conversations in the UI | Planned | — |

## Frontend (React + Vite)

| Feature | Status | Notes |
|---|---|---|
| Login, registration, logout, settings / password change | Done | Uses the real API (`VITE_USE_MOCK_API=false`) |
| Tender discovery, detail, eligibility, tracked tenders, company profile, documents, dashboard | Done | |
| Admin dashboard, tender management (domain correction), CSV import, PDF upload, requirement review, users, statistics | Done | |
| Admin tender details page (`/admin/tenders/:id`): domain labels with source, import records, PDFs, admin actions | Done | `pages/admin/AdminTenderDetailsPage.tsx` |
| `rule` domain source shown as "Keyword rule" | Done | `components/common/badges.tsx` |
| Manual requirement creation, document download, server-side CSV preview, job retry | Partial | Available in the API, no UI yet |
| Automated frontend tests | Planned | Checked by `npm run typecheck` and `npm run build` |

## Data and ML

| Item | Status | Evidence |
|---|---|---|
| Canonical dataset `backend/data/tender_list_bangladesh.csv` (11,117 rows, 10,582 unique tenders) | Done | SHA-256 `ce232c78c8d7…` |
| Released domain model and labels in `backend/ml_models/` | Done | SHA-256 `88b8e60f…093b69`, labels `ff64208c…` |
| Main processing notebook `TenderIQ_Bangladesh_Data_Processing.ipynb` (302 cells, outputs cleared) | Done | `research/notebooks/`; the 4 master versions with outputs are kept locally only |
| 9 stage notebooks, 2 scraping notebooks, research datasets, model evaluation, reports | Done | `research/` |
| Verification of the released model on the original train/test split | Done | Split files recovered (kept locally); metrics reproduced exactly; see `research/reports/DATASET_LINEAGE_AND_ML_REPRODUCIBILITY.md` |
| Exactly repeatable retraining | Partial | Retraining gives an equivalent model (micro F1 0.9350); tied terms at the 15,000-feature limit are chosen differently per environment |
| Overfitting check (CV, validation curve over C, learning curve, repeated titles, per domain) | Done | `research/reports/MODEL_OVERFITTING_CHECK.md`; no harmful overfitting; 0.927 on unseen titles |
| Model result charts | Done | `visualizations/model_results/` (generated from release metrics) |

## Environment checks recorded on the development Mac

| Check | Result |
|---|---|
| MySQL 8 database `tenderiq_db`, Alembic `0001_initial` applied, 22 tables (21 + `alembic_version`) | Reported 15 Nov |
| Administrator login (HTTP 200) | Reported 15 Nov |
| Released model loaded with scikit-learn 1.6.1; real prediction → Software | Reported 15 Nov |
| CSV dry-run: 11,117 rows / 11,116 valid / 10,582 new / 534 repeated / 23 title conflicts | Reported 15 Nov |
| Dataset import into MySQL | Likely done — a tender PDF was uploaded to tender id 8418 on 15 Nov; database counts not re-checked |
| Backend test suite | **152 passed, 2 skipped** (skips: full-dataset test, Tesseract not installed) — reported 23 Nov |
| ML tests with scikit-learn 1.6.1 | 6 passed (reported 22 Nov) |
| Frontend type check and production build | Passed — reported 23 Nov |
| Alembic `0002_egp_scraper` on `tenderiq_db` (after a full `mysqldump` backup) | Reported 23 Nov |
| First scraper run: 12 pages, 600 new tenders (94 rule-labelled, 506 unclassified), 0 unreadable rows | Reported 23 Nov |
| Scheduled run started by launchd: 8 pages, 400 tenders re-read, 0 duplicates | Reported 23 Nov |
| 9 keyword additions applied to the 600 scraped tenders: 61 newly labelled, 445 still unclassified; re-run adds nothing | Reported 23 Nov |
| Scraped tenders visible in the web app (tender list, newest first) | Reported 23 Nov |
| Alembic `0003_chatbot` on `tenderiq_db` (after a full `mysqldump` backup) | Reported 23 Nov |
| TiQO tried in the browser as company user and administrator (search, links, suggestions) | Reported 23 Nov |

## Repository

| Item | Status |
|---|---|
| Private GitHub repository `affhan12/TenderIQ-Bangladesh`, branch `main` | Done |
| Commits: repository configuration (`555bcec`), backend (`22dc2ca`), ML model and dataset (`cbf87f3`), frontend (`de8ad44`), research (`2cfa747`), docs and visualizations (`461c3e6`), README / status / inventory (`59bb28a`) | Done |
| Label terminology, dataset lineage and reproducibility report (`d19d76b`) | Done |
| Daily e-GP scraper (`e57c26d`) | Done |
| Keyword additions and `apply-keyword-rules` (`7591a2a`) | Done |
| Overfitting check (`05bd06a`) | Done |
| TiQO chat assistant and admin tender details (`b4fa1d2`) | Done |
| TiQO documentation | This commit |
| Colab ↔ GitHub ↔ Mac notebook workflow | Documented in `docs/colab_github_workflow.md`; it is a manual workflow (save a copy to GitHub from Colab, `git pull --ff-only` on the Mac). No automatic synchronization is configured |
| Licence | Not chosen yet |

## Next steps

0. Contract awards: `pytest`, `alembic upgrade head` (after a `mysqldump` backup), `python -m app.cli import-awards <egp_awards_clean_5000.csv>`, then check a tender page, the company dashboard and TiQO in the browser.
1. Re-run the full `pytest` suite and `npm run build`; verify database counts with `python scripts/guarded_import.py --check`.
2. End-to-end walkthrough in the browser with a real IT/Software tender PDF.
3. Frontend: show the e-GP status (`portalStatus`); consider applying the title check of TiQO's domain search to the Tender Discovery filter.
4. Collect open tenders from the BPPA site, then check whether applying through the system is possible.
5. Monthly new-domain proposals and candidate model (planned items above).
6. Frontend automated tests.
7. Planned backend items above, then a deployment configuration.
8. Choose a licence.
