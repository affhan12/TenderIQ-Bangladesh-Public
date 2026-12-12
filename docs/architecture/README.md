# Architecture documents

This folder holds the **design-phase** documents written before and during implementation. They are kept as
the project's design record; where they differ from the code, the implementation is authoritative.

| Document | Status |
|---|---|
| `TenderIQ Bangladesh — Architecture Proposal (MVP v1).md` | First proposal (Supabase/PostgreSQL, optional LLM). **Superseded by v1.1.** |
| `TenderIQ Bangladesh — Revised Architecture Proposal (MVP v1.1).md` | Accepted design: MySQL 8, FastAPI with its own authentication, separate PDF worker. |
| `README_Diagram_Links.md` | Descriptions and viewer links for the six UML / system diagrams in [`../../visualizations`](../../visualizations). |

## Differences between the v1.1 design and the implementation

| Topic | v1.1 design | Implemented |
|---|---|---|
| File storage | Local folder in development, Cloudflare R2 with signed URLs in production | Local private storage only; the storage interface allows an S3-compatible backend to be added later |
| Hosting | Oracle Cloud Always Free + Cloudflare Pages + R2 | No deployment configuration yet; runs locally |
| LLM-assisted extraction | Optional provider adapter, off by default | Not implemented; requirement extraction is rule-based and reviewed by an administrator |
| e-GP dates | Raw strings kept, no timezone applied | Parsed as Asia/Dhaka time and stored as UTC |

## Database diagram

`visualizations/architecture/TenderIQ_6_ER_Diagram.drawio` shows the **design** schema (about 14 tables, with names such
as `company_files` and `tender_title_variants`). The implemented schema has 21 tables (for example `company_documents`,
`tender_source_records`, `tender_matches`, `tender_match_checks`, `import_batches`, `refresh_tokens`, `login_attempts`,
`activities`). The Alembic migration and [`../database/README.md`](../database/README.md) are authoritative.

Current implementation status: [`../../PROJECT_STATUS.md`](../../PROJECT_STATUS.md).
