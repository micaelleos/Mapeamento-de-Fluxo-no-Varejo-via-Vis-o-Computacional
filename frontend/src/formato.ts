// Números e tempos em pt-BR, no estilo do design ("2 min 18 s", "41%").
const nf = (d = 0) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: d, minimumFractionDigits: 0 });

export const num = (v: number | null | undefined, casas = 0) => (v == null || Number.isNaN(v) ? "—" : nf(casas).format(v));
export const pct = (v: number | null | undefined, casas = 0) => (v == null ? "—" : `${nf(casas).format(v * 100)}%`);
export const pct100 = (v: number | null | undefined) => (v == null ? "—" : `${nf(0).format(v)}%`);

export function duracao(s: number | null | undefined): string {
  if (s == null || Number.isNaN(s)) return "—";
  if (s < 60) return `${nf(s < 10 ? 1 : 0).format(s)} s`;
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const seg = Math.round(s % 60);
  if (h > 0) return `${h} h ${m.toString().padStart(2, "0")} min`;
  return seg ? `${m} min ${seg.toString().padStart(2, "0")} s` : `${m} min`;
}

export function horasTotais(s: number): string {
  if (s < 3600) return duracao(s);
  return `${nf(s < 36000 ? 1 : 0).format(s / 3600)} h`;
}

export function hora(ts: number | null | undefined, comSegundos = false): string {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", ...(comSegundos ? { second: "2-digit" } : {}) });
}

export function haQuanto(s: number | null | undefined): string {
  if (s == null) return "nunca";
  if (s < 2) return "agora";
  if (s < 60) return `${Math.round(s)} s atrás`;
  if (s < 3600) return `${Math.round(s / 60)} min atrás`;
  return `${nf(1).format(s / 3600)} h atrás`;
}

export const nomeCamera = (id: string) => id.replace(/^camera_0*/, "Câmera ");
