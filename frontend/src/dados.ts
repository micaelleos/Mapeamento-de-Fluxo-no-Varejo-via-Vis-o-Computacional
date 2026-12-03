// Consultas compartilhadas (TanStack Query), com os intervalos de atualização da spec (FR-006).
import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const useStatus = (loja: string | null) =>
  useQuery({ queryKey: ["status", loja], queryFn: () => api.status(loja!), enabled: !!loja, refetchInterval: 5_000 });

export const useAoVivo = (loja: string | null, ativo = true) =>
  useQuery({ queryKey: ["ao-vivo", loja], queryFn: () => api.aoVivo(loja!), enabled: !!loja && ativo, refetchInterval: 1_000 });

export const useAnalise = (loja: string | null, minutos: number) =>
  useQuery({ queryKey: ["analise", loja, minutos], queryFn: () => api.analise(loja!, minutos), enabled: !!loja,
             refetchInterval: 30_000, placeholderData: (anterior) => anterior });

export const useConfig = (loja: string | null) =>
  useQuery({ queryKey: ["config", loja], queryFn: () => api.config(loja!), enabled: !!loja, refetchInterval: 30_000 });

export const useImagens = (loja: string | null) =>
  useQuery({ queryKey: ["imagens", loja], queryFn: () => api.imagens(loja!), enabled: !!loja, refetchInterval: 60_000, staleTime: 30_000 });
