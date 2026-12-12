import { useEffect, useState } from "react";

/** Tenders picked for side-by-side comparison (kept per browser; at most three). */
const KEY = "tiq_compare";
const EVENT = "tiq-compare-change";
export const MAX_COMPARE = 3;

export function readCompare(): string[] {
  try {
    const v = JSON.parse(window.localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(v) ? v.filter((x) => typeof x === "string").slice(0, MAX_COMPARE) : [];
  } catch {
    return [];
  }
}

function write(ids: string[]): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(ids.slice(0, MAX_COMPARE)));
  } catch {
    /* storage unavailable: the list just is not kept */
  }
  window.dispatchEvent(new Event(EVENT));
}

export function toggleCompare(id: string): "added" | "removed" | "full" {
  const ids = readCompare();
  if (ids.includes(id)) {
    write(ids.filter((x) => x !== id));
    return "removed";
  }
  if (ids.length >= MAX_COMPARE) return "full";
  write([...ids, id]);
  return "added";
}

export function removeCompare(id: string): void {
  write(readCompare().filter((x) => x !== id));
}

export function useCompareList(): string[] {
  const [ids, setIds] = useState<string[]>(() => readCompare());
  useEffect(() => {
    const update = () => setIds(readCompare());
    window.addEventListener(EVENT, update);
    window.addEventListener("storage", update);
    return () => {
      window.removeEventListener(EVENT, update);
      window.removeEventListener("storage", update);
    };
  }, []);
  return ids;
}
