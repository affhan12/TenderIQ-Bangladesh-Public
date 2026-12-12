"""Bid preparation checklist (pure data).

TenderIQ never submits bids: offers are submitted on the e-GP portal, which needs the company's own
e-GP account. The checklist helps a company prepare. Automatic items are derived from the company
profile, its uploaded documents and its eligibility results; manual items are ticked by the company.
"""

from __future__ import annotations

from dataclasses import dataclass

from .constants import CredentialType


@dataclass(frozen=True, slots=True)
class ManualStep:
    key: str
    label: str
    hint: str


MANUAL_STEPS: tuple[ManualStep, ...] = (
    ManualStep("egp_registered", "Company registered as a tenderer on e-GP", "One-time registration at eprocure.gov.bd; needs the trade licence, TIN and bank details."),
    ManualStep("document_read", "Full tender document read on e-GP", "Check the qualification criteria, the deadline and any pre-bid meeting."),
    ManualStep("document_fee_paid", "Tender document fee paid (if the notice asks for one)", "Paid through an e-GP member bank."),
    ManualStep("security_ready", "Tender security arranged", "Bank guarantee or pay order for the amount in the notice, valid for the period it states."),
    ManualStep("offer_submitted", "Offer prepared and submitted on e-GP", "Submit before the closing time; ticking this marks the tender as submitted."),
)
MANUAL_KEYS = tuple(s.key for s in MANUAL_STEPS)

#: Documents a typical e-GP bid needs when the reviewed requirements name none.
DEFAULT_CREDENTIALS: tuple[CredentialType, ...] = (CredentialType.TRADE_LICENCE, CredentialType.TAX_CERTIFICATE, CredentialType.VAT_REGISTRATION)

CREDENTIAL_LABELS: dict[CredentialType, str] = {
    CredentialType.TRADE_LICENCE: "Trade licence",
    CredentialType.TAX_CERTIFICATE: "TIN / tax certificate",
    CredentialType.VAT_REGISTRATION: "VAT registration",
    CredentialType.CERTIFICATION: "Certification",
}

#: Tracked tenders closing within this many hours appear as dashboard deadline alerts.
DEADLINE_ALERT_HOURS = 72
