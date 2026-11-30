/** What the job lists remember in this browser tab: the filters in use (shared by Jobs and Internships) and, for each of the two, where you were. */
import { useLayoutEffect, useRef, type RefObject } from "react";

export type Slot = "jobs" | "internships";
type Position = { view: string; top: number; open: number | null };

const read = (key: string) => {
  try {
    return sessionStorage.getItem(key) ?? "";
  } catch {
    return "";
  }
};
const write = (key: string, value: string) => {
  try {
    sessionStorage.setItem(key, value);
  } catch {
    /* storage blocked: nothing is remembered */
  }
};
const slotOf = (internships: boolean): Slot => (internships ? "internships" : "jobs");

/** The level (internship, senior, …) stays with its own list: "Senior" carried over to Internships would match nothing. */
export function saveFilters(search: string, internships: boolean) {
  const p = new URLSearchParams(search);
  const level = new URLSearchParams();
  for (const v of p.getAll("job_type")) level.append("job_type", v);
  p.delete("job_type");
  p.delete("page");
  write("jobs:filters", p.toString());
  write(`jobs:level:${slotOf(internships)}`, level.toString());
}

export const savedFilters = (internships: boolean) =>
  [read("jobs:filters"), read(`jobs:level:${slotOf(internships)}`)].filter(Boolean).join("&");

export function viewKey(search: string, signedIn: boolean) {
  const p = new URLSearchParams(search);
  p.delete("page");
  p.sort();
  return `${signedIn ? "user" : "guest"}?${p.toString()}`;
}

const positionOf = (slot: Slot): Position | null => {
  try {
    return JSON.parse(read(`jobs:pos:${slot}`)) as Position;
  } catch {
    return null;
  }
};
/** Only for the same filters: another search starts at the top. */
export const readPosition = (slot: Slot, view: string) => {
  const p = positionOf(slot);
  return p?.view === view ? p : null;
};
export const savePosition = (slot: Slot, view: string, change: Partial<Omit<Position, "view">>) =>
  write(`jobs:pos:${slot}`, JSON.stringify({ top: 0, open: null, ...readPosition(slot, view), ...change, view }));

/** The list scrolls inside its own pane on wide screens and with the page on narrow ones. */
const ownScroll = (el: HTMLElement) => getComputedStyle(el).overflowY === "auto";

export function useListPosition({
  ref,
  slot,
  view,
  count,
  busy,
  more,
  next,
}: {
  ref: RefObject<HTMLDivElement>;
  slot: Slot;
  view: string;
  count: number;
  busy: boolean;
  more: boolean;
  next(): void;
}) {
  const done = useRef("");
  const id = `${slot}|${view}`;
  useLayoutEffect(() => {
    // put the list back, loading further pages first when the place is below what is loaded
    const el = ref.current;
    if (!el || !count || done.current === id) return;
    const top = readPosition(slot, view)?.top ?? 0;
    const inner = ownScroll(el);
    const reach = inner
      ? el.scrollHeight - el.clientHeight
      : document.documentElement.scrollHeight - window.innerHeight;
    if (top > reach && more) {
      if (!busy) next();
      return;
    }
    if (inner) el.scrollTop = top;
    else window.scrollTo(0, top);
    done.current = id;
  }, [id, count, busy, more]); // eslint-disable-line react-hooks/exhaustive-deps
  useLayoutEffect(() => {
    // layout effect: stops listening before the next page can move the scroll
    const el = ref.current;
    if (!el) return;
    const keep = () => {
      if (done.current === id)
        savePosition(slot, view, { top: Math.round(ownScroll(el) ? el.scrollTop : window.scrollY) });
    };
    el.addEventListener("scroll", keep, { passive: true });
    window.addEventListener("scroll", keep, { passive: true });
    return () => {
      el.removeEventListener("scroll", keep);
      window.removeEventListener("scroll", keep);
    };
  }, [id]); // eslint-disable-line react-hooks/exhaustive-deps
}
