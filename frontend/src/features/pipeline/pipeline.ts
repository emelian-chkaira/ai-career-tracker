import type { Job } from "@/shared/api/types";

export type PipeEmail = {
  id: number;
  subject?: string | null;
  sender?: string | null;
  received_at?: string | null;
  category: string;
  summary?: string | null;
  status: string;
  link: string;
};
export type PipeJob = Job & {
  updated_at?: string;
  applied_at?: string | null;
  follow_up_at?: string | null;
  follow_up_note?: string | null;
  emails?: PipeEmail[];
};
export type PipeCompany = { name: string; jobs: number };

/** Companies on the board, the ones with most applications first. */
export function companiesOf(items: PipeJob[]): PipeCompany[] {
  const n = new Map<string, number>();
  for (const j of items) n.set(j.company.name, (n.get(j.company.name) ?? 0) + 1);
  return [...n].map(([name, jobs]) => ({ name, jobs })).sort((a, b) => b.jobs - a.jobs || a.name.localeCompare(b.name));
}

/** Picked companies (none picked = all) and a text found in the title, the company or an e-mail subject. */
export function filterPipeline(items: PipeJob[], companies: string[], find: string): PipeJob[] {
  const q = find.trim().toLowerCase();
  return items.filter(
    (j) =>
      (!companies.length || companies.includes(j.company.name)) &&
      (!q ||
        [j.title, j.company.name, ...(j.emails ?? []).map((e) => e.subject ?? "")].some((t) =>
          t.toLowerCase().includes(q),
        )),
  );
}

/** The order of the list: what needs you most comes first, closed applications last. */
const ATTENTION = [
  "offer",
  "final_round",
  "interview",
  "team_match",
  "assessment",
  "screening",
  "applied",
  "shortlisted",
  "accepted",
  "rejected",
  "withdrawn",
  "skipped",
];
export const byAttention = (stages: string[]) =>
  [...stages].sort((a, b) => ATTENTION.indexOf(a) - ATTENTION.indexOf(b));
