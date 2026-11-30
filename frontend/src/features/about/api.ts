/** Server calls of the about feature, and the shapes they return. */
import { useQuery } from "@tanstack/react-query";
import { api } from "@/shared/api/client";

export interface Release {
  version: string;
  date: string;
  sections: Record<string, string[]>;
}

export const getVersion = () => api.get<{ version: string; released: string; changelog: Release[] }>("/version");
export const useVersion = () => useQuery({ queryKey: ["version"], staleTime: 600_000, queryFn: () => getVersion() });
