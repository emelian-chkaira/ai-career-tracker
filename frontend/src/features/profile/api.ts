/** Server calls of the profile feature, and the shapes they return. */
import { api } from "@/shared/api/client";

export type Sess = { id: string; started: string; last_active: string; expires_at: string };

export const getSessions = () => api.get<Sess[]>("/me/sessions");
export const getExport = () => api.get<unknown>("/me/export");
export const postAccountDelete = (body: unknown) => api.post("/me/account/delete", body);
export const postAuthPassword = (body: unknown) => api.post("/auth/password", body);
/** Without an id: every device, this one included. */
export const deleteSession = (id?: string) => api.del(id ? `/me/sessions/${id}` : "/me/sessions");
