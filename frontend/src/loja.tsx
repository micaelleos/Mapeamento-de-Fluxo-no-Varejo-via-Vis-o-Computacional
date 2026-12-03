// Loja e período selecionados (guardados no localStorage).
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const PERIODOS = [
  { minutos: 15, rotulo: "15 min" },
  { minutos: 60, rotulo: "1 h" },
  { minutos: 360, rotulo: "6 h" },
  { minutos: 1440, rotulo: "24 h" },
] as const;

type Estado = {
  lojas: string[];
  loja: string | null;
  setLoja: (l: string) => void;
  minutos: number;
  setMinutos: (m: number) => void;
  erroLojas: Error | null;
};
const Contexto = createContext<Estado | null>(null);

function lembrado<T>(chave: string, padrao: T): [T, (v: T) => void] {
  const [v, setV] = useState<T>(() => {
    try {
      const s = localStorage.getItem(chave);
      return s ? (JSON.parse(s) as T) : padrao;
    } catch {
      return padrao;
    }
  });
  return [v, (n: T) => {
    setV(n);
    localStorage.setItem(chave, JSON.stringify(n));
  }];
}

export function ProvedorLoja({ children }: { children: ReactNode }) {
  const q = useQuery({ queryKey: ["lojas"], queryFn: api.lojas, refetchInterval: 60_000 });
  const lojas = q.data?.lojas ?? [];
  const [loja, setLoja] = lembrado<string | null>("vizora.loja", null);
  const [minutos, setMinutos] = lembrado<number>("vizora.minutos", 60);
  useEffect(() => {
    if (lojas.length && (!loja || !lojas.includes(loja))) setLoja(lojas[0]);
  }, [lojas.join(","), loja]); // eslint-disable-line react-hooks/exhaustive-deps
  const atual = loja && lojas.includes(loja) ? loja : lojas[0] ?? null;
  return (
    <Contexto.Provider value={{ lojas, loja: atual, setLoja, minutos, setMinutos, erroLojas: q.error as Error | null }}>
      {children}
    </Contexto.Provider>
  );
}

export function useLoja(): Estado {
  const s = useContext(Contexto);
  if (!s) throw new Error("useLoja fora do ProvedorLoja");
  return s;
}
