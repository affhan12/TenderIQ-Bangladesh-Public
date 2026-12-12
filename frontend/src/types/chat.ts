/** Chat assistant (POST /api/chat). The backend answers from TenderIQ data with an ML intent model and rules — no external LLM. */
import type { TenderDomain } from "@/types/tender";

export interface ChatTender {
  id: string;
  egpTenderId: string;
  title: string;
  organization: string;
  closingAt: string;
  status: string;
  domains: TenderDomain[];
}

export interface ChatLink {
  label: string;
  url: string;
}

export interface ChatReply {
  reply: string;
  intent: string;
  understood: boolean;
  /** Decision margin of the intent model (not a probability); 1.0 when a rule decided. */
  confidence: number | null;
  tenders: ChatTender[];
  suggestions: string[];
  link: ChatLink | null;
  at: string;
}

export interface ChatHistoryItem {
  id: string;
  message: string;
  reply: string;
  intent: string;
  at: string;
}

export interface ChatSuggestions {
  suggestions: string[];
  notice: string;
}
