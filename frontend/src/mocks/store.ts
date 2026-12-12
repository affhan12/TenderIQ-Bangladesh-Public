/**
 * DEMO STORE — browser-only state for demo mode (VITE_USE_MOCK_API=true).
 * Nothing here is sent to a server. Data lives in this browser's localStorage
 * and can be reset from Settings → "Reset demo data".
 */
import { sleep } from "@/lib/utils";
import { buildSeed, DEMO_VERSION, type DemoState } from "./seed";

const STORAGE_KEY = "tenderiq-demo-state";

/** Non-cryptographic hash used only to avoid keeping demo passwords as plain text. */
export function demoHash(s: string): string {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return `fnv1a:${(h >>> 0).toString(16)}`;
}

let state: DemoState | null = null;

function load(): DemoState {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as DemoState;
      if (parsed.version === DEMO_VERSION) return refreshStatuses(parsed);
    }
  } catch {
    // Storage unavailable or corrupted: fall back to a fresh seed.
  }
  return buildSeed(demoHash);
}

function refreshStatuses(s: DemoState): DemoState {
  const now = Date.now();
  for (const t of s.tenders) t.status = new Date(t.closingAt).getTime() > now ? "open" : "closed";
  return s;
}

export function db(): DemoState {
  if (!state) state = load();
  return state;
}

export function persist(): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(db()));
  } catch {
    // Quota exceeded or storage blocked: the demo keeps working in memory.
  }
}

export function resetDemoState(): void {
  const sessionUserId = db().sessionUserId;
  state = buildSeed(demoHash);
  state.sessionUserId = sessionUserId;
  persist();
}

/** Small artificial delay so loading states are visible in demo mode. */
export async function latency(ms = 260): Promise<void> {
  await sleep(ms);
}

export class DemoError extends Error {
  status: number;
  constructor(message: string, status = 400) {
    super(message);
    this.name = "DemoError";
    this.status = status;
  }
}
