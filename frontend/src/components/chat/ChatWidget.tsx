/**
 * TiQO — floating chat assistant for company users and administrators.
 * Answers come from the backend (/api/chat): an ML intent model plus rules over TenderIQ data.
 * Each exchange is stored server-side (chat_messages), but every page load or sign-in starts a fresh conversation.
 */
import { ExternalLink, LoaderCircle, Send, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { formatDate } from "@/lib/format";
import { cn, uid } from "@/lib/utils";
import { paths } from "@/routes/paths";
import { chatService } from "@/services";
import type { UserRole } from "@/types/auth";
import type { ChatReply, ChatTender } from "@/types/chat";
import { TiqoMark } from "./TiqoMark";

const MAX_LENGTH = 500;

type Entry = { id: string; from: "user" | "bot"; text: string; reply?: ChatReply; error?: boolean };

function tenderHref(role: UserRole, t: ChatTender): string {
  return role === "admin" ? paths.admin.tender(t.id) : paths.company.tender(t.id);
}

function TenderList({ role, tenders, onNavigate }: { role: UserRole; tenders: ChatTender[]; onNavigate: () => void }) {
  return (
    <ul className="mt-2 space-y-1.5">
      {tenders.map((t) => (
        <li key={t.id} className="rounded-md border bg-card px-2.5 py-2">
          <Link to={tenderHref(role, t)} onClick={onNavigate} className="line-clamp-2 text-[12.5px] font-medium text-primary hover:underline">
            {t.title}
          </Link>
          <p className="mt-0.5 truncate text-[11px] text-muted-foreground">
            {t.egpTenderId} · {t.organization}
          </p>
          <p className="text-[11px] text-muted-foreground">Closes {formatDate(t.closingAt)}</p>
        </li>
      ))}
    </ul>
  );
}

export function ChatWidget({ role }: { role: UserRole }) {
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [notice, setNotice] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const listRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open || loaded) return;
    setLoaded(true);
    chatService
      .suggestions()
      .then((s) => {
        setSuggestions(s.suggestions);
        setNotice(s.notice);
      })
      .catch(() => undefined);
  }, [open, loaded]);

  useEffect(() => {
    if (!open) return;
    inputRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight });
  }, [entries, busy, open]);

  const send = async (raw: string) => {
    const message = raw.trim().slice(0, MAX_LENGTH);
    if (!message || busy) return;
    setText("");
    setEntries((e) => [...e, { id: uid(), from: "user", text: message }]);
    setBusy(true);
    try {
      const reply = await chatService.send(message);
      setEntries((e) => [...e, { id: uid(), from: "bot", text: reply.reply, reply }]);
    } catch {
      const text = "The assistant is unavailable at the moment. Please try again later.";
      setEntries((e) => [...e, { id: uid(), from: "bot", text, error: true }]);
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void send(text);
  };

  const last = entries[entries.length - 1];
  const chips = entries.length === 0 ? suggestions : last?.reply && last.reply.suggestions.length > 0 ? last.reply.suggestions : [];

  return (
    <>
      {open && (
        <section
          role="dialog"
          aria-label="TiQO, the TenderIQ assistant"
          className="fixed bottom-22 right-4 z-40 flex h-[min(36rem,calc(100vh-7rem))] w-[min(24rem,calc(100vw-2rem))] animate-slide-up flex-col overflow-hidden rounded-xl border bg-background shadow-pop sm:right-6"
        >
          <header className="flex items-center justify-between gap-2 bg-forest-900 px-4 py-3 text-white">
            <div className="flex items-center gap-2">
              <TiqoMark inverted className="size-8" />
              <div className="leading-tight">
                <p className="text-sm font-semibold">TiQO</p>
                <p className="text-[11px] text-emerald-50/70">TenderIQ assistant · understands English, Banglish and Bangla</p>
              </div>
            </div>
            <button type="button" onClick={() => setOpen(false)} className="rounded-md p-1.5 hover:bg-white/10" aria-label="Close TiQO">
              <X className="size-4" />
            </button>
          </header>

          <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto px-3 py-3" aria-live="polite">
            {notice && <p className="rounded-md bg-sage-50 px-3 py-2 text-[11px] leading-relaxed text-muted-foreground">{notice}</p>}
            {entries.length === 0 && (
              <p className="px-1 text-[13px] text-muted-foreground">
                Welcome to TiQO, the TenderIQ assistant. Ask about tenders, deadlines, eligibility or documents, or select a question below.
              </p>
            )}
            {entries.map((m) => (
              <div key={m.id} className={cn("flex", m.from === "user" ? "justify-end" : "justify-start")}>
                <div
                  className={cn(
                    "max-w-[85%] rounded-lg px-3 py-2 text-[13px] leading-relaxed",
                    m.from === "user" ? "bg-primary text-primary-foreground" : m.error ? "border border-red-200 bg-red-50 text-red-800" : "border bg-card",
                  )}
                >
                  <p className="whitespace-pre-line break-words">{m.text}</p>
                  {m.reply && m.reply.tenders.length > 0 && <TenderList role={role} tenders={m.reply.tenders} onNavigate={() => setOpen(false)} />}
                  {m.reply?.link &&
                    (m.reply.link.url.startsWith("/") ? (
                      <Link to={m.reply.link.url} onClick={() => setOpen(false)} className="mt-2 inline-flex items-center gap-1 text-[12px] font-medium text-primary hover:underline">
                        {m.reply.link.label} →
                      </Link>
                    ) : (
                      <a href={m.reply.link.url} target="_blank" rel="noopener noreferrer" className="mt-2 inline-flex items-center gap-1 text-[12px] font-medium text-primary hover:underline">
                        {m.reply.link.label} <ExternalLink className="size-3" aria-hidden />
                      </a>
                    ))}
                </div>
              </div>
            ))}
            {busy && (
              <div className="flex items-center gap-2 px-1 text-[12px] text-muted-foreground">
                <LoaderCircle className="size-3.5 animate-spin" aria-hidden /> TiQO is thinking…
              </div>
            )}
          </div>

          {chips.length > 0 && !busy && (
            <div className="flex flex-wrap gap-1.5 border-t px-3 py-2">
              {chips.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => void send(s)}
                  className="rounded-full border border-sage-200 bg-sage-50 px-2.5 py-1 text-[11.5px] text-sage-700 hover:bg-sage-100"
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          <form onSubmit={onSubmit} className="flex items-center gap-2 border-t bg-card px-3 py-2.5">
            <input
              ref={inputRef}
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={MAX_LENGTH}
              placeholder="Ask TiQO…"
              aria-label="Message"
              className="h-9 min-w-0 flex-1 rounded-md border border-input bg-background px-3 text-[13px] outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
            <button
              type="submit"
              disabled={busy || !text.trim()}
              className="flex size-9 items-center justify-center rounded-md bg-primary text-primary-foreground hover:bg-primary-hover disabled:opacity-50"
              aria-label="Send"
            >
              <Send className="size-4" />
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={open ? "Close TiQO" : "Chat with TiQO"}
        className="fixed bottom-4 right-4 z-40 flex size-14 items-center justify-center rounded-full bg-forest-900 text-white shadow-pop ring-2 ring-emerald-400/40 transition-transform hover:scale-105 sm:right-6"
      >
        {open ? <X className="size-5" /> : <TiqoMark inverted className="size-9" />}
      </button>
    </>
  );
}
