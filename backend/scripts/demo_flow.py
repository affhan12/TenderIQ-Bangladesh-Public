"""End-to-end demo flow for TenderIQ Bangladesh (local presentation data).

Run from the backend folder, with MySQL up and the .venv active:

    python -m scripts.demo_flow            # do everything
    python -m scripts.demo_flow --dry-run  # only show which tender would be used
    python -m scripts.demo_flow --list-open                       # open Software/IT tenders to choose from
    python -m scripts.demo_flow --tender 1371234 --pdf ~/Downloads/notice.pdf   # your own choice

Steps
  1. Pick an open, in-scope tender that has a sample notice PDF in data/raw/.
  2. Upload the PDF as the administrator and wait for extraction (the running worker
     handles it; if no worker is running, the script processes the job itself).
  3. Review the proposed requirements: proposals with the value they need are approved,
     money/years proposals with no value are rejected. Then mark the set complete.
  4. Create (or reuse) the demo company account. Its generated password is written to
     backend/storage/private/demo_company_credentials.txt (Git-ignored), never printed.
  5. Fill the company profile: details, domains, one past project, financial year,
     trade licence / TIN / VAT with placeholder proof documents.
  6. Run the eligibility check, "Who usually wins" and two TiQO questions, and print the results.

Safe to run again: existing requirement sets, the account and profile items are reused.
"""

from __future__ import annotations

import argparse
import io
import secrets
import string
import sys
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.domain.constants import (
    MONEY_REQUIREMENTS,
    REVIEWED_STATUSES,
    CredentialType,
    DocumentStatus,
    FilePurpose,
    RequirementSetStatus,
    RequirementType,
    ReviewStatus,
    UserRole,
)
from app.domain.matching import in_matching_scope
from app.models import Company, Tender, TenderDocument, TenderRequirement, User
from app.schemas.admin import RequirementUpdate
from app.schemas.auth import RegisterRequest
from app.schemas.company import CompanyCredentialIn, CompanyDetailsUpdate, CompanyFinancialIn, CompanyProjectIn
from app.services import award_service, chat_service, company_service, match_service, requirement_service
from app.services.storage import get_storage
from app.services.tender_service import effective_domains, tender_status

BACKEND = Path(__file__).resolve().parents[1]
RAW = BACKEND.parent / "data" / "raw"
CREDENTIALS_FILE = BACKEND / "storage" / "private" / "demo_company_credentials.txt"

#: e-GP tender ID -> sample notice PDF kept locally in data/raw (not in Git).
SAMPLE_PDFS = {
    "1367183": "TenderNotice (1).pdf",  # Bangladesh Krishi Bank, ICT Operation
    "1366987": "TenderNotice.pdf",  # Bangladesh Development ..., Information Technology
    "1346069": "T0001_hardware_software_TRP_system.pdf",
    "1344713": "T0002_programming_services_of packaged_software_products.pdf",
    "1348799": "T0003_computer_equipment_and supplies;.pdf",
    "1276124": "T0004_software_development_work.pdf",
}

DEMO_EMAIL = "demo.company@tenderiq-demo.com"
DEMO_COMPANY = "Demo Softworks Ltd."
# Minimal valid PDF used as placeholder proof for the demo credentials.
PLACEHOLDER_PDF = b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n"


def line(title: str) -> None:
    print(f"\n=== {title} " + "=" * max(3, 60 - len(title)))


def bdt(v: float | Decimal | None) -> str:
    if v is None:
        return "-"
    v = float(v)
    return f"{v / 1e7:.2f} crore BDT" if v >= 1e7 else f"{v / 1e5:.2f} lakh BDT"


def pick_tender(db) -> tuple[Tender | None, list[str]]:  # type: ignore[no-untyped-def]
    notes = []
    for egp_id, pdf in SAMPLE_PDFS.items():
        t = db.scalar(select(Tender).where(Tender.egp_tender_id == egp_id))
        if t is None:
            notes.append(f"{egp_id}: not in the database")
            continue
        if not (RAW / pdf).exists():
            notes.append(f"{egp_id}: PDF missing in data/raw")
            continue
        status = tender_status(t)
        domains = effective_domains(t)
        notes.append(f"{egp_id}: {status}, domains {domains or 'none'}")
        if status == "open" and in_matching_scope(domains):
            return t, notes
    return None, notes


def list_open(db) -> None:  # type: ignore[no-untyped-def]
    from app.domain.dates import utcnow

    rows = db.scalars(select(Tender).where(Tender.closing_at > utcnow()).order_by(Tender.closing_at.desc()).limit(3000))
    shown = 0
    for t in rows:
        domains = effective_domains(t)
        if any(d in ("Software", "IT Services") for d in domains):
            print(f"  {t.egp_tender_id}  closes {t.closing_at:%d %b %Y}  {', '.join(domains)}  | {t.canonical_title[:70]}")
            shown += 1
            if shown >= 15:
                break
    if not shown:
        print("  No open Software / IT Services tender found.")


def wait_for_extraction(db, doc_id: int, timeout: int = 90) -> TenderDocument:  # type: ignore[no-untyped-def]
    from app.workers.pdf_worker import run_one

    start = time.time()
    tried_here = False
    while True:
        db.rollback()  # end the read transaction so MySQL shows the worker's changes
        db.expire_all()
        doc = db.get(TenderDocument, doc_id)
        if doc.status in (DocumentStatus.EXTRACTED.value, DocumentStatus.FAILED.value):
            return doc
        if not tried_here and time.time() - start > 15 and doc.status == DocumentStatus.UPLOADED.value:
            print("  No worker picked the job up; processing it here.")
            tried_here = True
            run_one()
        if time.time() - start > timeout:
            return doc
        time.sleep(2)


def review_requirements(db, tender: Tender, admin: User) -> None:  # type: ignore[no-untyped-def]
    reqs = list(db.scalars(select(TenderRequirement).where(TenderRequirement.tender_id == tender.id).order_by(TenderRequirement.id)))
    for r in reqs:
        if r.review_status != ReviewStatus.PROPOSED.value:
            continue
        rtype = RequirementType(r.req_type)
        needs_value = rtype in MONEY_REQUIREMENTS or rtype == RequirementType.EXPERIENCE_YEARS
        status = ReviewStatus.REJECTED if needs_value and r.value_num is None else ReviewStatus.APPROVED
        requirement_service.update_requirement(db, r.id, admin, RequirementUpdate(review_status=status))
    db.expire_all()
    reqs = list(db.scalars(select(TenderRequirement).where(TenderRequirement.tender_id == tender.id).order_by(TenderRequirement.id)))
    for r in reqs:
        val = f" = {bdt(r.value_num) if RequirementType(r.req_type) in MONEY_REQUIREMENTS else r.value_num}" if r.value_num is not None else ""
        print(f"  [{r.review_status:<8}] {r.req_type:<17} {r.label[:70]}{val} (page {r.source_page or '-'})")
    if any(ReviewStatus(r.review_status) in REVIEWED_STATUSES for r in reqs):
        requirement_service.complete_set(db, tender.id, admin)
        print("  Requirement set marked COMPLETE.")
    else:
        print("  Nothing could be approved; complete the review in Requirement Review.")


def demo_company(db, settings) -> tuple[Company, User, bool]:  # type: ignore[no-untyped-def]
    from app.services import auth_service

    user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    if user is not None:
        return db.get(Company, user.company_id), user, False
    alphabet = string.ascii_letters + string.digits
    password = "".join(secrets.choice(alphabet) for _ in range(14)) + "a7"
    req = RegisterRequest(legal_name=DEMO_COMPANY, company_type="Private Limited Company", district="Dhaka", email=DEMO_EMAIL, password=password)
    session = auth_service.register_company(db, req, settings)
    CREDENTIALS_FILE.parent.mkdir(parents=True, exist_ok=True)
    CREDENTIALS_FILE.write_text(f"TenderIQ demo company (local only, do not commit)\nemail: {DEMO_EMAIL}\npassword: {password}\n", encoding="utf-8")
    user = session.user
    return db.get(Company, user.company_id), user, True


def fill_profile(db, c: Company, user: User, settings) -> None:  # type: ignore[no-untyped-def]
    storage = get_storage()
    company_service.update_details(
        db, c, user, CompanyDetailsUpdate(legal_name=DEMO_COMPANY, company_type="Private Limited Company", district="Dhaka", year_established=2012, domains=["Software", "IT Services"])
    )
    if not c.projects:
        company_service.add_project(db, c, user, CompanyProjectIn(title="Core banking MIS and web portal for a state-owned bank", domain_id="Software", contract_value_bdt=Decimal("30000000"), end_date=date(2025, 6, 30)))
        company_service.add_project(db, c, user, CompanyProjectIn(title="Network and data-centre support services", domain_id="IT Services", contract_value_bdt=Decimal("12000000"), end_date=date(2024, 12, 31)))
    if not any(f.fiscal_year == "2024-25" for f in c.financials):
        company_service.add_financial(db, c, user, CompanyFinancialIn(fiscal_year="2024-25", turnover_bdt=Decimal("100000000"), liquid_assets_bdt=Decimal("20000000")))
    have = {x.credential_type for x in c.credentials}
    creds = [
        (CredentialType.TRADE_LICENCE, "Trade Licence (DNCC)", date(2026, 7, 1), date(2027, 6, 30), FilePurpose.TRADE_LICENCE),
        (CredentialType.TAX_CERTIFICATE, "TIN / Income-tax return certificate 2025-26", date(2025, 11, 30), None, FilePurpose.TAX_CERTIFICATE),
        (CredentialType.VAT_REGISTRATION, "VAT registration (BIN)", date(2019, 1, 15), None, FilePurpose.VAT_REGISTRATION),
    ]
    purposes = company_service.uploaded_purposes(c)
    for ctype, name, issued, expires, purpose in creds:
        if ctype.value not in have:
            company_service.add_credential(db, c, user, CompanyCredentialIn(credential_type=ctype, name=name, issue_date=issued, expiry_date=expires))
        if purpose.value not in purposes:
            company_service.upload_document(db, c, user, io.BytesIO(PLACEHOLDER_PDF), f"demo_{purpose.value}.pdf", purpose.value, storage, settings)
    db.refresh(c)
    out = company_service.to_out(c)
    print(f"  {out.legal_name} | profile {out.profile_status} | domains {', '.join(out.domains)}")
    print(f"  projects {len(out.projects)}, financial years {len(out.financials)}, credentials {len(out.credentials)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--list-open", action="store_true", help="list open Software / IT Services tenders")
    parser.add_argument("--tender", help="e-GP tender ID to use")
    parser.add_argument("--pdf", help="tender notice PDF for --tender")
    args = parser.parse_args()
    if args.tender:
        if not args.pdf:
            print("Give the notice PDF with --pdf PATH.")
            return 1
        if not Path(args.pdf).expanduser().is_file():
            print(f"PDF not found: {Path(args.pdf).expanduser()}")
            print("Find it with:  mdfind -name notice_   (or: ls -t ~/Documents ~/Downloads | head)")
            return 1
        pdf_path = Path(args.pdf).expanduser().resolve()
        SAMPLE_PDFS.clear()
        SAMPLE_PDFS[args.tender] = str(pdf_path)  # RAW / absolute path -> absolute path
    settings = get_settings()

    with SessionLocal() as db:
        if args.list_open:
            line("Open Software / IT Services tenders (latest closing first)")
            list_open(db)
            return 0
        line("1. Tender")
        tender, notes = pick_tender(db)
        for n in notes:
            print("  " + n)
        if tender is None:
            print("No open, in-scope tender with a sample PDF. Pick one in Tender Management and upload its PDF by hand.")
            return 1
        print(f"  Using {tender.egp_tender_id} (internal id {tender.id}): {tender.canonical_title[:90]}")
        print(f"  {tender.organization} | closes {tender.closing_at:%d %b %Y %H:%M} | requirement set: {tender.requirement_set_status}")
        if args.dry_run:
            return 0
        admin = db.scalar(select(User).where(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).order_by(User.id))
        if admin is None:
            print("No administrator account. Create one with: python -m app.cli create-admin --email ...")
            return 1

        line("2. PDF upload and extraction")
        if tender.requirement_set_status == RequirementSetStatus.COMPLETE.value:
            print("  Requirement set already complete; skipping upload.")
        else:
            has_doc = db.scalar(select(TenderDocument).where(TenderDocument.tender_id == tender.id).order_by(TenderDocument.id.desc()))
            if has_doc is None:
                pdf = RAW / SAMPLE_PDFS[tender.egp_tender_id]
                with pdf.open("rb") as fh:
                    out = requirement_service.upload_tender_pdf(db, tender.id, admin, fh, pdf.name, get_storage(), settings)
                print(f"  Uploaded {pdf.name} as version {out.version_no}; waiting for the worker ...")
                doc = wait_for_extraction(db, int(out.id))
            else:
                doc = wait_for_extraction(db, has_doc.id) if has_doc.status in (DocumentStatus.UPLOADED.value, DocumentStatus.EXTRACTING.value) else has_doc
                print(f"  Document already uploaded ({doc.original_filename}, v{doc.version_no}).")
            print(f"  Extraction: {doc.status}, pages {doc.page_count}, method {doc.extraction_method}" + (f", note: {doc.error_message}" if doc.error_message else ""))
            if doc.status != DocumentStatus.EXTRACTED.value:
                print("  Extraction did not finish. Is `python -m app.cli worker` running?")
                return 1

            line("3. Requirement review")
            db.rollback()
            db.expire_all()
            review_requirements(db, db.get(Tender, tender.id), admin)

        line("4. Demo company account")
        company, user, created = demo_company(db, settings)
        print(f"  {'Created' if created else 'Reusing'} {DEMO_EMAIL} (company id {company.id})")
        print(f"  Password saved to {CREDENTIALS_FILE.relative_to(BACKEND)} (Git-ignored).")

        line("5. Company profile")
        fill_profile(db, company, user, settings)

        line("6. Eligibility check")
        db.rollback()
        db.expire_all()
        tender = db.get(Tender, tender.id)
        avail = match_service.availability(db, tender)
        if not avail.available:
            print(f"  Not available: {avail.message}")
        else:
            res = match_service.check_eligibility(db, db.get(Company, company.id), user, tender.id)
            print(f"  RESULT: {res.label.upper()} - {res.summary}")
            for ch in res.checks:
                print(f"   - {ch.outcome:<10} {ch.requirement_label[:60]} | {ch.explanation[:90]}")

        line("7. Who usually wins")
        ins = award_service.tender_insights(db, tender)
        if ins.typical_value:
            print(f"  Typical value: {bdt(ins.typical_value.p25)} - {bdt(ins.typical_value.p75)} (median {bdt(ins.typical_value.median)})")
        for w in ins.frequent_winners[:5]:
            print(f"   - {w.name[:55]:<55} {w.contracts} contract(s), {bdt(w.total_value_bdt)}")
        print(f"  Similar past awards: {len(ins.similar_awards)}. {ins.note}")

        line("8. TiQO")
        for q in (f"{tender.egp_tender_id} e ami eligible?", "Who usually wins software tenders?"):
            r = chat_service.answer(db, user, q)
            print(f"  Q: {q}\n  A ({r.intent}): {r.reply[:400]}\n")

        line("Done")
        print(f"  Sign in at http://localhost:5173 as {DEMO_EMAIL} (password in the file above) and open tender {tender.egp_tender_id}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
