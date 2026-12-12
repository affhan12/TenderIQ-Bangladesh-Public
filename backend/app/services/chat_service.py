"""Chatbot answers built from the database (no LLM, no external service).

Flow for one message: intent (``app.chat.intent_model``) -> entities (``app.chat.entities``) ->
an answer from the same services the web pages use -> stored in ``chat_messages``.
TiQO understands questions in English, Banglish and Bangla but always answers in English
(a professional, consistent tone across the product).
Every figure in a reply comes from the database; the bot never invents tender facts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.chat.entities import Entities, extract
from app.chat.intent_model import FALLBACK, IntentModel, default_model
from app.core.config import get_settings
from app.domain.constants import REVIEWED_STATUSES, DomainSource, JobStatus, RequirementSetStatus, ReviewStatus, UserRole
from app.domain.dates import DHAKA, utcnow
from app.domain.keyword_rules import default_rules
from app.models import ChatMessage, Company, Job, ScrapeRun, Tender, TenderDomain, TenderRequirement, User
from app.schemas.chat import ChatHistoryItem, ChatLink, ChatReplyOut, ChatSuggestionsOut
from app.schemas.tender import TenderBrief, TenderOut

from . import award_service, engagement_service, match_service, self_review_service, tracking_service, verification_service
from .tender_service import build_query, dhaka_day_bounds, effective_domains, tender_status, to_brief

EGP_URL = "https://www.eprocure.gov.bd"
MAX_ITEMS = 5
#: Upper bound on open tenders of one domain checked against the title keywords.
SEARCH_SCAN = 2000
#: Keywords too generic to show a tender for a domain on their own (e.g. "Grid Power Evacuation
#: System Development Project" is power work, not software). They still count with another keyword.
WEAK_KEYWORDS = frozenset({"system development", "system integration"})
NOTICE = {
    "en": "Chats are saved to improve the assistant. Answers come from TenderIQ data; eligibility results are preliminary.",
    "bn": "সহকারীকে উন্নত করতে চ্যাট সংরক্ষণ করা হয়। উত্তর TenderIQ-এর ডেটা থেকে আসে; যোগ্যতার ফলাফল প্রাথমিক।",
}
SUGGESTIONS = {
    UserRole.COMPANY_USER.value: [
        "Show open software tenders",
        "Which tenders close this week?",
        "How many new tenders were published today?",
        "Which tenders should I bid for?",
        "Show my saved tenders",
        "Who usually wins software tenders?",
        "Is my company verified?",
        "How do I apply for a tender?",
    ],
    UserRole.ADMIN.value: [
        "How many requirement reviews are pending?",
        "How many companies are waiting for verification?",
        "What is the status of the daily scraper?",
        "How many new tenders were published today?",
        "Which tenders close this week?",
        "Show open hardware tenders",
        "Who usually wins software tenders?",
    ],
}
#: Example question shown for "did you mean ..." when the bot is unsure.
EXAMPLE = {
    "search_tenders": "Show open software tenders",
    "tender_deadline": "What is the deadline of tender 1376331?",
    "tender_details": "Show the details of tender 1376331",
    "closing_soon": "Which tenders close this week?",
    "new_tenders": "How many new tenders were published today?",
    "my_eligibility": "Am I eligible for tender 1376331?",
    "required_documents": "What documents are required for tender 1376331?",
    "my_tracked": "Show my saved tenders",
    "how_to_apply": "How do I apply for a tender?",
    "faq_labels": "What does Possibly Relevant mean?",
    "market_winners": "Who usually wins software tenders?",
    "admin_pending_reviews": "How many requirement reviews are pending?",
    "admin_scraper_status": "What is the status of the daily scraper?",
    "help": "What can you do?",
    "recommend_tenders": "Which tenders should I bid for?",
    "verification": "Is my company verified?",
    "bid_checklist": "What is left in my bid checklist for 1362757?",
    "eligibility_help": "Why is the eligibility check not available?",
    "account_help": "I forgot my password",
}
ADMIN_INTENTS = {"admin_pending_reviews", "admin_scraper_status"}
COMPANY_INTENTS = {"my_eligibility", "my_tracked", "recommend_tenders", "bid_checklist"}
LABEL_TEXT = {
    "relevant": ("Relevant", "প্রাসঙ্গিক (Relevant)"),
    "possibly_relevant": ("Possibly Relevant", "সম্ভবত প্রাসঙ্গিক (Possibly Relevant)"),
    "not_eligible": ("Not Eligible (preliminary)", "যোগ্য নয় — প্রাথমিক (Not Eligible)"),
}


@dataclass
class Answer:
    text: str
    tenders: list[TenderBrief] = field(default_factory=list)
    link: ChatLink | None = None


def _t(e: Entities, en: str, bn: str) -> str:
    """Reply text. TiQO always answers in English (decided 6 Dec 2026); the Bangla wording is kept
    alongside so a Bangla reply mode can be switched back on in one place if ever wanted."""
    return en


def _when(value: datetime) -> str:
    local = value.replace(tzinfo=UTC).astimezone(DHAKA)
    return local.strftime("%d %b %Y, %H:%M")


def _days_left(closing: datetime, now: datetime) -> int:
    return max(0, (closing - now).days)


def _find_tender(db: Session, egp_or_internal_id: str) -> Tender | None:
    tender = db.scalar(select(Tender).where(Tender.egp_tender_id == egp_or_internal_id))
    if tender is None and egp_or_internal_id.isdigit():
        tender = db.get(Tender, int(egp_or_internal_id))
    return tender


def to_brief_from_out(t: TenderOut) -> TenderBrief:
    return TenderBrief(id=t.id, egp_tender_id=t.egp_tender_id, title=t.title, organization=t.organization, closing_at=t.closing_at, status=t.status, domains=t.domains)


def _need_id(e: Entities) -> Answer:
    return Answer(_t(e, "Which tender? Please write its e-GP tender ID, for example: 1376331 er deadline kobe?", "কোন টেন্ডার? e-GP টেন্ডার আইডি লিখুন, যেমন: 1376331 এর ডেডলাইন কবে?"))


def _not_found(e: Entities, tid: str) -> Answer:
    return Answer(_t(e, f"Tender {tid} was not found in TenderIQ. Please check the ID; only tenders collected by TenderIQ are available.", f"TenderIQ-এ {tid} টেন্ডারটি পাইনি। আইডি দেখে নিন; শুধু TenderIQ-এর সংগ্রহ করা টেন্ডারগুলো জানা আছে।"))


def _list(db: Session, stmt, order) -> tuple[int, list[TenderBrief]]:  # type: ignore[no-untyped-def]
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(stmt.order_by(*order).limit(MAX_ITEMS)).all()
    return total, [to_brief(t) for t in rows]


# --- intents -----------------------------------------------------------------------------------


def _greeting(db: Session, user: User, e: Entities) -> Answer:
    return Answer(_t(e, "Welcome. This is TiQO, the TenderIQ assistant. Questions may be asked in English, Banglish or Bangla; replies are given in English. TiQO can find tenders, deadlines and requirements, and show eligibility results. Please select one of the questions below to begin.", "আসসালামু আলাইকুম! আমি টিকো, TenderIQ-এর সহকারী। আমি টেন্ডার, ডেডলাইন আর শর্ত খুঁজে দিতে এবং যোগ্যতার ফলাফল দেখাতে পারি। নিচের প্রশ্নগুলো চেষ্টা করুন।"))


def _help(db: Session, user: User, e: Entities) -> Answer:
    if user.role == UserRole.ADMIN.value:
        en = "I can: search open tenders by domain or name, give deadlines and details by tender ID, list tenders closing soon or published today, count pending requirement reviews and company review requests, list companies waiting for verification, report the daily scraper, and show who won similar contracts on e-GP."
        bn = "আমি পারি: domain বা নাম দিয়ে খোলা টেন্ডার খোঁজা, টেন্ডার আইডি দিয়ে ডেডলাইন ও বিস্তারিত, শীঘ্রই শেষ বা আজ প্রকাশিত টেন্ডার, বাকি রিভিউয়ের হিসাব, দৈনিক স্ক্র্যাপারের অবস্থা, আর e-GP-তে একই ধরনের কাজ আগে কে জিতেছে।"
    else:
        en = "I can: search open tenders by domain or name, give deadlines, details and requirements by tender ID, list tenders closing soon or published today, show your eligibility result and your saved tenders, show who usually wins similar contracts, recommend tenders for you, show your bid checklist and verification status, and explain how to apply. I remember the last tender we talked about."
        bn = "আমি পারি: domain বা নাম দিয়ে খোলা টেন্ডার খোঁজা, টেন্ডার আইডি দিয়ে ডেডলাইন, বিস্তারিত ও শর্ত, শীঘ্রই শেষ বা আজ প্রকাশিত টেন্ডার, আপনার যোগ্যতার ফলাফল ও সেভ করা টেন্ডার, একই ধরনের কাজ সাধারণত কে জেতে, আপনার জন্য টেন্ডার সাজেস্ট করা, বিড চেকলিস্ট ও যাচাইয়ের অবস্থা, আর কীভাবে আবেদন করবেন। শেষ যে টেন্ডার নিয়ে কথা হয়েছে সেটা আমি মনে রাখি।"
    return Answer(_t(e, en, bn))


def _search(db: Session, user: User, e: Entities) -> Answer:
    stmt = build_query(domain=e.domain, q=e.search_term, status="open")
    if e.domain:
        return _search_domain(db, e, stmt)
    total, items = _list(db, stmt, (Tender.closing_at.asc(), Tender.id.asc()))
    what = f'"{e.search_term}"' if e.search_term else ""
    if not total:
        return Answer(_t(e, f"No open {what} tenders found.".replace("  ", " "), f"কোনো খোলা {what} টেন্ডার পাওয়া যায়নি।".replace("  ", " ")))
    shown = min(total, MAX_ITEMS)
    return Answer(_t(e, f"{total} open {what} tenders. The {shown} closing soonest:".replace("  ", " "), f"{total}টি খোলা {what} টেন্ডার। সবচেয়ে আগে শেষ হবে এমন {shown}টি:".replace("  ", " ")), items)


def _title_supports(rules, title: str, domain: str) -> bool:  # type: ignore[no-untyped-def]
    for m in rules.match(title):
        if m.domain == domain and any(k.lower() not in WEAK_KEYWORDS for k in m.keywords):
            return True
    return False


def _search_domain(db: Session, e: Entities, stmt) -> Answer:  # type: ignore[no-untyped-def]
    """Domain search that shows only tenders whose title supports the domain.

    Collection labels come from the e-GP keyword search, which also matches text outside the
    title, so many tenders labelled e.g. Software are not software work. A tender is listed when
    its title matches that domain's keyword rules; the rest are only counted.
    """
    domain = e.domain
    rows = db.scalars(stmt.order_by(Tender.closing_at.asc(), Tender.id.asc()).limit(SEARCH_SCAN)).all()
    if not rows:
        return Answer(_t(e, f"No open {domain} tenders found.", f"কোনো খোলা {domain} টেন্ডার পাওয়া যায়নি।"))
    rules = default_rules()
    titled = [t for t in rows if _title_supports(rules, t.canonical_title, domain)]
    other = len(rows) - len(titled)
    if not titled:
        shown = min(len(rows), MAX_ITEMS)
        return Answer(
            _t(
                e,
                f"{len(rows)} open tenders carry the {domain} label from the e-GP keyword search, but none of their titles mention {domain}. The {shown} closing soonest:",
                f"e-GP-এর keyword search অনুযায়ী {len(rows)}টি খোলা টেন্ডারে {domain} label আছে, কিন্তু কোনোটির শিরোনামে {domain}-এর উল্লেখ নেই। সবচেয়ে আগে শেষ হবে এমন {shown}টি:",
            ),
            [to_brief(t) for t in rows[:MAX_ITEMS]],
        )
    shown = min(len(titled), MAX_ITEMS)
    en = f"{len(titled)} open {domain} tenders. The {shown} closing soonest:"
    bn = f"{len(titled)}টি খোলা {domain} টেন্ডার। সবচেয়ে আগে শেষ হবে এমন {shown}টি:"
    if other:
        en += f"\n({other} more are labelled {domain} only because the e-GP keyword search returned them; their titles do not mention {domain}, so they are not listed.)"
        bn += f"\n(আরও {other}টি টেন্ডার শুধু e-GP-এর keyword search-এর কারণে {domain} label পেয়েছে; শিরোনামে {domain}-এর উল্লেখ নেই, তাই দেখানো হয়নি।)"
    return Answer(_t(e, en, bn), [to_brief(t) for t in titled[:MAX_ITEMS]])


def _deadline(db: Session, user: User, e: Entities) -> Answer:
    if not e.tender_ids:
        return _need_id(e)
    tender = _find_tender(db, e.tender_ids[0])
    if tender is None:
        return _not_found(e, e.tender_ids[0])
    now = utcnow()
    when = _when(tender.closing_at)
    if tender.closing_at <= now:
        return Answer(_t(e, f"Tender {tender.egp_tender_id} closed on {when} (Dhaka time).", f"টেন্ডার {tender.egp_tender_id} বন্ধ হয়েছে {when}-এ (ঢাকা সময়)।"), [to_brief(tender)])
    left = _days_left(tender.closing_at, now)
    return Answer(_t(e, f"Tender {tender.egp_tender_id} closes on {when} (Dhaka time) — {left} day(s) left.", f"টেন্ডার {tender.egp_tender_id} শেষ হবে {when}-এ (ঢাকা সময়) — আর {left} দিন বাকি।"), [to_brief(tender)])


def _details(db: Session, user: User, e: Entities) -> Answer:
    if not e.tender_ids:
        return _need_id(e)
    tender = _find_tender(db, e.tender_ids[0])
    if tender is None:
        return _not_found(e, e.tender_ids[0])
    domains = ", ".join(effective_domains(tender)) or _t(e, "unclassified", "শ্রেণিহীন")
    status = tender.portal_status or tender_status(tender)
    en = (
        f"{tender.canonical_title}\nOrganisation: {tender.organization}\nMethod: {tender.procurement_method}"
        f"{' · ' + tender.tender_type if tender.tender_type else ''}\nPublished: {_when(tender.published_at)} · Closing: {_when(tender.closing_at)}\nStatus: {status} · Domain: {domains}"
    )
    bn = (
        f"{tender.canonical_title}\nপ্রতিষ্ঠান: {tender.organization}\nপদ্ধতি: {tender.procurement_method}"
        f"{' · ' + tender.tender_type if tender.tender_type else ''}\nপ্রকাশ: {_when(tender.published_at)} · শেষ: {_when(tender.closing_at)}\nঅবস্থা: {status} · ডোমেইন: {domains}"
    )
    return Answer(_t(e, en, bn), [to_brief(tender)])


def _closing_soon(db: Session, user: User, e: Entities) -> Answer:
    now = utcnow()
    days = 7 if e.days is None else e.days
    end = dhaka_day_bounds(datetime.now(UTC).astimezone(DHAKA).date())[1] if days == 0 else now + timedelta(days=days)
    stmt = build_query(domain=e.domain, status="open").where(Tender.closing_at <= end)
    total, items = _list(db, stmt, (Tender.closing_at.asc(), Tender.id.asc()))
    span_en = "today" if days == 0 else f"in the next {days} day(s)"
    span_bn = "আজ" if days == 0 else f"আগামী {days} দিনে"
    what = f"{e.domain} " if e.domain else ""
    if not total:
        return Answer(_t(e, f"No open {what}tenders close {span_en}.", f"{span_bn} কোনো খোলা {what}টেন্ডার শেষ হচ্ছে না।"))
    return Answer(_t(e, f"{total} open {what}tenders close {span_en}. Soonest first:", f"{span_bn} {total}টি খোলা {what}টেন্ডার শেষ হবে। আগে যেগুলো শেষ হবে:"), items)


def _new_tenders(db: Session, user: User, e: Entities) -> Answer:
    today = datetime.now(UTC).astimezone(DHAKA).date()
    days = 0 if e.days is None else e.days
    start = dhaka_day_bounds(today - timedelta(days=days))[0]
    stmt = build_query(domain=e.domain).where(Tender.published_at >= start)
    total, items = _list(db, stmt, (Tender.published_at.desc(), Tender.id.desc()))
    span_en = "today" if days == 0 else f"in the last {days + 1} days"
    span_bn = "আজ" if days == 0 else f"গত {days + 1} দিনে"
    what = f"{e.domain} " if e.domain else ""
    last = db.scalar(select(ScrapeRun).where(ScrapeRun.status == "succeeded").order_by(ScrapeRun.started_at.desc()).limit(1))
    note_en = f" (last collection from e-GP: {_when(last.started_at)})" if last else ""
    note_bn = f" (e-GP থেকে শেষ সংগ্রহ: {_when(last.started_at)})" if last else ""
    if not total:
        return Answer(_t(e, f"No new {what}tenders published {span_en}{note_en}.", f"{span_bn} কোনো নতুন {what}টেন্ডার প্রকাশিত হয়নি{note_bn}।"))
    return Answer(_t(e, f"{total} {what}tenders published {span_en}{note_en}. Newest:", f"{span_bn} {total}টি {what}টেন্ডার প্রকাশিত হয়েছে{note_bn}। সবচেয়ে নতুনগুলো:"), items)


def _eligibility(db: Session, user: User, e: Entities) -> Answer:
    if not e.tender_ids:
        return _need_id(e)
    tender = _find_tender(db, e.tender_ids[0])
    if tender is None:
        return _not_found(e, e.tender_ids[0])
    company = db.get(Company, user.company_id)
    assert company is not None
    results = match_service.latest_results(db, company, tender.id)
    if not results:
        avail = match_service.availability(db, tender, company, verified=verification_service.is_verified(company, get_settings()))
        if not avail.available:
            reason = {
                "out_of_scope_domain": ("This tender has no domain yet; an administrator must set one first.", "এই টেন্ডারের এখনো কোনো ডোমেইন নেই; আগে অ্যাডমিনকে ডোমেইন ঠিক করতে হবে।"),
                "tender_closed": ("This tender has closed.", "এই টেন্ডারটি বন্ধ হয়ে গেছে।"),
                "company_not_verified": (
                    "Your company is not verified yet. Upload your trade licence and TIN certificate under Documents; an administrator will review them.",
                    "আপনার কোম্পানি এখনো যাচাই হয়নি। Documents-এ ট্রেড লাইসেন্স আর TIN সার্টিফিকেট আপলোড করুন; অ্যাডমিন সেগুলো যাচাই করবেন।",
                ),
                "requirements_not_reviewed": (
                    "The administrator has not finished reviewing this tender's requirements yet. On the tender page you can upload the tender PDF and review the requirements yourself, or request a review.",
                    "অ্যাডমিন এখনো এই টেন্ডারের শর্তগুলো রিভিউ শেষ করেননি। টেন্ডারের পাতায় আপনি নিজে PDF আপলোড করে শর্তগুলো রিভিউ করতে পারেন, অথবা অ্যাডমিনকে রিভিউয়ের অনুরোধ পাঠাতে পারেন।",
                ),
            }.get(avail.reason or "", (avail.message or "Not available.", avail.message or "এখন সম্ভব নয়।"))
            return Answer(_t(e, f"No eligibility result for {tender.egp_tender_id}: {reason[0]}", f"{tender.egp_tender_id}-এর যোগ্যতার ফলাফল নেই: {reason[1]}"), [to_brief(tender)])
        results = [match_service.check_eligibility(db, company, user, tender.id)]
    r = results[0]
    label_en, label_bn = LABEL_TEXT.get(r.label, (r.label, r.label))
    problems = [c for c in r.checks if c.mandatory and c.outcome in ("fail", "missing", "unverified")]
    lines = "".join(f"\n• {c.requirement_label}: {c.outcome}" for c in problems[:6])
    en = f"Tender {tender.egp_tender_id}: {label_en}. {r.summary}{lines}\nPreliminary — confirm against the official tender document."
    bn = f"টেন্ডার {tender.egp_tender_id}: {label_bn}। {r.summary}{lines}\nপ্রাথমিক ফলাফল — অফিসিয়াল টেন্ডার ডকুমেন্টের সাথে মিলিয়ে নিন।"
    return Answer(_t(e, en, bn), [to_brief(tender)])


def _documents(db: Session, user: User, e: Entities) -> Answer:
    if not e.tender_ids:
        return _need_id(e)
    tender = _find_tender(db, e.tender_ids[0])
    if tender is None:
        return _not_found(e, e.tender_ids[0])
    reviewed = [s.value for s in REVIEWED_STATUSES]
    rows = db.scalars(select(TenderRequirement).where(TenderRequirement.tender_id == tender.id, TenderRequirement.review_status.in_(reviewed)).order_by(TenderRequirement.id)).all()
    if not rows:
        if tender.requirement_set_status == RequirementSetStatus.NO_DOCUMENT.value:
            return Answer(_t(e, f"No tender document has been uploaded for {tender.egp_tender_id} yet, so its requirements are not known. Check the notice on e-GP.", f"{tender.egp_tender_id}-এর টেন্ডার ডকুমেন্ট এখনো আপলোড হয়নি, তাই শর্তগুলো জানা নেই। e-GP-তে নোটিশ দেখুন।"), [to_brief(tender)], ChatLink(label="e-GP", url=EGP_URL))
        return Answer(_t(e, f"The requirements of {tender.egp_tender_id} have not been reviewed by the administrator yet.", f"{tender.egp_tender_id}-এর শর্তগুলো এখনো অ্যাডমিন রিভিউ করেননি।"), [to_brief(tender)])
    lines = "".join(f"\n• {r.label}{'' if r.mandatory else ' (optional)'}" + (f" — p. {r.source_page}" if r.source_page else "") for r in rows[:10])
    return Answer(_t(e, f"Reviewed requirements of {tender.egp_tender_id}:{lines}", f"{tender.egp_tender_id}-এর রিভিউ করা শর্ত:{lines}"), [to_brief(tender)])


def _tracked(db: Session, user: User, e: Entities) -> Answer:
    company = db.get(Company, user.company_id)
    assert company is not None
    items = tracking_service.list_tracked(db, company)
    if not items:
        return Answer(_t(e, "You have not saved any tenders yet. Use 'Save' on a tender page.", "আপনি এখনো কোনো টেন্ডার সেভ করেননি। টেন্ডারের পাতায় 'Save' চাপুন।"))
    counts: dict[str, int] = {}
    for i in items:
        counts[i.status] = counts.get(i.status, 0) + 1
    summary = ", ".join(f"{k}: {v}" for k, v in counts.items())
    now = utcnow()
    upcoming = sorted((i for i in items if i.status in ("saved", "preparing") and i.tender.closing_at > now), key=lambda i: i.tender.closing_at)
    if not upcoming:
        return Answer(_t(e, f"You track {len(items)} tenders ({summary}); none of the saved or in-preparation ones is still open.", f"আপনি {len(items)}টি টেন্ডার ট্র্যাক করছেন ({summary}); সেভ বা প্রস্তুতিতে থাকা কোনোটি আর খোলা নেই।"), [i.tender for i in items[:MAX_ITEMS]])
    lines = "".join(f"\n• {i.tender.egp_tender_id}: closes {_when(i.tender.closing_at)} ({_days_left(i.tender.closing_at, now)} days)" for i in upcoming[:MAX_ITEMS])
    lines_bn = "".join(f"\n• {i.tender.egp_tender_id}: শেষ {_when(i.tender.closing_at)} ({_days_left(i.tender.closing_at, now)} দিন বাকি)" for i in upcoming[:MAX_ITEMS])
    return Answer(
        _t(e, f"You track {len(items)} tenders ({summary}). Next deadlines:{lines}", f"আপনি {len(items)}টি টেন্ডার ট্র্যাক করছেন ({summary})। সামনের ডেডলাইন:{lines_bn}"),
        [i.tender for i in upcoming[:MAX_ITEMS]],
    )


def _how_to_apply(db: Session, user: User, e: Entities) -> Answer:
    en = (
        "TenderIQ does not submit bids. Government tenders are submitted on the e-GP portal:\n"
        "1. Register your company as a tenderer on e-GP.\n2. Open the tender and read the full tender document.\n"
        "3. Pay any document fee and tender security as the notice requires.\n4. Prepare and upload your offer before the closing time.\n"
        "Use the Bid preparation checklist on the tender page in TenderIQ to track these steps.\n"
        "Check e-GP's own guides for the exact current steps."
    )
    bn = (
        "TenderIQ নিজে বিড জমা দেয় না। সরকারি টেন্ডার জমা হয় e-GP পোর্টালে:\n"
        "১. e-GP-তে আপনার কোম্পানিকে tenderer হিসেবে রেজিস্টার করুন।\n২. টেন্ডারটি খুলে পুরো টেন্ডার ডকুমেন্ট পড়ুন।\n"
        "৩. নোটিশ অনুযায়ী ডকুমেন্ট ফি ও টেন্ডার সিকিউরিটি দিন।\n৪. শেষ সময়ের আগে অফার তৈরি করে আপলোড করুন।\n"
        "TenderIQ-এ টেন্ডারের পাতায় Bid preparation চেকলিস্টে এই ধাপগুলোর হিসাব রাখতে পারবেন।\n"
        "সঠিক ও হালনাগাদ ধাপ e-GP-র নিজস্ব গাইডে দেখে নিন।"
    )
    return Answer(_t(e, en, bn), link=ChatLink(label="e-GP portal", url=EGP_URL))


def _faq(db: Session, user: User, e: Entities) -> Answer:
    en = (
        "Eligibility labels (preliminary):\n• Relevant — every mandatory requirement passed with a supporting document uploaded.\n"
        "• Possibly Relevant — nothing failed, but some information is missing or only self-reported (unverified).\n"
        "• Not Eligible — at least one mandatory requirement failed.\n"
        "Domains: set by an administrator, else the original collection label, else a keyword rule for newly collected tenders; the ML model only suggests."
    )
    bn = (
        "যোগ্যতার লেবেল (প্রাথমিক):\n• Relevant — সব বাধ্যতামূলক শর্ত পূরণ, সাথে প্রমাণপত্র আপলোড করা।\n"
        "• Possibly Relevant — কিছু fail করেনি, তবে কিছু তথ্য নেই বা শুধু নিজের দেওয়া (unverified)।\n"
        "• Not Eligible — অন্তত একটি বাধ্যতামূলক শর্ত পূরণ হয়নি।\n"
        "ডোমেইন: অ্যাডমিন ঠিক করলে সেটা, না হলে মূল সংগ্রহের লেবেল, না হলে নতুন টেন্ডারের keyword নিয়ম; ML মডেল শুধু প্রস্তাব দেয়।"
    )
    return Answer(_t(e, en, bn))


def _bdt(e: Entities, value: float) -> str:
    """Amount in lakh / crore, the way contract values are usually read in Bangladesh."""
    if value >= 1e7:
        return _t(e, f"BDT {value / 1e7:.2f} crore", f"{value / 1e7:.2f} কোটি টাকা")
    return _t(e, f"BDT {value / 1e5:.1f} lakh", f"{value / 1e5:.1f} লাখ টাকা")


def _range(e: Entities, r) -> str:  # type: ignore[no-untyped-def]
    return _t(e, f"{_bdt(e, r.median)} (middle half: {_bdt(e, r.p25)} – {_bdt(e, r.p75)})", f"{_bdt(e, r.median)} (মাঝের অর্ধেক: {_bdt(e, r.p25)} – {_bdt(e, r.p75)})")


def _winner_list(winners) -> str:  # type: ignore[no-untyped-def]
    return ", ".join(f"{w.name} ({w.contracts})" for w in winners[:3])


PAST_ONLY = ("Past e-GP contract awards only — this is not a prediction of who will win.", "শুধু e-GP-র অতীত চুক্তির তথ্য — কে জিতবে তার পূর্বাভাস নয়।")
NO_AWARD_DATA = ("Contract award data has not been imported yet.", "চুক্তি প্রদানের (award) তথ্য এখনো ইমপোর্ট করা হয়নি।")


def _market(db: Session, user: User, e: Entities) -> Answer:
    """Who won a tender / similar contracts, or who usually wins in a domain (e-GP eContracts list)."""
    if e.tender_ids:
        tender = _find_tender(db, e.tender_ids[0])
        if tender is None:
            return _not_found(e, e.tender_ids[0])
        ins = award_service.tender_insights(db, tender)
        if ins.data.total_awards == 0:
            return Answer(_t(e, *NO_AWARD_DATA), [to_brief(tender)])
        if ins.own_awards:
            a = ins.own_awards[0]
            value = f" for {_bdt(e, a.value_bdt)}" if a.value_bdt is not None else ""
            value_bn = f" {_bdt(e, a.value_bdt)}-তে" if a.value_bdt is not None else ""
            en = f"Tender {tender.egp_tender_id} was awarded to {a.awarded_to}{value}" + (f" (contract signed {a.signing_date:%d %b %Y})." if a.signing_date else ".")
            bn = f"টেন্ডার {tender.egp_tender_id} পেয়েছে {a.awarded_to}{value_bn}" + (f" (চুক্তি সই {a.signing_date:%d %b %Y})।" if a.signing_date else "।")
        else:
            en = f"Tender {tender.egp_tender_id} is not in the award list yet (only signed contracts appear)."
            bn = f"টেন্ডার {tender.egp_tender_id} এখনো award তালিকায় নেই (শুধু সই হওয়া চুক্তি থাকে)।"
        if ins.similar_awards:
            en += f"\nSimilar past contracts: {len(ins.similar_awards)}."
            bn += f"\nএকই ধরনের অতীত চুক্তি: {len(ins.similar_awards)}টি।"
            if ins.typical_value:
                en += f" Typical value: {_range(e, ins.typical_value)}."
                bn += f" সাধারণ মূল্য: {_range(e, ins.typical_value)}।"
            en += f" Winners: {_winner_list(ins.frequent_winners)}."
            bn += f" বিজয়ী: {_winner_list(ins.frequent_winners)}।"
        en += f"\n{PAST_ONLY[0]}"
        bn += f"\n{PAST_ONLY[1]}"
        return Answer(_t(e, en, bn), [to_brief(tender)])

    market = award_service.market_insights(db, [e.domain] if e.domain else None)
    if market.data.total_awards == 0:
        return Answer(_t(e, *NO_AWARD_DATA))
    if e.domain:
        d = market.domains[0]
        if not d.contracts:
            return Answer(_t(e, f"No {e.domain} contracts are in the award data yet.", f"award তথ্যে এখনো কোনো {e.domain} চুক্তি নেই।"))
        methods = ", ".join(f"{m.method} ({m.contracts})" for m in d.methods[:3])
        open_en = "open — no company dominates" if d.top5_share < 0.25 else "fairly concentrated"
        open_bn = "উন্মুক্ত — কোনো একক কোম্পানির আধিপত্য নেই" if d.top5_share < 0.25 else "কয়েকটি কোম্পানির হাতে কেন্দ্রীভূত"
        en = (
            f"{d.contracts} {d.domain} contracts went to {d.companies} companies."
            + (f" Typical value: {_range(e, d.typical_value)}." if d.typical_value else "")
            + f"\nMost wins: {_winner_list(d.top_winners)}. The top 5 won {d.top5_share:.0%} of the contracts, so the market is {open_en}."
            + (f"\nCommon methods: {methods}." if methods else "")
            + f"\n{PAST_ONLY[0]}"
        )
        bn = (
            f"{d.contracts}টি {d.domain} চুক্তি পেয়েছে {d.companies}টি কোম্পানি।"
            + (f" সাধারণ মূল্য: {_range(e, d.typical_value)}।" if d.typical_value else "")
            + f"\nসবচেয়ে বেশি জিতেছে: {_winner_list(d.top_winners)}। শীর্ষ ৫ কোম্পানি পেয়েছে {d.top5_share:.0%} চুক্তি, অর্থাৎ বাজার {open_bn}।"
            + (f"\nপ্রচলিত পদ্ধতি: {methods}।" if methods else "")
            + f"\n{PAST_ONLY[1]}"
        )
        return Answer(_t(e, en, bn))
    top = [d for d in market.domains if d.domain != "Other"][:3]
    lines = "".join(f"\n• {d.domain}: {d.contracts} contracts, most wins by {d.top_winners[0].name if d.top_winners else '-'}" for d in top)
    lines_bn = "".join(f"\n• {d.domain}: {d.contracts}টি চুক্তি, সবচেয়ে বেশি জিতেছে {d.top_winners[0].name if d.top_winners else '-'}" for d in top)
    en = f"{market.data.total_awards} e-GP contract awards are in TenderIQ. Largest domains:{lines}\nAsk about one domain, e.g. \"Who usually wins software tenders?\"\n{PAST_ONLY[0]}"
    bn = f"TenderIQ-এ e-GP-র {market.data.total_awards}টি চুক্তির তথ্য আছে। বড় ডোমেইনগুলো:{lines_bn}\nএকটি ডোমেইন নিয়ে জিজ্ঞেস করুন, যেমন \"সফটওয়্যার টেন্ডার কে বেশি জেতে?\"\n{PAST_ONLY[1]}"
    return Answer(_t(e, en, bn))


def _recommend(db: Session, user: User, e: Entities) -> Answer:
    company = db.get(Company, user.company_id)
    assert company is not None
    recs = engagement_service.recommendations(db, company, limit=MAX_ITEMS)
    if not recs:
        return Answer(_t(e, "No recommendations are available yet. Please add your business domains to the company profile first.", "এখনো কোনো সাজেশন নেই। আগে কোম্পানি প্রোফাইলে আপনার ব্যবসার domain যোগ করুন।"), link=ChatLink(label="Company Profile", url="/app/profile"))
    lines = "".join(f"\n{n}. {r.tender.egp_tender_id} — {'; '.join(r.reasons[1:3]) or r.reasons[0]}" for n, r in enumerate(recs, 1))
    en = f"Recommended for you (ranked by your domains, eligibility results and time left; not a prediction of winning):{lines}"
    bn = f"আপনার জন্য সাজেস্ট করা টেন্ডার (domain, যোগ্যতার ফলাফল আর বাকি সময় দেখে সাজানো; জেতার পূর্বাভাস নয়):{lines}"
    return Answer(_t(e, en, bn), [to_brief_from_out(r.tender) for r in recs])


def _verification(db: Session, user: User, e: Entities) -> Answer:
    if user.role == UserRole.ADMIN.value:
        rows = verification_service.list_companies(db)
        counts: dict[str, int] = {}
        for r in rows:
            counts[r.verification.status] = counts.get(r.verification.status, 0) + 1
        waiting = [r for r in rows if r.verification.status == "pending"]
        names = "".join(f"\n• {r.legal_name}" for r in waiting[:MAX_ITEMS])
        en = f"Companies: {counts.get('pending', 0)} waiting for review, {counts.get('rejected', 0)} rejected, {counts.get('unverified', 0)} with documents missing, {counts.get('verified', 0)} verified.{names}"
        bn = f"কোম্পানি: {counts.get('pending', 0)}টি রিভিউয়ের অপেক্ষায়, {counts.get('rejected', 0)}টি বাতিল, {counts.get('unverified', 0)}টির কাগজ নেই, {counts.get('verified', 0)}টি যাচাইকৃত।{names}"
        return Answer(_t(e, en, bn), link=ChatLink(label="Company Verification", url="/admin/verification"))
    company = db.get(Company, user.company_id)
    assert company is not None
    v = verification_service.status_of(company)
    state_en = {"missing": "not uploaded", "pending": "waiting for review", "approved": "approved", "rejected": "rejected"}
    state_bn = {"missing": "আপলোড হয়নি", "pending": "রিভিউয়ের অপেক্ষায়", "approved": "অনুমোদিত", "rejected": "বাতিল"}
    lines = "".join(f"\n• {r.label}: {state_en[r.state]}" + (f" ({r.note})" if r.note else "") for r in v.required)
    lines_bn = "".join(f"\n• {r.label}: {state_bn[r.state]}" + (f" ({r.note})" if r.note else "") for r in v.required)
    head_en = {"verified": "Your company is verified.", "pending": "Your documents are waiting for the administrator.", "rejected": "A document was rejected.", "unverified": "Your company is not verified yet."}[v.status]
    head_bn = {"verified": "আপনার কোম্পানি যাচাইকৃত।", "pending": "আপনার কাগজ অ্যাডমিনের রিভিউয়ের অপেক্ষায়।", "rejected": "একটি কাগজ বাতিল হয়েছে।", "unverified": "আপনার কোম্পানি এখনো যাচাই হয়নি।"}[v.status]
    link = None if v.status == "verified" else ChatLink(label="Documents", url="/app/documents")
    return Answer(_t(e, f"{head_en}{lines}", f"{head_bn}{lines_bn}"), link=link)


def _bid_checklist(db: Session, user: User, e: Entities) -> Answer:
    if not e.tender_ids:
        return _need_id(e)
    tender = _find_tender(db, e.tender_ids[0])
    if tender is None:
        return _not_found(e, e.tender_ids[0])
    company = db.get(Company, user.company_id)
    assert company is not None
    c = tracking_service.bid_checklist(db, company, tender.id)
    left = [i for i in c.items if not i.done]
    when_en = "closed" if c.hours_left < 0 else f"{c.hours_left // 24} days {c.hours_left % 24} hours left"
    when_bn = "বন্ধ হয়ে গেছে" if c.hours_left < 0 else f"{c.hours_left // 24} দিন {c.hours_left % 24} ঘণ্টা বাকি"
    todo = "".join(f"\n• {i.label}" for i in left[:6])
    if not left:
        return Answer(_t(e, f"Bid preparation for {tender.egp_tender_id}: all {c.total} steps done ({when_en}).", f"{tender.egp_tender_id}-এর বিড প্রস্তুতি: {c.total}টি ধাপই শেষ ({when_bn})।"), [to_brief(tender)])
    return Answer(
        _t(e, f"Bid preparation for {tender.egp_tender_id}: {c.done} of {c.total} done ({when_en}). Still to do:{todo}", f"{tender.egp_tender_id}-এর বিড প্রস্তুতি: {c.total}টির মধ্যে {c.done}টি শেষ ({when_bn})। বাকি:{todo}"),
        [to_brief(tender)],
        ChatLink(label="Open the checklist", url=f"/app/tenders/{tender.id}"),
    )


def _eligibility_help(db: Session, user: User, e: Entities) -> Answer:
    en = (
        "An eligibility check needs the tender's requirements. If the administrator has not reviewed them yet, open the tender page:\n"
        "1. Upload the tender notice PDF from e-GP (Eligibility card → Upload tender PDF).\n"
        "2. Mark each requirement found as Correct or Wrong (enter the amount if it is missing).\n"
        "3. Save & check eligibility — the result is labelled \"Self-reviewed\" because an administrator has not verified it.\n"
        "No PDF? Press \"Ask the administrator to review\". Your company must be verified (trade licence and TIN approved) first."
    )
    bn = (
        "যোগ্যতা যাচাইয়ের জন্য টেন্ডারের শর্ত লাগে। অ্যাডমিন এখনো রিভিউ না করলে টেন্ডারের পাতায়:\n"
        "১. e-GP থেকে নোটিশ PDF আপলোড করুন (Eligibility কার্ড → Upload tender PDF)।\n"
        "২. পাওয়া প্রতিটি শর্ত Correct বা Wrong দিন (টাকার অঙ্ক না থাকলে লিখে দিন)।\n"
        "৩. Save & check eligibility — ফলাফলে \"Self-reviewed\" লেখা থাকবে, কারণ অ্যাডমিন যাচাই করেননি।\n"
        "PDF না থাকলে \"Ask the administrator to review\" চাপুন। তার আগে কোম্পানি যাচাই (ট্রেড লাইসেন্স ও TIN অনুমোদন) হতে হবে।"
    )
    return Answer(_t(e, en, bn))


def _account_help(db: Session, user: User, e: Entities) -> Answer:
    en = (
        "Account help:\n• Verification code: it is valid for 10 minutes; on the Verify page press \"Send a new code\" (after 60 seconds) and check the spam folder.\n"
        "• Forgot password: sign out, open \"Forgot password?\" on the sign-in page, enter your e-mail, then the code and a new password.\n"
        "• Change password while signed in: Settings → Change password."
    )
    bn = (
        "অ্যাকাউন্ট সহায়তা:\n• ভেরিফিকেশন কোড ১০ মিনিট কাজ করে; Verify পাতায় \"Send a new code\" চাপুন (৬০ সেকেন্ড পর) আর স্প্যাম ফোল্ডার দেখুন।\n"
        "• পাসওয়ার্ড ভুলে গেলে: সাইন-ইন পাতায় \"Forgot password?\" খুলে ইমেইল দিন, তারপর কোড আর নতুন পাসওয়ার্ড।\n"
        "• লগইন অবস্থায় পাসওয়ার্ড বদলাতে: Settings → Change password।"
    )
    return Answer(_t(e, en, bn))


def _thanks(db: Session, user: User, e: Entities) -> Answer:
    return Answer(_t(e, "You are welcome. Please ask if further assistance is required.", "স্বাগতম! যেকোনো সময় জিজ্ঞেস করুন।"))


def _pending_reviews(db: Session, user: User, e: Entities) -> Answer:
    pending = db.scalar(select(func.count(Tender.id)).where(Tender.requirement_set_status == RequirementSetStatus.PENDING_REVIEW.value)) or 0
    extracting = db.scalar(select(func.count(Tender.id)).where(Tender.requirement_set_status == RequirementSetStatus.EXTRACTING.value)) or 0
    proposed = db.scalar(select(func.count(TenderRequirement.id)).where(TenderRequirement.review_status == ReviewStatus.PROPOSED.value)) or 0
    failed = db.scalar(select(func.count(Job.id)).where(Job.status == JobStatus.FAILED.value)) or 0
    stmt = select(Tender).where(Tender.requirement_set_status == RequirementSetStatus.PENDING_REVIEW.value)
    _, items = _list(db, stmt, (Tender.updated_at.desc(), Tender.id.desc()))
    requests = self_review_service.list_requests(db)
    en = f"{pending} tenders wait for requirement review ({proposed} proposed requirements); {extracting} PDFs are being extracted; {failed} extraction jobs failed."
    bn = f"{pending}টি টেন্ডার শর্ত রিভিউয়ের অপেক্ষায় ({proposed}টি প্রস্তাবিত শর্ত); {extracting}টি PDF extract হচ্ছে; {failed}টি extraction job ব্যর্থ।"
    if requests:
        top = "".join(f"\n• {r.tender.egp_tender_id}: {r.requests} request(s){' · PDF uploaded' if r.has_document else ' · no PDF'}" for r in requests[:MAX_ITEMS])
        en += f"\nCompanies asked for {len(requests)} tender(s) to be reviewed:{top}"
        bn += f"\nকোম্পানিগুলো {len(requests)}টি টেন্ডারের রিভিউ চেয়েছে:{top}"
        return Answer(_t(e, en, bn), [r.tender for r in requests[:MAX_ITEMS]], ChatLink(label="Requirement Review", url="/admin/reviews"))
    return Answer(_t(e, en, bn), items)


def _scraper(db: Session, user: User, e: Entities) -> Answer:
    last = db.scalar(select(ScrapeRun).order_by(ScrapeRun.started_at.desc(), ScrapeRun.id.desc()).limit(1))
    labelled = select(TenderDomain.tender_id).where(TenderDomain.source.in_([DomainSource.ADMIN.value, DomainSource.PORTAL.value, DomainSource.RULE.value]))
    unclassified = db.scalar(select(func.count(Tender.id)).where(Tender.id.not_in(labelled))) or 0
    if last is None:
        return Answer(_t(e, f"The e-GP scraper has not run yet. Unclassified tenders: {unclassified}.", f"e-GP স্ক্র্যাপার এখনো চলেনি। শ্রেণিহীন টেন্ডার: {unclassified}টি।"))
    en = (
        f"Last scraper run #{last.id}: {last.status} at {_when(last.started_at)}; {last.pages_fetched} pages, {last.new_tenders} new tenders, "
        f"{last.updated_tenders} status updates, {last.invalid_rows} unreadable rows. Unclassified tenders in total: {unclassified}."
    )
    bn = (
        f"শেষ স্ক্র্যাপার রান #{last.id}: {last.status}, {_when(last.started_at)}; {last.pages_fetched} পেজ, {last.new_tenders}টি নতুন টেন্ডার, "
        f"{last.updated_tenders}টি স্ট্যাটাস আপডেট, {last.invalid_rows}টি অপাঠযোগ্য সারি। মোট শ্রেণিহীন টেন্ডার: {unclassified}টি।"
    )
    if last.error_message:
        en += f" Error: {last.error_message[:200]}"
        bn += f" ত্রুটি: {last.error_message[:200]}"
    return Answer(_t(e, en, bn))


HANDLERS: dict[str, Callable[[Session, User, Entities], Answer]] = {
    "greeting": _greeting,
    "help": _help,
    "search_tenders": _search,
    "tender_deadline": _deadline,
    "tender_details": _details,
    "closing_soon": _closing_soon,
    "new_tenders": _new_tenders,
    "my_eligibility": _eligibility,
    "required_documents": _documents,
    "my_tracked": _tracked,
    "how_to_apply": _how_to_apply,
    "faq_labels": _faq,
    "market_winners": _market,
    "thanks": _thanks,
    "admin_pending_reviews": _pending_reviews,
    "admin_scraper_status": _scraper,
    "recommend_tenders": _recommend,
    "verification": _verification,
    "bid_checklist": _bid_checklist,
    "eligibility_help": _eligibility_help,
    "account_help": _account_help,
}


def _unknown(e: Entities, alternatives: tuple[str, ...]) -> Answer:
    tries = [EXAMPLE[a] for a in alternatives if a in EXAMPLE]
    extra_en = (" Did you mean: " + " / ".join(f'"{x}"' for x in tries) + "?") if tries else ""
    extra_bn = (" আপনি কি জানতে চেয়েছেন: " + " / ".join(f'"{x}"' for x in tries) + "?") if tries else ""
    return Answer(_t(e, f"The request could not be understood. TiQO answers questions about tenders on TenderIQ.{extra_en}", f"দুঃখিত, বুঝতে পারিনি। আমি TenderIQ-এর টেন্ডার নিয়ে প্রশ্নের উত্তর দিই।{extra_bn}"))


def suggestions(user: User) -> ChatSuggestionsOut:
    return ChatSuggestionsOut(suggestions=SUGGESTIONS.get(user.role, SUGGESTIONS[UserRole.COMPANY_USER.value]), notice=NOTICE["en"])


#: Questions about one tender: without an ID they use the tender of the previous answer.
NEEDS_TENDER = {"tender_deadline", "tender_details", "my_eligibility", "required_documents", "bid_checklist"}
#: How long the last tender stays the subject of the conversation.
CONTEXT_MINUTES = 30


def _context_tender(db: Session, user: User) -> str | None:
    since = engagement_service.db_now(db) - timedelta(minutes=CONTEXT_MINUTES)
    return db.scalar(
        select(ChatMessage.context_tender)
        .where(ChatMessage.user_id == user.id, ChatMessage.created_at >= since, ChatMessage.context_tender.is_not(None))
        .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
        .limit(1)
    )


def _follow_ups(intent: str, user: User, tid: str | None, result: Answer, understood: bool) -> list[str]:
    """Three or four next questions that fit the answer just given (shown as buttons after every reply)."""
    admin = user.role == UserRole.ADMIN.value
    base = SUGGESTIONS.get(user.role, SUGGESTIONS[UserRole.COMPANY_USER.value])
    if not understood:
        return base[:4]
    first = result.tenders[0].egp_tender_id if result.tenders else None
    about = tid or (first if len(result.tenders) == 1 else None)
    out: list[str] = []
    if about:
        per_tender = {
            "tender_deadline": f"What is the deadline of tender {about}?",
            "tender_details": f"Show the details of tender {about}",
            "required_documents": f"What documents are required for tender {about}?",
        }
        if not admin:
            per_tender["my_eligibility"] = f"Am I eligible for tender {about}?"
            per_tender["bid_checklist"] = f"What is left in my bid checklist for {about}?"
        out += [q for k, q in per_tender.items() if k != intent]
    elif first and intent in ("search_tenders", "closing_soon", "new_tenders", "recommend_tenders", "my_tracked", "admin_pending_reviews"):
        out.append(f"Show the details of tender {first}")
        if not admin:
            out.append(f"Am I eligible for tender {first}?" if intent != "my_tracked" else f"What is left in my bid checklist for {first}?")
    follow = {
        "search_tenders": ["Which tenders close this week?", "Which tenders should I bid for?"],
        "closing_soon": ["Show my saved tenders", "Which tenders should I bid for?"],
        "new_tenders": ["Which tenders close this week?", "Which tenders should I bid for?"],
        "recommend_tenders": ["Show my saved tenders", "Who usually wins software tenders?"],
        "my_tracked": ["Which tenders should I bid for?", "Which tenders close this week?"],
        "verification": ["Why is the eligibility check not available?", "Which tenders should I bid for?"],
        "market_winners": ["Show open software tenders", "Which tenders should I bid for?"],
        "admin_pending_reviews": ["How many companies are waiting for verification?", "What is the status of the daily scraper?"],
        "admin_scraper_status": ["How many new tenders were published today?", "How many requirement reviews are pending?"],
    }.get(intent, [])
    out += [q for q in follow if not (admin and q in ("Which tenders should I bid for?", "Show my saved tenders"))]
    out += base
    seen: list[str] = []
    for q in out:
        if q not in seen:
            seen.append(q)
    return seen[:4]


def answer(db: Session, user: User, message: str, model: IntentModel | None = None) -> ChatReplyOut:
    model = model or default_model()
    text = message.strip()
    e = extract(text)
    prediction = model.predict(text)
    intent = prediction.intent
    if intent in NEEDS_TENDER and not e.tender_ids:
        ctx = _context_tender(db, user)
        if ctx:
            e = replace(e, tender_ids=(ctx,))
    if intent in ADMIN_INTENTS and user.role != UserRole.ADMIN.value:
        result = Answer(_t(e, "That information is available to administrators only.", "এই তথ্য শুধু অ্যাডমিনদের জন্য।"))
    elif intent in COMPANY_INTENTS and (user.role != UserRole.COMPANY_USER.value or user.company_id is None):
        result = Answer(_t(e, "Eligibility results and saved tenders belong to company accounts.", "যোগ্যতার ফলাফল আর সেভ করা টেন্ডার কোম্পানি অ্যাকাউন্টের জন্য।"))
    elif intent == FALLBACK or intent not in HANDLERS:
        result = _unknown(e, prediction.alternatives)
    else:
        result = HANDLERS[intent](db, user, e)
    confidence = None if prediction.margin == float("-inf") else round(prediction.margin, 4)
    context = result.tenders[0].egp_tender_id if len(result.tenders) == 1 else None
    row = ChatMessage(user_id=user.id, message=text[:1000], intent=intent, confidence=confidence, reply=result.text[:4000], context_tender=context)
    db.add(row)
    db.commit()
    return ChatReplyOut(
        reply=result.text,
        intent=intent,
        understood=prediction.understood,
        confidence=confidence,
        tenders=result.tenders,
        suggestions=_follow_ups(intent, user, e.tender_ids[0] if e.tender_ids else None, result, prediction.understood),
        link=result.link,
        at=row.created_at or utcnow(),
    )


def history(db: Session, user: User, limit: int = 30) -> list[ChatHistoryItem]:
    rows = db.scalars(select(ChatMessage).where(ChatMessage.user_id == user.id).order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(max(1, min(limit, 100)))).all()
    return [ChatHistoryItem(id=r.id, message=r.message, reply=r.reply, intent=r.intent, at=r.created_at) for r in reversed(rows)]
