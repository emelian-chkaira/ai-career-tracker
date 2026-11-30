/** Server calls of the auth feature, and the shapes they return. */
import { api } from "@/shared/api/client";
import type { User, TokenOut } from "@/shared/api/types";

export const postAuthForgot = (body: unknown) => api.post("/auth/forgot", body);
export const postAuthReset = (body: unknown) => api.post("/auth/reset", body);
export const postAuthVerify = (body: unknown) => api.post("/auth/verify", body);
export const postAuthVerifySend = () => api.post("/auth/verify/send");
export const getAuthMe = () => api.get<User>("/auth/me");
export const postAuthLogin = (body: unknown) => api.post<TokenOut>("/auth/login", body);
export const postAuthRegister = (body: unknown) => api.post<TokenOut>("/auth/register", body);
export const postAuthGoogle = (body: unknown) => api.post<TokenOut>("/auth/google", body);
export const postAuthLogout = () => api.post("/auth/logout");
export const putAuthProfile = (body: unknown) => api.put<User>("/auth/profile", body);
export const getAuthConfig = () => api.get<{ google_client_id: string | null }>("/auth/config");
