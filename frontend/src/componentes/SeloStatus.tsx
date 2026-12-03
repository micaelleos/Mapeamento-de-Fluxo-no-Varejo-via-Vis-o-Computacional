import type { Status } from "../api";

const ROTULO: Record<string, string> = {
  processando: "Ao vivo", pausada: "Pausada", preparando: "Preparando", erro: "Erro",
};

/** Selo do topo: "Ao vivo" (ciano, pulsando) quando a loja está online e processando. */
export function SeloStatus({ status }: { status?: Status }) {
  if (!status) return null;
  const estado = status.atual?.estado ?? null;
  if (!status.online) return <span className="selo-vivo off"><span className="ponto" />Loja offline</span>;
  const on = estado === "processando";
  return (
    <span className={`selo-vivo ${on ? "on" : "off"}`} style={on ? undefined : { background: "#FFF2D6", color: "#7A4B00" }}>
      <span className="ponto" style={on ? undefined : { background: "#7A4B00" }} />
      {ROTULO[estado ?? ""] ?? "Online"}
    </span>
  );
}

/** Selo de estado (ok/aviso/erro) no estilo da tela Saúde do sistema. */
export function SeloEstado({ status }: { status?: Status }) {
  if (!status) return <span className="neutro">Carregando…</span>;
  if (!status.online) return <span className="erro">✕ Offline</span>;
  switch (status.atual?.estado) {
    case "processando": return <span className="ok">✓ Em operação</span>;
    case "pausada": return <span className="aviso">❚❚ Pausada</span>;
    case "preparando": return <span className="aviso">◐ Preparando</span>;
    case "erro": return <span className="erro">✕ Erro</span>;
    default: return <span className="neutro">Online</span>;
  }
}
