"""Command-line tools.

python -m app.cli create-admin --email admin@example.com      # password prompted, never echoed
python -m app.cli import-tenders path/to/tenders.csv [--dry-run] [--no-classify]
python -m app.cli classify-tenders                             # add model suggestions where missing
python -m app.cli worker [--once]
python -m app.cli check-db
python -m app.cli scrape-egp [--dry-run] [--max-pages N]           # collect new tenders from e-GP (daily job)
python -m app.cli scrape-history [--limit N]                       # last scraper runs
python -m app.cli apply-keyword-rules [--dry-run] [--prune]         # label scraped tenders again after the keyword list grows
python -m app.cli import-awards path/to/egp_awards_clean.csv [--dry-run]  # e-GP contract awards (eContracts list)
python -m app.cli send-notifications [--dry-run]                   # e-mail digest (SMTP, or .eml files in storage/private/outbox)
"""

from __future__ import annotations

import argparse
import dataclasses
import getpass
import json
import os
import sys
from pathlib import Path

from sqlalchemy import select

from app.core.config import get_settings
from app.core.logging import configure_logging


def _create_admin(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.schemas.auth import _password_rules
    from app.services.auth_service import create_admin

    password = os.environ.get("TENDERIQ_ADMIN_PASSWORD") if args.password_from_env else None
    if password is None:
        password = getpass.getpass("Admin password: ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 1
    try:
        _password_rules(password)
    except ValueError as exc:
        print(f"Password rejected: {exc}", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        user = create_admin(db, args.email, password)
    print(f"Administrator created: {user.email} (id {user.id})")
    return 0


def _import(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.domain.csv_import import parse_tender_csv
    from app.services import import_service

    path = Path(args.csv)
    parsed = parse_tender_csv(path.read_bytes(), path.name)
    with SessionLocal() as db:
        preview = import_service.preview(db, parsed)
        print(json.dumps(preview.model_dump(by_alias=True, exclude={"sample", "invalid_rows"}), indent=2, default=str))
        if args.dry_run or not preview.can_import:
            return 0 if preview.can_import else 1
        if preview.already_imported_file and not args.allow_reimport:
            print("This exact file was already imported. Use --allow-reimport to process it again.", file=sys.stderr)
            return 1
        result = import_service.run_import(db, parsed, None, classify=not args.no_classify)
    print(json.dumps(result.model_dump(by_alias=True), indent=2, default=str))
    return 0


def _classify(_args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.models import Tender, TenderDomain
    from app.services.classification_service import add_model_labels, get_classifier

    clf, status = get_classifier()
    if clf is None:
        print(f"Domain model unavailable: {status.error}", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        labelled = select(TenderDomain.tender_id).where(TenderDomain.source == "model")
        tenders = list(db.scalars(select(Tender).where(Tender.id.not_in(labelled))))
        added = add_model_labels(db, tenders, clf)
        db.commit()
    print(f"Model suggestions added for {added} label(s) across {len(tenders)} tender(s).")
    return 0


def _worker(args: argparse.Namespace) -> int:
    from app.workers.pdf_worker import run_forever, run_one

    if args.once:
        while run_one():
            pass
        return 0
    run_forever()
    return 0


def _scrape(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.scraping.egp_client import EgpClient, EgpFetchError
    from app.services.scrape_service import run_scrape

    settings = get_settings()
    client = EgpClient(base_url=args.base_url or settings.egp_base_url, delay_seconds=settings.egp_request_delay_seconds)
    with SessionLocal() as db:
        try:
            summary = run_scrape(db, client, settings=settings, dry_run=args.dry_run, classify=not args.no_classify, max_pages=args.max_pages)
        except EgpFetchError as exc:
            print(f"e-GP portal could not be read: {exc}", file=sys.stderr)
            return 2
    print(json.dumps(dataclasses.asdict(summary), indent=2, default=str))
    print(f"Requests sent to e-GP: {client.requests_made}")
    return 0


def _scrape_history(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.models import ScrapeRun

    with SessionLocal() as db:
        runs = list(db.scalars(select(ScrapeRun).order_by(ScrapeRun.started_at.desc(), ScrapeRun.id.desc()).limit(args.limit)))
    if not runs:
        print("No scraper runs yet.")
    for r in runs:
        print(
            f"#{r.id} {r.started_at:%Y-%m-%d %H:%M} UTC  {r.status:<9}  pages {r.pages_fetched:>3}  new {r.new_tenders:>4}  "
            f"unclassified {r.unclassified:>3}  updated {r.updated_tenders:>3}  unreadable {r.invalid_rows:>2}  stop {r.stop_reason or '-'}"
            + (f"  error: {r.error_message}" if r.error_message else "")
        )
    return 0


def _apply_rules(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.services.scrape_service import apply_keyword_rules

    with SessionLocal() as db:
        summary = apply_keyword_rules(db, dry_run=args.dry_run, prune=args.prune)
    print(json.dumps(dataclasses.asdict(summary), indent=2))
    return 0


def _notify(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.services.notification_service import run

    with SessionLocal() as db:
        out = run(db, get_settings(), dry_run=args.dry_run)
    print(json.dumps(out.model_dump(by_alias=True), indent=2))
    return 0


def _import_awards(args: argparse.Namespace) -> int:
    from app.core.database import SessionLocal
    from app.domain.awards import parse_award_csv
    from app.services import award_service

    path = Path(args.csv)
    try:
        parsed = parse_award_csv(path.read_bytes())
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    with SessionLocal() as db:
        result = award_service.import_awards(db, parsed, path.name, dry_run=args.dry_run)
    print(json.dumps(result.model_dump(by_alias=True), indent=2))
    for line, reason in parsed.invalid[:10]:
        print(f"line {line}: {reason}", file=sys.stderr)
    return 0


def _check_db(_args: argparse.Namespace) -> int:
    from app.core.check_db import main

    return main()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.cli", description="TenderIQ Bangladesh administration commands")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("create-admin", help="Create an administrator account (the only way to create admins)")
    a.add_argument("--email", required=True)
    a.add_argument("--password-from-env", action="store_true", help="Read the password from TENDERIQ_ADMIN_PASSWORD instead of prompting")
    a.set_defaults(func=_create_admin)
    i = sub.add_parser("import-tenders", help="Preview and import an e-GP tender CSV")
    i.add_argument("csv")
    i.add_argument("--dry-run", action="store_true")
    i.add_argument("--no-classify", action="store_true", help="Skip model domain suggestions")
    i.add_argument("--allow-reimport", action="store_true")
    i.set_defaults(func=_import)
    c = sub.add_parser("classify-tenders", help="Add model domain suggestions to tenders without them")
    c.set_defaults(func=_classify)
    w = sub.add_parser("worker", help="Run the PDF extraction worker")
    w.add_argument("--once", action="store_true", help="Process queued jobs and exit")
    w.set_defaults(func=_worker)
    s = sub.add_parser("scrape-egp", help="Collect new tenders from the public e-GP search (run daily)")
    s.add_argument("--dry-run", action="store_true", help="Read the portal and write a snapshot CSV, but change nothing in the database")
    s.add_argument("--max-pages", type=int, default=None, help="Override EGP_MAX_PAGES for this run")
    s.add_argument("--base-url", default=None, help="Override EGP_BASE_URL")
    s.add_argument("--no-classify", action="store_true", help="Skip model domain suggestions")
    s.set_defaults(func=_scrape)
    h = sub.add_parser("scrape-history", help="Show the latest scraper runs")
    h.add_argument("--limit", type=int, default=10)
    h.set_defaults(func=_scrape_history)
    k = sub.add_parser("apply-keyword-rules", help="Add missing keyword-rule labels to scraped tenders (only adds labels)")
    k.add_argument("--dry-run", action="store_true", help="Show what would be added without changing the database")
    k.add_argument("--prune", action="store_true", help="Also remove keyword-rule labels the current rules no longer give")
    k.set_defaults(func=_apply_rules)
    aw = sub.add_parser("import-awards", help="Import e-GP contract awards (CSV from the award notebook); known awards are skipped")
    aw.add_argument("csv")
    aw.add_argument("--dry-run", action="store_true", help="Count new and known awards without changing the database")
    aw.set_defaults(func=_import_awards)
    n = sub.add_parser("send-notifications", help="E-mail digest: deadline reminders, new tenders, recommendations")
    n.add_argument("--dry-run", action="store_true", help="Count e-mails without sending or recording anything")
    n.set_defaults(func=_notify)
    d = sub.add_parser("check-db", help="Check the database connection")
    d.set_defaults(func=_check_db)
    return p


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    configure_logging(settings.log_level, json_output=False)
    args = build_parser().parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
