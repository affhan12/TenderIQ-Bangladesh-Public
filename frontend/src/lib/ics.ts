/** iCalendar (.ics) export of tender deadlines, built in the browser (works in demo and API mode). */

export interface DeadlineEvent {
  egpTenderId: string;
  title: string;
  organization: string;
  closingAt: string; // ISO, UTC
  url: string;
}

function stamp(d: Date): string {
  return d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

/** RFC 5545 text escaping and 75-octet line folding (approximate: folds at 73 characters). */
function text(value: string): string {
  return value.replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\r?\n/g, "\\n");
}

function fold(line: string): string {
  const parts: string[] = [];
  for (let i = 0; i < line.length; i += 73) parts.push((i ? " " : "") + line.slice(i, i + 73));
  return parts.join("\r\n");
}

export function buildIcs(events: DeadlineEvent[]): string {
  const now = stamp(new Date());
  const lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TenderIQ Bangladesh//Deadlines//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"];
  for (const e of events) {
    const end = new Date(e.closingAt);
    const start = new Date(end.getTime() - 30 * 60 * 1000);
    lines.push(
      "BEGIN:VEVENT",
      `UID:tenderiq-${e.egpTenderId}@tenderiq`,
      `DTSTAMP:${now}`,
      `DTSTART:${stamp(start)}`,
      `DTEND:${stamp(end)}`,
      fold(`SUMMARY:${text(`Tender ${e.egpTenderId} closes: ${e.title.slice(0, 120)}`)}`),
      fold(`DESCRIPTION:${text(`${e.organization}\nSubmit on e-GP before the closing time.\n${e.url}`)}`),
      fold(`URL:${e.url}`),
      "BEGIN:VALARM",
      "ACTION:DISPLAY",
      "DESCRIPTION:Tender closes tomorrow",
      "TRIGGER:-P1D",
      "END:VALARM",
      "END:VEVENT",
    );
  }
  lines.push("END:VCALENDAR");
  return lines.join("\r\n") + "\r\n";
}

export function downloadIcs(events: DeadlineEvent[], fileName: string): void {
  const blob = new Blob([buildIcs(events)], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function tenderEvent(t: { id: string; egpTenderId: string; title: string; organization: string; closingAt: string }): DeadlineEvent {
  return { egpTenderId: t.egpTenderId, title: t.title, organization: t.organization, closingAt: t.closingAt, url: `${window.location.origin}/app/tenders/${t.id}` };
}
