import {
  useMutation,
  useQuery,
  useQueryClient,
  keepPreviousData,
  useInfiniteQuery,
  type InfiniteData,
} from "@tanstack/react-query";
import { useEffect } from "react";
import { api } from "@/shared/api/client";
import type { Job, SearchParams, SearchResult } from "@/shared/api/types";

export const useJobSearch = (p: SearchParams) =>
  useQuery({
    queryKey: ["jobs", p],
    queryFn: () => api.get<SearchResult>("/jobs", p as Record<string, unknown>),
    placeholderData: keepPreviousData,
  });
/** All pages so far, one after the other. Changing the search starts again at page 1. */
export function useJobFeed(p: SearchParams) {
  const { page: _drop, ...base } = p;
  void _drop;
  const q = useInfiniteQuery({
    queryKey: ["jobs", base],
    initialPageParam: 1,
    placeholderData: keepPreviousData,
    // coming back to the list must find it as it was left: keep the loaded pages for a while and do not reshuffle them on every return
    staleTime: 5 * 60_000,
    gcTime: 30 * 60_000,
    refetchOnWindowFocus: false,
    queryFn: ({ pageParam }) => api.get<SearchResult>("/jobs", { ...base, page: pageParam } as Record<string, unknown>),
    getNextPageParam: (last) => (last.page * last.limit < last.total ? last.page + 1 : undefined),
  });
  const first = q.data?.pages[0];
  const data: SearchResult | undefined = first && { ...first, items: q.data!.pages.flatMap((x) => x.items) };
  return {
    data,
    isPrevious: q.isPlaceholderData,
    isFetching: q.isFetching,
    loadingMore: q.isFetchingNextPage,
    error: q.error,
    more: !!q.hasNextPage,
    next: () => {
      if (q.hasNextPage && !q.isFetching) q.fetchNextPage();
    },
  };
}
/** Opening a job can reveal its posting date (read from the employer's page): the cards already on screen must say the same. */
export function useJob(id: number | null) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["job", id], enabled: id != null, queryFn: () => api.get<Job>(`/jobs/${id}`) });
  const found = q.data?.posted_at;
  useEffect(() => {
    if (id == null || !found) return;
    const fix = (r: SearchResult): SearchResult =>
      r.items.some((j) => j.id === id && j.posted_at !== found)
        ? { ...r, items: r.items.map((j) => (j.id === id ? { ...j, posted_at: found } : j)) }
        : r;
    qc.setQueriesData<SearchResult | InfiniteData<SearchResult>>({ queryKey: ["jobs"] }, (d) => {
      if (!d) return d;
      if (!("pages" in d)) return fix(d);
      const pages = d.pages.map(fix);
      return pages.some((p, i) => p !== d.pages[i]) ? { ...d, pages } : d;
    });
  }, [id, found, qc]);
  return q;
}
export const useSuggest = (q: string) =>
  useQuery({
    queryKey: ["suggest", q],
    enabled: q.trim().length >= 2,
    queryFn: () => api.get<{ skills: string[]; companies: string[]; titles: string[] }>("/jobs/suggest", { q }),
    staleTime: 60_000,
  });

export function useSetStage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, stage, notes }: { id: number; stage?: string; notes?: string }) =>
      api.put(`/me/jobs/${id}`, { stage, notes }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["job"] });
      qc.invalidateQueries({ queryKey: ["pipeline"] });
      qc.invalidateQueries({ queryKey: ["track"] });
      qc.invalidateQueries({ queryKey: ["stats"] });
    },
  });
}
export const liveSearch = (q: string) => api.post<{ task_id: number }>("/jobs/live-search", {}, { q });
export const taskStatus = (id: number) =>
  api.get<{ id: number; status: string; progress: Record<string, unknown> | null }>(`/tasks/${id}`);

export type Coverage = {
  countries: Country[];
  worker: { state: string; next_start: string | null; why: string };
  active: boolean;
};
export type Country = {
  code: string;
  name: string;
  collected: boolean;
  jobs: number;
  employers: number;
  to_read: number;
  finding: string | null;
  phase: "off" | "finding_employers" | "reading" | "ready";
};
export type CrawlResult = { added: string[]; discovering: string[]; requested: string[] };
export interface MailEv {
  id: number;
  subject: string | null;
  sender: string | null;
  category: string;
  summary: string | null;
  received_at: string | null;
  status: string;
}

export const getCoverage = (query: Record<string, unknown>) => api.get<Coverage>("/jobs/coverage", query);
export const collectCountries = (body: unknown) => api.post<CrawlResult>("/jobs/coverage/collect", body);
export const getJobEmails = (jobId: number) => api.get<{ items: MailEv[] }>(`/mail/events?job_id=${jobId}`);
export const getBestFitJobs = (query: Record<string, unknown>) => api.get<SearchResult>("/jobs", query);
