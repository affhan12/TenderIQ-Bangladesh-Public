"""One-time, guarded import of the approved e-GP dataset.

    python scripts/guarded_import.py            # checks, imports, verifies
    python scripts/guarded_import.py --check     # checks only, writes nothing

The import only runs when ALL of these hold; otherwise it stops without writing:
  * the released domain model is loaded and its SHA-256 is verified;
  * the CSV still gives exactly the approved dry-run figures;
  * no tender from the file is in the database yet and this file was never imported.
The import itself is one transaction (all or nothing) and never overwrites existing tenders.
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import func, select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal  # noqa: E402
from app.domain.constants import UserRole  # noqa: E402
from app.domain.csv_import import parse_tender_csv  # noqa: E402
from app.domain.dates import utcnow  # noqa: E402
from app.models import ImportBatch, Tender, TenderDomain, TenderSourceRecord, User  # noqa: E402
from app.services import import_service  # noqa: E402
from app.services.classification_service import get_classifier  # noqa: E402

CSV = Path(__file__).resolve().parents[1] / "data" / "tender_list_bangladesh.csv"
APPROVED = {"total_rows": 11117, "valid_rows": 11116, "unique_tender_ids": 10582, "duplicate_ids_in_file": 534, "title_conflicts": 23, "already_in_database": 0, "new_tenders": 10582}


def stop(msg: str) -> None:
    print(f"STOPPED: {msg}\nNothing was written to the database.")
    raise SystemExit(1)


def counts(db) -> dict[str, object]:
    by_source = dict(db.execute(select(TenderDomain.source, func.count()).group_by(TenderDomain.source)).tuples().all())
    now = utcnow()
    return {
        "tenders": db.scalar(select(func.count(Tender.id))),
        "open_tenders": db.scalar(select(func.count(Tender.id)).where(Tender.closing_at > now)),
        "tender_source_records": db.scalar(select(func.count(TenderSourceRecord.id))),
        "tender_domains_by_source": by_source,
        "import_batches": db.scalar(select(func.count(ImportBatch.id))),
    }


def main() -> None:
    check_only = "--check" in sys.argv
    clf, status = get_classifier()
    sha_ok = status.loaded and status.sha256_expected and status.sha256_actual == status.sha256_expected
    print(f"1. Model: loaded={status.loaded} sha256_verified={bool(sha_ok)} sklearn={status.sklearn_runtime} (trained {status.sklearn_trained})")
    if not (clf and sha_ok):
        stop(f"the released model is not loaded/verified ({status.error})")

    parsed = parse_tender_csv(CSV.read_bytes(), CSV.name)
    with SessionLocal() as db:
        p = import_service.preview(db, parsed)
        actual = {k: getattr(p, k) for k in APPROVED}
        print("2. Dry-run:", actual, "| invalid rows:", [(r.row, r.reason) for r in p.invalid_rows])
        diff = {k: (APPROVED[k], actual[k]) for k in APPROVED if APPROVED[k] != actual[k]}
        if diff:
            stop(f"dry-run differs from the approved figures (approved, actual): {diff}")
        if p.already_imported_file:
            stop("this exact file has already been imported")
        print("3. Database before:", counts(db))
        if check_only:
            print("Check only: all conditions met. Run without --check to import.")
            return
        admin = db.scalar(select(User).where(User.role == UserRole.ADMIN.value).order_by(User.id).limit(1))
        print("4. Importing (one transaction; model suggestions are added for new tenders)…")
        result = import_service.run_import(db, parsed, admin, classify=True)
        print("   Result:", result.model_dump())
        after = counts(db)
        print("5. Database after:", after)
        ok = after["tenders"] == 10582 and after["tender_source_records"] == 11116 and result.inserted == 10582 and result.model_status == "ok"
        print("VERIFIED: 10,582 tenders and 11,116 source records stored." if ok else "WARNING: counts differ from expectations, see above.")


if __name__ == "__main__":
    main()
