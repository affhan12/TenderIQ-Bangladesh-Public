/** Contract awards from the public e-GP eContracts (Awarded Contracts) list. */

export interface Award {
  id: string;
  egpTenderId: string;
  title: string;
  procuringEntity: string;
  procurementMethod: string;
  district: string;
  signingDate: string | null;
  awardedTo: string;
  /** Normalised winner name; opens the company's award profile. */
  winnerKey: string;
  valueBdt: number | null;
  domains: string[];
  /** Title similarity to the tender being viewed (0–1); null for the tender's own award. */
  similarity: number | null;
}

export interface ValueRange {
  p25: number;
  median: number;
  p75: number;
}

export interface WinnerCount {
  name: string;
  winnerKey: string;
  contracts: number;
  totalValueBdt: number;
}

export interface MethodCount {
  method: string;
  contracts: number;
}

export interface AwardDataInfo {
  totalAwards: number;
  firstSigningDate: string | null;
  lastSigningDate: string | null;
  source: string;
}

export interface TenderAwardInsights {
  ownAwards: Award[];
  similarAwards: Award[];
  typicalValue: ValueRange | null;
  frequentWinners: WinnerCount[];
  methods: MethodCount[];
  data: AwardDataInfo;
  note: string;
}

export interface DomainMarket {
  domain: string;
  contracts: number;
  companies: number;
  typicalValue: ValueRange | null;
  /** Share of the domain's contracts won by its five most frequent winners (0–1). */
  top5Share: number;
  topWinners: WinnerCount[];
  methods: MethodCount[];
}

export interface MarketInsights {
  domains: DomainMarket[];
  data: AwardDataInfo;
  note: string;
}

export interface LabelCount {
  label: string;
  contracts: number;
}

/** A winning company's record in the e-GP award list (winners only). */
export interface CompanyAwardProfile {
  name: string;
  winnerKey: string;
  otherSpellings: string[];
  contracts: number;
  totalValueBdt: number;
  typicalValue: ValueRange | null;
  firstSigningDate: string | null;
  lastSigningDate: string | null;
  domains: LabelCount[];
  procuringEntities: LabelCount[];
  districts: LabelCount[];
  methods: MethodCount[];
  awards: Award[];
  data: AwardDataInfo;
  note: string;
}

/** Market Insights page: one domain, or every award when `domain` is null. */
export interface AwardOverview {
  domain: string | null;
  contracts: number;
  companies: number;
  totalValueBdt: number;
  typicalValue: ValueRange | null;
  top5Share: number;
  valueBands: LabelCount[];
  methods: MethodCount[];
  domains: LabelCount[];
  topWinners: WinnerCount[];
  ministries: LabelCount[];
  districts: LabelCount[];
  data: AwardDataInfo;
  note: string;
}
