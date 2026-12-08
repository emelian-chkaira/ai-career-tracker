/** Server calls of Outreach: find the addresses companies publish for applicants and write to them from your own Gmail. */
import { api, request } from "@/shared/api/client";

export type Status = {
  gmail: string[];
  ai: boolean;
  ai_external: boolean;
  has_cv_profile: boolean;
  cv_file: { name: string; size: number } | null;
  sent_today: number;
  daily_cap: number;
  signature: string;
  hunter: boolean;
  web: boolean;
  checker: boolean;
  follow_ups_due: number;
};
export type Found = {
  email: string;
  kind: "hiring" | "person" | "general" | "other";
  source: string;
  name: string;
  note: string;
  where: string;
  own_domain: boolean;
  check: string;
  dead: boolean;
};
export type Contacts = {
  found_at: string;
  domain: string | null;
  emails: Found[];
  notes: string[];
  links: { label: string; url: string }[];
};
export type Answer = { from: string; subject: string; at: string; kind: "reply" | "auto" | "bounce"; link: string };
export type Msg = {
  id: string;
  company_id: number;
  company: string;
  job_id: number | null;
  to: string;
  to_name: string;
  from: string;
  subject: string;
  body: string;
  status: "sent" | "draft";
  attached_cv: boolean;
  created_at: string;
  sent_at: string | null;
  follow_up_of: string | null;
  replied: boolean;
  followed_up: boolean;
  follow_up_due: boolean;
  answers: Answer[];
};
export type CompanyRow = {
  id: number;
  name: string;
  city: string | null;
  country: string | null;
  website: string | null;
  jobs: number;
  outreach: { sent: number; drafts: number; replied: boolean; last: string | null; found: number } | null;
};
export type CompanyDetail = {
  id: number;
  name: string;
  city: string | null;
  country: string | null;
  website: string | null;
  careers_url: string | null;
  description: string;
  jobs: { id: number; title: string; url: string; location: string | null; job_type: string | null }[];
  contacts: Contacts | null;
  messages: Msg[];
};
export type DraftIn = {
  company_id: number;
  job_id: number | null;
  to_name: string;
  notes: string;
  language: string;
  consent: boolean;
  follow_up_of: string | null;
};
export type SendIn = {
  company_id: number;
  job_id: number | null;
  to: string;
  to_name: string;
  subject: string;
  body: string;
  attach_cv: boolean;
  mode: "send" | "draft";
  follow_up_of: string | null;
  force?: boolean;
};
export type SettingsIn = {
  daily_cap?: number;
  signature?: string;
  hunter_key?: string;
  tavily_key?: string;
  zerobounce_key?: string;
};
export type Filters = {
  countries: string[];
  city: string;
  domain: string;
  keyword: string;
  source: "all" | "following" | "pipeline";
  sectors: string[];
  sponsors_only: boolean;
  tech_only: boolean;
  internships_only: boolean;
  skip_contacted: boolean;
};
export type Options = {
  countries: { code: string; name: string; companies: number }[];
  domains: string[];
  sources: { following: number; pipeline: number };
  preferred: Filters;
};
export type Match = {
  total: number;
  known_tech: number;
  unsearched: number;
  sample: { id: number; name: string; city: string | null; interns: number }[];
};
export type Row = {
  company_id: number;
  company: string;
  city: string | null;
  country: string | null;
  website: string | null;
  to: string | null;
  verdict: string | null;
  emails: Found[];
  intern_title: string | null;
  tech: string;
  status: "ready" | "no address" | "not searched" | "duplicate" | "not confirmed tech" | "draft" | "sent" | "replied";
  note: string;
  included: boolean;
};
export type Template = { subject: string; body: string };
export type List = {
  rows: Row[];
  template: Template;
  problems: string[];
  filters: Filters | null;
  hunter_waiting: number;
  web_waiting: number;
  check_waiting: number;
};
export type Task = {
  kind: "search" | "web" | "check" | "hunter" | "boards" | "send" | "draft";
  running: boolean;
  total: number;
  done: number;
  current: string;
  note: string;
  errors: string[];
};
export type Service = "web" | "hunter" | "check";

const B = "/outreach";
const C = `${B}/campaign`;

export const getStatus = () => api.get<Status>(`${B}/status`);
export const saveSettings = (body: SettingsIn) => api.put(`${B}/settings`, body);
export const uploadCv = (file: File) => request("PUT", `${B}/cv`, { raw: file, query: { name: file.name } });
export const deleteCv = () => api.del(`${B}/cv`);
export const searchCompanies = (q: string) => api.get<CompanyRow[]>(`${B}/companies`, { q });
export const getCompany = (id: number) => api.get<CompanyDetail>(`${B}/companies/${id}`);
export const findAddresses = (id: number, hunter: boolean) =>
  api.post<Contacts>(`${B}/companies/${id}/find`, { hunter });
export const addAddress = (id: number, body: { email: string; name: string; note: string }) =>
  api.post<Contacts>(`${B}/companies/${id}/contacts`, body);
export const writeDraft = (body: DraftIn) =>
  api.post<{ subject: string; body: string; warnings: string[] }>(`${B}/draft`, body);
export const sendMail = (body: SendIn) => api.post<Msg>(`${B}/send`, body);
export const getMessages = () => api.get<Msg[]>(`${B}/messages`);
export const forgetMessage = (id: string) => api.del(`${B}/messages/${id}`);
export const checkReplies = () =>
  api.post<{ checked: number; replied: number; automatic: number; bounced: number; errors: number }>(
    `${B}/check-replies`,
  );

export const getOptions = () => api.get<Options>(`${C}/options`);
export const countMatches = (filters: Filters) => api.post<Match>(`${C}/match`, filters);
export const startSearch = (body: Filters & { limit: number }) => api.post<Task>(`${C}/search`, body);
export const getTask = () => api.get<{ task: Task | null }>(`${C}/task`);
export const stopTask = () => api.post(`${C}/task/stop`);
export const getList = () => api.get<List>(`${C}/list`);
export const updateRow = (id: number, body: { to?: string; included?: boolean }) => api.put(`${C}/list/${id}`, body);
export const clearList = (onlyEmpty: boolean) => api.del(`${C}/list?only_empty=${onlyEmpty}`);
export const getAdvertOptions = (country: string) =>
  api.get<{ words: string[]; unavailable: string | null }>(`${C}/adverts`, { country });
export const searchAdverts = (body: { country: string; city: string; words: string[]; per_word: number }) =>
  api.post<Task>(`${C}/adverts`, body);
export const getServiceAccount = (service: Service) =>
  api.get<{ key: boolean; left: number | null }>(`${C}/${service}`);
export const runService = (service: Service, limit?: number) =>
  api.post<Task>(`${C}/${service}`, limit ? { limit } : {});
export const saveTemplate = (body: Template) => api.put<{ problems: string[] }>(`${C}/template`, body);
export const getPreview = (id: number) => api.get<Template & { to: string | null }>(`${C}/preview/${id}`);
export const runCampaign = (mode: "send" | "draft", company_ids: number[], attach_cv: boolean) =>
  api.post<Task>(`${C}/run`, { mode, company_ids, attach_cv });
