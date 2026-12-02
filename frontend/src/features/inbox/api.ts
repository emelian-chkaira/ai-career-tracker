/** Server calls of the inbox feature, and the shapes they return. */
import { api } from "@/shared/api/client";
import type { AiSettings } from "@/features/ai/api";

export type Events = { items: Ev[]; counts: { category: Record<string, number>; status: Record<string, number> } };
export type Ev = {
  id: number;
  category: string;
  company?: string | null;
  role?: string | null;
  location?: string | null;
  event_date?: string | null;
  summary?: string | null;
  subject?: string | null;
  sender?: string | null;
  received_at?: string | null;
  confidence: number;
  classifier: string;
  status: string;
  company_known?: string | null;
  job?: { id: number; title: string } | null;
  suggested_stage?: string | null;
  archived?: boolean;
};
export type Account = {
  id: number;
  provider?: string;
  label: string;
  username: string;
  days_back: number;
  last_sync_at?: string | null;
  last_error?: string | null;
};
export type Prog = {
  phase?: string;
  scanned?: number;
  total?: number;
  found?: number;
  skipped?: number;
  duplicate?: number;
  ai_failed?: number;
  ai_error?: string;
};
export type Run = { id: number; status: string; at: string; error?: string | null; stats: Record<string, number> };

export const getMailEvents = (query?: Record<string, unknown>) => api.get<Events>("/mail/events", query);
export const getAiSettings = () => api.get<AiSettings>("/ai/settings");
export const getMailAccounts = () => api.get<Account[]>("/mail/accounts");
export const getGmailStatus = () => api.get<{ configured: boolean; redirect_uri: string }>("/mail/gmail/status");
export const connectGmail = (body: unknown) => api.post<{ url: string }>("/mail/gmail/start", body);
export const startMailSync = (body: unknown) => api.post<{ task_id: number }>("/mail/sync", body);
export const getMailSyncStatus = (task_id: number) =>
  api.get<{ status: string; progress: Prog; error?: string }>(`/mail/sync/${task_id}`);
export const deleteMailAccount = (id: number) => api.del(`/mail/accounts/${id}`);
export const actOnMailEvent = (id: number, action: string) =>
  api.post<{ stage?: string | null }>(`/mail/events/${id}/${action}`);
export const updateMailEvent = (id: number, body: unknown) => api.patch(`/mail/events/${id}`, body);
export const bulkMailEvents = (body: unknown) => api.post("/mail/events/bulk", body);
export const deleteMailEvents = () => api.del("/mail/events");
export const undoMailEvent = (id: number) => api.post<{ stage?: string | null }>(`/mail/events/${id}/undo`);
export const getMailSyncHistory = () => api.get<Run[]>("/mail/sync-history");
