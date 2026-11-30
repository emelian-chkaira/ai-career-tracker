/** Server calls of the assistant feature, and the shapes they return. */
import { api } from "@/shared/api/client";

export type Msg = { id: number; role: "user" | "assistant"; content: string; model?: string | null; at: string };

export const getAssistantMessages = (jobId: number) => api.get<{ messages: Msg[] }>(`/me/assistant/${jobId}`);
export const askAssistant = (jobId: number, body: unknown) => api.post(`/me/assistant/${jobId}`, body);
export const clearAssistant = (jobId: number) => api.del(`/me/assistant/${jobId}`);
