/** Server calls of the pipeline feature, and the shapes they return. */
import { api } from "@/shared/api/client";
import type { PipeJob } from "./pipeline";

export const getMailEventMessage = (id: number) => api.get<{ subject?: string; sender?: string; body: string }>(`/mail/events/${id}/message`);
export const getPipeline = () => api.get<{ stages: string[]; items: PipeJob[] }>("/me/pipeline");
