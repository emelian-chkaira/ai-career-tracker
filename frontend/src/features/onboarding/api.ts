/** Server calls of the onboarding feature, and the shapes they return. */
import { api } from "@/shared/api/client";

export const getAuthConfig = () => api.get<{ google_client_id: string | null; first_run?: boolean }>("/auth/config");
export const uploadCvExtract = (file: File, query: Record<string, unknown>) => api.upload<{ cv: { skills?: string[]; skill_groups?: { items: string[] }[]; experience?: unknown[] }; latex: string; source?: string }>("/cv/extract", file, query);
export const putCvDraft = (body: unknown) => api.put("/me/cv/draft", body);
export const postSearches = (body: unknown) => api.post("/me/searches", body);
