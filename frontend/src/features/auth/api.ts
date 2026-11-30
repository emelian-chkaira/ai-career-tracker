/** Server calls of the auth feature, and the shapes they return. */
import { api } from "@/shared/api/client";
import type { User, TokenOut } from "@/shared/api/types";

export const requestPasswordReset = (body: unknown) => api.post("/auth/forgot", body);
export const resetPassword = (body: unknown) => api.post("/auth/reset", body);
export const confirmEmailAddress = (body: unknown) => api.post("/auth/verify", body);
export const resendVerification = () => api.post("/auth/verify/send");
export const getMe = () => api.get<User>("/auth/me");
export const signIn = (body: unknown) => api.post<TokenOut>("/auth/login", body);
export const signUp = (body: unknown) => api.post<TokenOut>("/auth/register", body);
export const signInWithGoogle = (body: unknown) => api.post<TokenOut>("/auth/google", body);
export const signOut = () => api.post("/auth/logout");
export const updateProfile = (body: unknown) => api.put<User>("/auth/profile", body);
export const getAuthConfig = () => api.get<{ google_client_id: string | null }>("/auth/config");
