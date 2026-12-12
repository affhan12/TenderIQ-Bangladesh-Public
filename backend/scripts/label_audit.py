"""Why does a tender have its domains? Prints full title, label source and the keywords that matched.

    python -m scripts.label_audit 1359545 1364175          # specific e-GP IDs
    python -m scripts.label_audit --open --domain Software  # every open tender in a domain
    python -m scripts.label_audit --set 1359545 "Laboratory & Scientific Equipment"   # admin correction
"""

from __future__ import annotations

import argparse

from sqlalchemy import select

from app.core.database import SessionLocal
from app.domain.dates import utcnow
from app.domain.keyword_rules import default_rules
from app.models import Tender
from app.services.tender_service import effective_domains


def show(t: Tender) -> None:
    rules = default_rules()
    sources = sorted({(d.source, d.domain) for d in t.domains})
    print(f"\n{t.egp_tender_id} | {t.closing_at:%d %b %Y} | effective: {', '.join(effective_domains(t)) or '-'}")
    print(f"  title: {t.canonical_title}")
    print(f"  labels: {', '.join(f'{d}({s})' for s, d in sources) or '-'}")
    for m in rules.match(t.canonical_title):
        print(f"  rule  {m.domain}: {', '.join(m.keywords)}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("ids", nargs="*")
    p.add_argument("--open", action="store_true")
    p.add_argument("--domain")
    p.add_argument("--unclassified", action="store_true", help="titles of tenders with no effective domain, one per line")
    p.add_argument("--set", nargs=2, action="append", metavar=("EGP_ID", "DOMAIN"), help="set the administrator domain (same as Tender Management)")
    a = p.parse_args()
    with SessionLocal() as db:
        if a.set:
            from app.domain.constants import DOMAINS, UserRole
            from app.models import User
            from app.services.admin_service import set_tender_domain

            admin = db.scalar(select(User).where(User.role == UserRole.ADMIN.value, User.is_active.is_(True)).order_by(User.id))
            for egp_id, domain in a.set:
                if domain not in DOMAINS:
                    print(f"{egp_id}: unknown domain {domain!r}")
                    continue
                t = db.scalar(select(Tender).where(Tender.egp_tender_id == egp_id))
                if t is None:
                    print(f"{egp_id}: not found")
                    continue
                set_tender_domain(db, t.id, domain, admin)
                db.refresh(t)
                show(t)
            return
        if a.ids:
            for t in db.scalars(select(Tender).where(Tender.egp_tender_id.in_(a.ids))):
                show(t)
            return
        if a.unclassified:
            n = 0
            for t in db.scalars(select(Tender).order_by(Tender.id)):
                if not effective_domains(t):
                    print(f"{t.egp_tender_id}\t{t.canonical_title}")
                    n += 1
            print(f"# {n} unclassified")
            return
        stmt = select(Tender)
        if a.open:
            stmt = stmt.where(Tender.closing_at > utcnow())
        n = 0
        for t in db.scalars(stmt.order_by(Tender.closing_at.desc())):
            if a.domain and a.domain not in effective_domains(t):
                continue
            show(t)
            n += 1
        print(f"\n{n} tender(s)")


if __name__ == "__main__":
    main()
