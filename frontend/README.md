# TenderIQ Bangladesh — Frontend

React + Vite + TypeScript + Tailwind CSS v4 frontend for TenderIQ Bangladesh (SE-331).
It follows the approved proposal (FR-1 to FR-13) and the six UML / system design diagrams.

- **Company user panel:** tender discovery, preliminary eligibility for IT Services and Software tenders, saved and tracked tenders, company profile and documents.
- **Administrator panel:** tender records, e-GP dataset import, tender PDF upload, requirement review, company users and statistics.

The backend (FastAPI + MySQL 8) is not built yet. Until it is, the app runs in **demo mode** on clearly labelled demo data kept only in the browser.

## Requirements

- Node.js 20.19+ or 22.12+ (required by Vite 7)
- npm 10+

## Install and run

```bash
npm install
cp .env.example .env      # Windows: copy .env.example .env
npm run dev               # http://localhost:5173
```

Other scripts:

```bash
npm run typecheck         # TypeScript project check
npm run build             # type-check + production build into dist/
npm run preview           # serve the production build
```

### Demo accounts (demo mode only)

| Panel | URL | Email | Password |
| --- | --- | --- | --- |
| Company user | `/login` | demo@company.test | Demo@1234 |
| Administrator | `/admin/login` | admin@tenderiq.test | Admin@1234 |

Each login page has a "Demo account" button that fills the form. To restore the original demo data, use **Settings → Reset demo data**.

## Environment variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | FastAPI base URL, without a trailing slash |
| `VITE_USE_MOCK_API` | `false` | `false` = every service calls the backend through Axios (default). `true` = demo mode with browser-only demo data. |

## Project structure

```
src/
  App.tsx                 routes (lazy-loaded pages, protected and role-based)
  main.tsx                entry point, Inter font, global CSS
  index.css               Tailwind v4 theme: Sage Enterprise + Soft Blue + Deep Green
  config/env.ts           environment variables
  types/                  TypeScript interfaces shared with the backend contract
  services/
    contracts.ts          service interfaces (AuthService, TenderService, …)
    http.ts               Axios client, FastAPI error mapping, 401 handling
    api/index.ts          FastAPI implementations (endpoint paths listed below)
    index.ts              picks demo or API implementations from VITE_USE_MOCK_API
  mocks/                  DEMO ONLY: seed data, browser store, demo matching preview
    data/tenders.sample.json   460-tender sample of the existing e-GP dataset
  context/AuthContext.tsx session state
  hooks/                  useAsync (loading/error/reload), useDocumentTitle
  routes/                 paths, ProtectedRoute, GuestRoute
  components/
    ui/                   shadcn-style primitives (button, card, dialog, table, tabs, toast, …)
    layout/               AppShell (sidebar, top bar, mobile drawer), AuthLayout, DemoBanner
    common/               page header, stat cards, states, badges, pagination, file dropzone
    charts/               SVG charts (horizontal bars, donut, columns)
    match/                eligibility result and match explanation
    tender/               tender list item
  pages/
    auth/                 Login, Registration, Admin Login
    company/              Dashboard, Discovery, Details, Eligibility, Tracked, Profile, Documents
    admin/                Dashboard, Tender Mgmt, Dataset Import, PDF Upload, Review, Users, Statistics
    shared/               Settings, Not Found
scripts/build_demo_data.py  regenerates the demo tender sample (reads the dataset; never modifies it)
```

UI code imports services only from `@/services`. API logic never lives in components.

## Completed pages

**Company user panel**

| # | Page | Route | Main features |
| --- | --- | --- | --- |
| 1 | Login | `/login` | Validation, show/hide password, wrong-password and inactive-account errors |
| 2 | Registration | `/register` | Company name, type, district, email, password rules, preliminary-results acknowledgement |
| 3 | Company Dashboard | `/app` | Total relevant tenders, matched, saved, tracked applications, recent opportunities, recent activities, match overview, profile completeness |
| 4 | Tender Discovery | `/app/tenders` | Keyword search, filters (domain, method, organisation, closing date range, status), sorting, pagination, save; filters stay in the URL |
| 5 | Tender Details | `/app/tenders/:id` | e-GP fields, portal category vs ML suggestion labelled separately, eligibility check, save and tracking status, e-GP portal link |
| 6 | Eligibility & Match Results | `/app/eligibility`, `/app/eligibility/:tenderId` | "Ready to check" list, results by label, Pass / Fail / Missing / Unverified indicators, per-requirement explanation with source page, check again |
| 7 | Saved / Tracked Tenders | `/app/tracked` | Status (saved, preparing, submitted, won, lost), filter tabs, remove with confirmation, "TenderIQ does not submit bids" notice |
| 8 | Company Profile | `/app/profile` | Details and domains, past projects, financial years, licences and certifications, all with validated dialogs |
| 9 | Company Documents | `/app/documents` | Drag-and-drop upload (PDF/JPG/PNG, 10 MB), type and size checks, delete with confirmation; licence, TIN or VAT uploads mark matching credentials as "proof uploaded" |
| 10 | Settings | `/app/settings` | Account details, change password, sign out, connection mode, reset demo data |

**Administrator panel**

| # | Page | Route | Main features |
| --- | --- | --- | --- |
| 1 | Admin Login | `/admin/login` | Rejects company accounts |
| 2 | Admin Dashboard | `/admin` | Total, active and closed tenders, company users, pending reviews, tenders by domain, recent activities, quick actions |
| 3 | Tender Management | `/admin/tenders` | Search, domain and status filters, pagination, domain correction (portal category kept), links to PDF upload and review |
| 4 | e-GP Dataset Import | `/admin/import` | CSV checks in the browser: required columns, ID and date format, duplicate IDs, invalid rows, 5-row preview, import summary |
| 5 | Tender PDF Upload | `/admin/pdf-upload` | Tender search and selection, PDF-only (20 MB) upload, document versions and extraction status |
| 6 | Requirement Extraction Review | `/admin/reviews` | Queue (pending, extracting, complete), approve, edit (validated) or reject each requirement with its source text and page, mark the set complete |
| 7 | Company User Management | `/admin/users` | Search, status filter, activate or deactivate (with confirmation) |
| 8 | Tender Statistics | `/admin/statistics` | Closing per week, matching coverage, requirement-set status, domain table, procurement methods |
| 9 | Settings | `/admin/settings` | Same as the company settings page |

**Across the app**

- Protected and role-based routes: company users cannot open `/admin/*`, and administrators cannot open `/app/*`.
- Loading, empty and error states on every data view; toast notifications.
- Responsive sidebar with a mobile drawer.
- Accessible dialogs: Escape closes them and focus stays inside while open.
- A not-found page for unknown URLs.

Business rules shown in the UI:

- Matching covers only IT Services and Software tenders whose requirements an administrator has reviewed and marked complete.
- Missing information is never treated as a failure.
- Self-reported data is labelled "Unverified".
- "Not Eligible" is always labelled preliminary.
- The platform never submits bids to e-GP.

## Demo (mock) features awaiting backend integration

When `VITE_USE_MOCK_API=true`, the following run on the demo layer in `src/mocks`. Each page labels them with "Demo data" notices and a site-wide banner.

| Feature | Demo behaviour | Backend endpoint (in `src/services/api/index.ts`) |
| --- | --- | --- |
| Login, registration, logout, session, change password | Demo accounts in localStorage (hashed; not secure) | `POST /api/auth/login`, `POST /api/auth/register`, `POST /api/auth/logout`, `GET /api/auth/me`, `POST /api/auth/change-password` |
| Tender search and details | 460-row sample of the existing e-GP dataset; portal categories only, no ML suggestion | `GET /api/tenders`, `GET /api/tenders/{id}`, `GET /api/tenders/facets` |
| Eligibility check | Browser preview of the matching rules (`src/mocks/matching.ts`) using illustrative requirements | `GET /api/tenders/{id}/eligibility/availability`, `POST /api/tenders/{id}/eligibility`, `GET /api/match-results` |
| Saved and tracked tenders | Browser store | `GET/POST /api/tracked-tenders`, `PATCH/DELETE /api/tracked-tenders/{id}` |
| Company profile, projects, financials, credentials | Browser store | `GET/PUT /api/company/profile`, `POST/DELETE /api/company/{projects,financials,credentials}` |
| Company documents | Records only the file name and size; nothing is uploaded | `GET/POST /api/company/files` (multipart), `DELETE /api/company/files/{id}` |
| Company dashboard | Calculated from demo data | `GET /api/dashboard/company` |
| Admin dashboard, statistics, activities | Calculated from demo data | `GET /api/admin/dashboard`, `GET /api/admin/statistics`, `GET /api/admin/activities` |
| Tender domain correction | Browser store | `PATCH /api/admin/tenders/{id}` |
| CSV import | Validates and counts rows; does **not** add tenders | `POST /api/admin/imports` (multipart) |
| Tender PDF upload and extraction | Records a new document version; no text extraction runs, so it stays "Extracting" | `GET/POST /api/admin/tenders/{id}/documents` |
| Requirement review | Illustrative requirements for 4 real tender IDs (not taken from the real PDFs) | `GET /api/admin/requirement-reviews`, `GET /api/admin/tenders/{id}/requirements`, `PATCH /api/admin/requirements/{id}`, `POST /api/admin/tenders/{id}/requirements/complete` |
| User activation | Browser store | `GET /api/admin/users`, `PATCH /api/admin/users/{id}` |

Request and response shapes are the TypeScript interfaces in `src/types`. Authentication expects an HttpOnly session cookie, so Axios sends `withCredentials: true`. FastAPI `detail` errors, including validation lists, are mapped to user-facing messages.

## Testing done so far

Package installs are blocked in the environment where this was built, so `npm install` and the Vite dev server have not been run yet. Verification used the tools available there:

1. **Type-check:** `tsc` in strict mode with `noUnusedLocals` and `noUnusedParameters` against the real typings of Axios, clsx, tailwind-merge and class-variance-authority. React, React Router and Lucide used minimal stub typings. Result: no errors.
2. **Build:**
   - Bundled with esbuild against the real React 19, React DOM 19 and Axios.
   - React Router and Lucide were replaced by small test stand-ins, so screenshots show placeholder icons.
   - CSS compiled with the real Tailwind CSS v4 compiler.
3. **Browser test:** 147 Playwright checks in headless Chrome, all passing, with no console or page errors. They covered:
   - Every route.
   - Sidebar navigation.
   - Role guards.
   - Validation on every form.
   - Search, filters, sorting and pagination.
   - Eligibility checks.
   - Tracking.
   - Profile, document, CSV and PDF uploads.
   - The full requirement review flow, ending with a company user checking the newly reviewed tender.
   - User activation.
   - Sign out.
   - No horizontal overflow at 390 px (mobile), 820 px (tablet) and 1440 px (desktop) widths.
4. **Backend mode:** with `VITE_USE_MOCK_API=false` the demo labels disappear, requests go to `VITE_API_BASE_URL`, and an unreachable server shows a clear error.

## Remaining issues and notes

- **Run it locally first.** `npm install && npm run build` has not been run with the real packages. The real `@types/react` checks DOM attributes more strictly than the stubs did, so a few small type fixes may be needed.
- **shadcn/ui:** components follow shadcn/ui conventions (`components.json`, `cn()`, `cva` variants, Radix-free source in `src/components/ui`). Select, dialog, tabs and switch are lightweight native or ARIA versions, not Radix. More components can be added later with `npx shadcn add …`.
- **Demo data in production builds:** the demo layer and the 270 KB tender sample are bundled even when `VITE_USE_MOCK_API=false`. After backend integration, remove `src/mocks` or load it dynamically.
- **Portal categories are noisy.** Some e-GP "Software" tenders are clearly not software (for example, painting work). This is a known dataset limitation; administrators can correct domains in Tender Management.
- **Not available in demo mode:** the ML-suggested domain and real PDF extraction need the backend. Scanned-PDF OCR, AI extraction, alerts and team accounts are future work and are not in the UI.
- **Original assets untouched:** the original dataset and ML model files were not modified. `scripts/build_demo_data.py` only reads the CSV.
