/** Server calls of the ai feature, and the shapes they return. */
import { api } from "@/shared/api/client";

export type AiSettings = {
  provider: string | null;
  model: string | null;
  base_url: string | null;
  has_key: boolean;
  task_models?: Record<string, string>;
  style?: AiStyle;
  tasks?: string[];
  tones?: string[];
  resolved?: Record<string, string>;
};
export type AiStyle = { tone?: string; formality?: string; language?: string; avoid?: string[]; instructions?: string };
export type Provider = {
  id: string;
  label: string;
  kind: string;
  needs_key: boolean;
  base_url: string | null;
  models: string[];
  tier: string;
  note: string;
};

export const getAiSettings = () => api.get<AiSettings>("/ai/settings");
export const getAiProviders = () => api.get<Provider[]>("/ai/providers");
export const saveAiSettings = (body: unknown) => api.put("/ai/settings", body);
export const testAi = () => api.post<{ detail: string }>("/ai/test");
