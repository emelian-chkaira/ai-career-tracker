/** Server calls of the admin feature, and the shapes they return. */
import { api, request } from "@/shared/api/client";

export type WorkerRow = {
  id: string;
  pid?: number;
  host?: string;
  state: string;
  task?: string | null;
  task_id?: number | null;
  inflight: number;
  lead: boolean;
  old: boolean;
  seen_seconds: number;
};
export type WorkerStatus = {
  workers?: WorkerRow[];
  state: "running" | "idle" | "paused" | "stopped";
  seen_seconds: number | null;
  pid?: number;
  host?: string;
  inflight: number;
  task?: string | null;
  allowed: boolean;
  why: string;
  next_start: string | null;
  note: string;
};
export type WorkerInfo = Worker;
export type Overview = { enabled: boolean; installed: boolean; every_hours: number; health: Health[]; plan: Plan };
export type Health = {
  site: string;
  label: string;
  note: string;
  enabled: boolean;
  resting_until: string | null;
  last_ok?: string;
  last_run?: string;
  last_error?: string;
  error_at?: string;
  kind?: string;
  found_total?: number;
  found_last?: number;
  blocks_in_row?: number;
};
export type Plan = {
  sites: string[];
  terms: { term: string; from: string }[];
  countries: string[];
  searches: { term: string; country: string; boards: { site: string; where: string; skip: string | null }[] }[];
  dropped: number;
  total: number;
  cursor: number | null;
  cap: number;
  results_per_board: number;
  requests: number;
};
export type Task = {
  id: number;
  kind: string;
  status: string;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
  progress?: {
    done?: number;
    total?: number;
    current?: string;
    found?: number;
    new_jobs?: number;
    blocked?: number;
    errors?: number;
    skipped?: number;
    log?: string[];
    per_site?: Record<string, { found: number; new: number; errors: number; skipped: number }>;
    plan?: { terms: string[]; countries: string[]; sites: string[] };
  };
};
export type Stats = {
  companies: number;
  companies_scanned: number;
  companies_with_jobs: number;
  open_jobs: number;
  users: number;
  sponsors: number;
  scan_outcomes: { note: string; n: number }[];
};
export type Schedule = {
  enabled: boolean;
  days: number[];
  start: string;
  end: string;
  tz: string;
  revisit_hours: number;
  parallel: number;
  allowed_now: boolean;
  why: string;
  next_start: string | null;
};
export type Policy = {
  countries: string[];
  keep_remote: boolean;
  keep_domains: string[];
  saved_domains?: string[];
  max_job_age_days: number;
  delete_expired_after_days: number;
  by_age: Record<string, number>;
  by_country: Record<string, number>;
  places: {
    countries: { code: string; name: string; regions: string[] }[];
    regions: { key: string; label: string; countries: string[] }[];
  };
};
export type Pipeline = {
  discover: { companies: number; by_source: { source: string; n: number }[]; last: Last };
  locate: { with_careers_page: number; with_job_system: number; not_found: number; never_visited: number };
  read: { visited_hour: number; visited_day: number; due: number; revisit_hours: number; parallel: number };
  understand: {
    open_jobs: number;
    embedded: number;
    by_sector: { key: string; n: number }[];
    by_mode: { key: string; n: number }[];
  };
  keep: {
    countries: string[];
    keep_remote: boolean;
    max_job_age_days: number;
    delete_expired_after_days: number;
    new_day: number;
    expired_day: number;
  };
  notify: { saved_searches: number; alerts_day: number; emails_pending: number };
  boards: { enabled: boolean; jobs: number; last: Last; every_hours: number };
};
export type Last = { kind: string; status: string; at: string | null } | null;
export type Filters = { companies: Record<string, Opt[]>; jobs: Record<string, Opt[]> };
export type Opt = { value: string; n: number };
export type TaskRow = {
  waiting?: Waiting | null;
  id: number;
  kind: string;
  status: string;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
  progress?: Record<string, unknown> | null;
};
export type Waiting = {
  why: "no_worker" | "conflict" | "busy" | "next";
  task_id?: number | null;
  kind?: string | null;
  workers?: number;
};
export type SourceHealthReport = {
  totals: { companies: number; never_scanned: number; failing: number; stale: number };
  by_ats: { ats: string; companies: number; failing: number; open_jobs: number }[];
  failing: {
    id: number;
    name: string;
    ats: string | null;
    fail_count: number;
    last_scan: string | null;
    scan_note: string | null;
  }[];
};
export type FocusPolicy = {
  keep_domains: string[];
  keep_sectors: string[];
  saved_domains: string[];
  saved_sectors: string[];
  fields_mode: Mode;
  derived: { sectors: string[]; domains: string[]; users: number };
  max_job_age_days: number;
  delete_expired_after_days: number;
  by_domain: Record<string, number>;
  by_sector: Record<string, number>;
};
export type Mode = "auto" | "manual" | "all";
export type Perf = {
  browser_slots: number;
  scan_threads: number;
  page_wait_ms: number;
  ats_first: boolean;
  internship_pass: boolean;
  parallel: number;
  defaults: { browser_slots: number; scan_threads: number; page_wait_ms: number };
};
export type Sched = Record<string, unknown> & { parallel: number };
export type StoragePolicy = {
  keep_domains: string[];
  saved_domains?: string[];
  max_job_age_days: number;
  delete_expired_after_days: number;
  by_domain: Record<string, number>;
  defaults: { keep_domains: string[]; max_job_age_days: number; delete_expired_after_days: number };
};
export type TaskRecord = {
  id: number;
  kind: string;
  status: string;
  progress?: Record<string, unknown>;
  error?: string | null;
  created_at: string;
  finished_at?: string | null;
};
export type AdminUser = { id: string; email: string; role: string; active: boolean; created_at: string };
export type Worker = {
  status?: WorkerStatus;
  schedule?: {
    enabled: boolean;
    days: number[];
    start: string;
    end: string;
    tz: string;
    revisit_hours: number;
    parallel: number;
  };
  tasks?: { id: number; kind: string; started_at: string | null }[];
  running: boolean;
  idle_seconds: number | null;
  total: number;
  due: number;
  rate_per_min: number;
  eta_minutes: number | null;
  open_jobs: number;
  new_jobs_hour: number;
  saved_careers_pages: number;
  per_min: { t: string; n: number }[];
  recent: { name: string; ats: string | null; note: string | null; at: string }[];
};

export const getBoards = () => api.get<Overview>("/admin/boards");
export const getBoardTasks = () => api.get<Task[]>("/admin/tasks");
export const planBoardSearch = (body: unknown) => api.post<Plan>("/admin/boards/plan", body);
export const startTask = (body: unknown) => api.post<{ id: number }>("/admin/tasks", body);
export const scanCompany = (id: number) => api.post(`/admin/companies/${id}/scan`);
export const deleteCompany = (id: number) => api.del(`/admin/companies/${id}`);
export const updateCompany = (id: number, body: unknown) => api.patch(`/admin/companies/${id}`, body);
export const addCompanies = (body: unknown) =>
  api.post<{ added: number; already_known: number; ignored: string[] }>("/admin/companies/bulk", body);
export const getCrawlStats = () => api.get<Stats>("/admin/stats");
export const getWorkerInfo = () => api.get<WorkerInfo>("/admin/worker");
export const setScheduleEnabled = (body: unknown) => api.put("/admin/schedule", body);
export const getSchedule = () => api.get<Schedule>("/admin/schedule");
export const saveSchedule = (body: unknown) => api.put<Schedule>("/admin/schedule", body);
export const getPolicy = () => api.get<Policy>("/admin/policy");
export const savePolicy = (body: unknown) => api.put("/admin/policy", body);
export const purgeOldJobs = (body: unknown) => api.post<Record<string, number>>("/admin/maintenance/purge", body);
export const changeJobs = (body: unknown) => api.post<{ changed: number }>("/admin/jobs/bulk", body);
export const getCrawlPipeline = () => api.get<Pipeline>("/admin/pipeline");
export const getCatalogueFilters = () => api.get<Filters>("/admin/filters");
export const controlTask = (id: number, action: string) => api.post(`/admin/tasks/${id}/${action}`);
export const getRunningTasks = () => api.get<TaskRow[]>("/admin/tasks");
export const getSourceHealth = () => api.get<SourceHealthReport>("/admin/source-health");
export const getFocusPolicy = () => api.get<FocusPolicy>("/admin/policy");
export const getPerformance = () => api.get<Perf>("/admin/perf");
export const savePerformance = (body: unknown) => api.put<Perf>("/admin/perf", body);
export const getScheduleForPerf = () => api.get<Sched>("/admin/schedule");
export const resetPerformance = () => api.del("/admin/perf");
export const getStoragePolicy = () => api.get<StoragePolicy>("/admin/policy");
export const resetPolicy = () => api.del("/admin/policy");
export const previewMaintenance = (id: string) => api.get<Record<string, number>>(`/admin/maintenance/${id}/preview`);
export const runMaintenance = (id: string, body: unknown) =>
  api.post<Record<string, number>>(`/admin/maintenance/${id}`, body);
export const getTaskHistory = () => api.get<TaskRecord[]>("/admin/tasks");
export const clearFinishedTasks = () => api.del<{ removed: number }>("/admin/tasks");
export const cancelTask = (id: number) => api.post(`/admin/tasks/${id}/cancel`);
export const getUsers = () => api.get<AdminUser[]>("/admin/users");
export const updateUser = (id: string, body: unknown) => api.patch(`/admin/users/${id}`, body);
export const getWorkerStatus = () => api.get<Worker>("/admin/worker");
/** One page of any admin list. */
export const getAdminPage = <T>(path: string, query: Record<string, unknown>) =>
  api.get<{ items: T[]; total: number }>(path, query);
/** A download as text (the CSV exports). */
export const downloadText = (path: string) => request<string>("GET", path);
