/** Server calls of the onboarding feature, and the shapes they return. */
import { api } from "@/shared/api/client";

export const getAuthConfig = () => api.get<{ google_client_id: string | null; first_run?: boolean }>("/auth/config");
export const importCv = (file: File, query: Record<string, unknown>) =>
  api.upload<{
    cv: { skills?: string[]; skill_groups?: { items: string[] }[]; experience?: unknown[] };
    latex: string;
    source?: string;
  }>("/cv/extract", file, query);
export const saveCvDraft = (body: unknown) => api.put("/me/cv/draft", body);
export const createSearch = (body: unknown) => api.post("/me/searches", body);
