import type { ReactNode } from "react";
import { ErroApi } from "../api";
import { useLoja } from "../loja";

/** Mostra erro de rede/API no topo da página (o polling segue tentando). */
export function AvisoErro({ erro }: { erro: unknown }) {
  if (!erro) return null;
  const e = erro as ErroApi;
  const msg = e.status === 0 ? "Backend fora do ar — tentando de novo automaticamente." :
    e.status === 401 ? "Sessão expirada. Entre novamente." : `Erro ${e.status ?? ""}: ${e.message}`;
  return <div className="aviso-topo" role="alert">{msg}</div>;
}

/** Bloqueia a página enquanto não há loja (backend sem nenhuma loja ainda). */
export function ComLoja({ children }: { children: (loja: string) => ReactNode }) {
  const { loja, erroLojas } = useLoja();
  if (erroLojas) return <AvisoErro erro={erroLojas} />;
  if (!loja) return <p className="subtitulo">Carregando lojas…</p>;
  return <>{children(loja)}</>;
}
