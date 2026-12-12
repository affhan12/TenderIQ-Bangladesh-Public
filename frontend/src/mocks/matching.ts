/**
 * DEMO-ONLY preview of the preliminary matching rules, so the eligibility UI can be
 * exercised without the backend. The authoritative implementation is the FastAPI
 * Matching Engine; this file is not used when VITE_USE_MOCK_API=false.
 *
 * Rules (from the approved proposal):
 * - Only reviewed requirements (approved / edited) are checked.
 * - Missing company information is never treated as a failure.
 * - Self-reported figures without an uploaded proof are "unverified".
 * - Any mandatory Fail → Not Eligible (preliminary); any mandatory Missing/Unverified → Possibly Relevant.
 */
import { formatBdt } from "@/lib/format";
import { uid } from "@/lib/utils";
import type { Company, CompanyFile, CredentialType } from "@/types/company";
import type { CheckOutcome, MatchCheck, MatchLabel } from "@/types/match";
import type { Requirement } from "@/types/requirement";
import { MATCHING_DOMAINS } from "@/types/tender";

interface Evaluation {
  outcome: CheckOutcome;
  evidence: string;
  explanation: string;
}

const CURRENT_YEAR = new Date().getFullYear();

function hasProof(files: CompanyFile[], purpose: CompanyFile["filePurpose"]): boolean {
  return files.some((f) => f.filePurpose === purpose);
}

function evaluate(r: Requirement, c: Company, files: CompanyFile[]): Evaluation {
  const need = r.valueNum ?? 0;
  switch (r.reqType) {
    case "experience_years": {
      if (!c.yearEstablished) return { outcome: "missing", evidence: "Year established not provided", explanation: "Add the year your company was established to the profile." };
      const years = CURRENT_YEAR - c.yearEstablished;
      return years >= need
        ? { outcome: "pass", evidence: `${years} years (established ${c.yearEstablished})`, explanation: `Meets the minimum of ${need} years.` }
        : { outcome: "fail", evidence: `${years} years (established ${c.yearEstablished})`, explanation: `Requires at least ${need} years in business.` };
    }
    case "similar_contract": {
      const relevant = c.projects.filter((p) => MATCHING_DOMAINS.includes(p.domainId));
      if (relevant.length === 0) return { outcome: "missing", evidence: "No completed projects in the profile", explanation: "Add past projects to the company profile." };
      const best = relevant.reduce((a, b) => (b.contractValueBdt > a.contractValueBdt ? b : a));
      const proof = hasProof(files, "experience_certificate");
      if (best.contractValueBdt < need)
        return { outcome: "fail", evidence: `Largest similar contract: ${formatBdt(best.contractValueBdt)}`, explanation: `Requires a similar contract of at least ${formatBdt(need)}.` };
      return proof
        ? { outcome: "pass", evidence: `${best.title}: ${formatBdt(best.contractValueBdt)}`, explanation: "Meets the contract value; completion certificate uploaded." }
        : { outcome: "unverified", evidence: `${best.title}: ${formatBdt(best.contractValueBdt)} (self-reported)`, explanation: "Meets the value on paper; upload a completion certificate to support it." };
    }
    case "turnover":
    case "liquid_assets": {
      if (c.financials.length === 0) return { outcome: "missing", evidence: "No financial years in profile", explanation: "Add financial information to the company profile." };
      const recent = [...c.financials].sort((a, b) => b.fiscalYear.localeCompare(a.fiscalYear)).slice(0, 3);
      const value =
        r.reqType === "turnover"
          ? recent.reduce((s, f) => s + f.turnoverBdt, 0) / recent.length
          : recent[0].liquidAssetsBdt;
      const what = r.reqType === "turnover" ? `Average turnover (${recent.length} yr)` : `Liquid assets (${recent[0].fiscalYear})`;
      if (value < need) return { outcome: "fail", evidence: `${what}: ${formatBdt(value)} (self-reported)`, explanation: `Requires at least ${formatBdt(need)}. Based on self-reported figures — preliminary.` };
      return hasProof(files, "financial_statement")
        ? { outcome: "pass", evidence: `${what}: ${formatBdt(value)}`, explanation: "Meets the threshold; audited statement uploaded." }
        : { outcome: "unverified", evidence: `${what}: ${formatBdt(value)} (self-reported)`, explanation: "Meets the threshold on self-reported figures; upload an audited financial statement." };
    }
    default: {
      const type = r.reqType as CredentialType;
      const cred = c.credentials.find((x) => x.credentialType === type && (type !== "certification" || matchesName(x.name, r.label)));
      if (!cred) return { outcome: "missing", evidence: "Not found in profile", explanation: "Add this credential to the company profile if you hold it." };
      if (cred.expiryDate && new Date(cred.expiryDate).getTime() < Date.now())
        return { outcome: "fail", evidence: `${cred.name} expired ${cred.expiryDate}`, explanation: "The credential has expired." };
      return cred.proofStatus === "uploaded"
        ? { outcome: "pass", evidence: `${cred.name} (proof uploaded)`, explanation: "Credential present with an uploaded copy." }
        : { outcome: "unverified", evidence: `${cred.name} (self-reported)`, explanation: "Upload a copy in Company Documents to support it." };
    }
  }
}

function matchesName(name: string, label: string): boolean {
  const tokens = label.toLowerCase().match(/[a-z0-9/]{3,}/g) ?? [];
  const n = name.toLowerCase();
  return tokens.some((t) => n.includes(t));
}

export function runDemoMatching(requirements: Requirement[], company: Company, files: CompanyFile[]): { label: MatchLabel; checks: MatchCheck[] } {
  const reviewed = requirements.filter((r) => r.reviewStatus === "approved" || r.reviewStatus === "edited");
  const checks: MatchCheck[] = reviewed.map((r) => {
    const e = evaluate(r, company, files);
    return {
      id: uid("chk"),
      requirementId: r.id,
      requirementLabel: r.label,
      mandatory: r.mandatory,
      outcome: e.outcome,
      companyEvidence: e.evidence,
      explanation: e.explanation,
      sourcePage: r.sourcePage,
    };
  });
  const mandatory = checks.filter((c) => c.mandatory);
  const label: MatchLabel = mandatory.some((c) => c.outcome === "fail")
    ? "not_eligible"
    : mandatory.some((c) => c.outcome === "missing" || c.outcome === "unverified")
      ? "possibly_relevant"
      : "relevant";
  return { label, checks };
}
