/** Server calls of the cv feature, and the shapes they return. */
import { api } from "@/shared/api/client";
import type { DocMeta } from "@/features/fit/api";

export interface Change {
  section: string;
  title: string;
  before: string;
  after: string;
}
export interface Proposal {
  kind: "skill" | "bullet" | "project" | "summary";
  text: string;
  role?: number;
  role_title?: string;
  title?: string;
  tech?: string;
}
export interface Extracted {
  cv: CvData;
  latex: string;
  source?: string;
}
export interface CvData {
  name: string;
  email: string;
  phone: string;
  location: string;
  links: string[];
  summary: string;
  skills: string[];
  languages: string[];
  references?: string[];
  skill_groups?: unknown;
  certifications: string[];
  order?: string[];
  [k: string]: unknown;
}
export interface PdfOut {
  pdf_b64: string;
  engine: string;
  bytes: number;
}
export interface Tailored {
  text: string;
  latex?: string;
  changes?: string[];
  matched: string[];
  gaps: string[];
  match_score: number;
  keywords: string[];
}
export interface AiOut {
  cv: CvData;
  latex: string;
  changes: { section: string; title: string; before: string; after: string }[];
  gaps: string[];
  notes: string;
  job: { title: string; company: string };
}
export interface GapsResult {
  target: string;
  label: string;
  covered: string[];
  proposals: GapProposal[];
  tips: { id: string; text: string }[];
}
export interface GapProposal {
  id: string;
  kind: "skill" | "experience" | "summary";
  section: string;
  term: string;
  text: string;
  why: string;
  index?: number;
  role?: string;
}
export interface RrStatus {
  connected: boolean;
  base_url: string | null;
  default_url: string;
}
export interface RrResume {
  id: string;
  name: string;
  updated_at?: string;
}
export type TailoredForJob = {
  latex: string;
  template: string;
  cover_letter: string | null;
  model: string;
  cv: Record<string, unknown>;
  report: {
    before: Cov;
    after: Cov;
    changes: { section: string; title: string; before: string; after: string }[];
    rejected: { section: string; title?: string; why: string }[];
    gaps: string[];
    notes: string;
    fit?: string;
    poor_match?: string;
    reactive_resume?: { id: string | null; url: string; name: string };
    reactive_resume_error?: string;
  };
};
export type Cov = { matched: string[]; missing: string[]; percent: number };
export type Auto = { on: boolean; stages: string[]; push_rr: boolean; consent: boolean; available_stages: string[] };

export interface Suggestion {
  id: string;
  target: "cv" | "cover";
  label: string;
  prompt: string;
  needs_detail?: boolean;
}
export type Suggestions = { job: { title: string; company: string }; suggestions: Suggestion[] };
export const askCvChat = (body: unknown) =>
  api.post<{ reply: string; changes?: Change[]; cv?: Record<string, unknown> | null; letter?: string | null }>(
    "/me/cv-chat",
    body,
  );
export const getCoachGaps = (jobId: number) => api.get<{ missing: string[] }>(`/me/cv-coach/gaps/${jobId}`);
export const askCoach = (body: unknown) => api.post<{ reply: string; proposals: Proposal[] }>("/me/cv-coach", body);
export const applyCoachProposals = (body: unknown) => api.post("/me/cv-coach/apply", body);
export const getCompilers = () => api.get<{ local: boolean; ai: boolean }>("/cv/compilers");
export const getDocs = (query: Record<string, unknown>) => api.get<{ docs: DocMeta[] }>("/me/docs", query);
export const getDoc = (id: number) =>
  api.get<{ data: Extracted & { template?: string; paper?: string } }>(`/me/docs/${id}`);
export const saveDoc = (docId: number, body: unknown) => api.put(`/me/docs/${docId}`, body);
export const createDoc = (body: unknown) => api.post<{ id: number }>("/me/docs", body);
export const previewPdf = (body: unknown) => api.post<PdfOut>("/cv/preview", body);
export const importCv = (file: File, query: Record<string, unknown>) =>
  api.upload<Extracted>("/cv/extract", file, query);
export const deleteDoc = (docId: number) => api.del(`/me/docs/${docId}`);
export const makeDefaultDoc = (docId: number) => api.post(`/me/docs/${docId}/default`);
export const buildLatex = (body: unknown) => api.post<{ latex: string }>("/cv/latex", body);
export const buildPdf = (body: unknown) => api.post<PdfOut>("/cv/pdf", body);
export const tailorByKeywords = (body: unknown) => api.post<Tailored>("/cv/tailor", body);
export const tailorWithAi = (body: unknown) => api.post<AiOut>("/cv/ai-tailor", body);
export const draftCoverLetter = (body: unknown) => api.post<{ text: string }>("/cv/cover-letter", body);
export const exportToReactiveResume = (body: unknown) => api.post<object>("/cv/rx/export", body);
export const findGaps = (body: unknown) => api.post<GapsResult>("/cv/gaps", body);
export const getLetterDoc = (id: number) => api.get<{ data: { text: string } }>(`/me/docs/${id}`);
export const buildLetterPdf = (body: unknown) => api.post<{ pdf_b64: string; bytes: number }>("/cv/letter-pdf", body);
export const extractLetterText = (file: File, query: Record<string, unknown>) =>
  api.upload<{ text: string }>("/cv/extract-text", file, query);
export const rewriteField = (body: unknown) => api.post<{ text: string }>("/me/tailor/field", body);
export const getRrStatus = () => api.get<RrStatus>("/me/rr");
export const getRrResumes = () => api.get<RrResume[]>("/me/rr/resumes");
export const connectRr = (body: unknown) => api.put("/me/rr", body);
export const disconnectRr = () => api.del("/me/rr");
export const pushToRr = (body: unknown) => api.post<{ url: string }>("/me/rr/push", body);
export const importFromRr = (id: string) => api.post<{ cv: unknown }>(`/me/rr/import/${id}`);
export const getRrPdf = (id: string) => api.get<{ pdf_b64: string }>(`/me/rr/pdf/${id}`);
export const getTailored = (jobId: number) => api.get<TailoredForJob>(`/me/tailor/${jobId}`);
export const getAutoTailor = () => api.get<Auto>("/me/tailor/auto");
export const getRrConnection = () => api.get<{ connected: boolean }>("/me/rr");
export const tailorForJob = (jobId: number, body: unknown) => api.post(`/me/tailor/${jobId}`, body);
export const rebuildTailored = (jobId: number, body: unknown) => api.post(`/me/tailor/${jobId}/rebuild`, body);
export const saveAutoTailor = (body: unknown) => api.put("/me/tailor/auto", body);
export const writeJobCoverLetter = (jobId: number, body: unknown) => api.post(`/me/tailor/${jobId}/cover-letter`, body);
export const buildTailoredPdf = (jobId: number, body: unknown) =>
  api.post<{ pdf_b64: string }>(`/me/tailor/${jobId}/pdf`, body);
export const saveTailored = (jobId: number, body: unknown) => api.put(`/me/tailor/${jobId}`, body);
export const suggestCvChanges = (jobId: number, body: unknown) =>
  api.post<Suggestions>(`/me/cv-chat/suggest/${jobId}`, body);
