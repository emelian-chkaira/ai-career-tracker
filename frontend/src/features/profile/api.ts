/** Server calls of the profile feature, and the shapes they return. */
import { api } from "@/shared/api/client";

export type Sess = { id: string; started: string; last_active: string; expires_at: string };

export const getSessions = () => api.get<Sess[]>("/me/sessions");
export const exportMyData = () => api.get<unknown>("/me/export");
export const deleteAccount = (body: unknown) => api.post("/me/account/delete", body);
export const changePassword = (body: unknown) => api.post("/auth/password", body);
/** Without an id: every device, this one included. */
export const endSession = (id?: string) => api.del(id ? `/me/sessions/${id}` : "/me/sessions");
