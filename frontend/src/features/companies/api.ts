/** Server calls of the companies feature, and the shapes they return. */
import { api } from "@/shared/api/client";
import type { Company } from "@/shared/api/types";

export type F = { company_id: number };
export interface WatchlistPageF {
  company_id: number;
  name: string;
  alert_frequency: string;
}

export const getCompanies = (query: Record<string, unknown>) =>
  api.get<{ items: Company[]; total: number; limit: number; page: number }>("/companies", query);
export const getFollowing = () => api.get<F[]>("/me/following");
export const unfollowCompany = (companyId: number) => api.del(`/me/following/${companyId}`);
export const followCompany = (companyId: number, body: unknown) => api.post(`/me/following/${companyId}`, body);
export const getWatchlist = () => api.get<WatchlistPageF[]>("/me/following");
