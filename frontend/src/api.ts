// Cliente da API do backend (contratos: specs/001-backend-ingestao-loja/contracts/api.md e
// specs/003-frontend-react/contracts/api-config.md).
import { tokenAtual } from "./auth";

export const API_URL = (import.meta.env.VITE_API_URL ?? "http://localhost:8080").replace(/\/$/, "");

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) {
    super(mensagem);
  }
}

async function requisitar<T>(caminho: string, init: RequestInit = {}): Promise<T> {
  const token = await tokenAtual();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let r: Response;
  try {
    r = await fetch(`${API_URL}${caminho}`, { ...init, headers });
  } catch {
    throw new ErroApi(0, "Não foi possível falar com o backend.");
  }
  if (!r.ok) {
    let detalhe = r.statusText;
    try {
      const j = await r.json();
      detalhe = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {
      /* corpo não-JSON */
    }
    throw new ErroApi(r.status, detalhe);
  }
  return r.json() as Promise<T>;
}

const json = (corpo: unknown, metodo = "POST"): RequestInit => ({
  method: metodo,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(corpo),
});

// ------------------------------------------------------------------ tipos
export type Limites = [number, number, number, number];
export type Zonas = Record<string, [number, number, number, number]>;

export interface Pessoa { id: number; x: number; y: number; n_cameras: number }
export interface AoVivo {
  ts: number | null;
  sessao: number | null;
  pessoas: Pessoa[];
  trilhas: Record<string, [number, number, number][]>;
  limites: Limites | null;
}

export interface CameraStatus { fps: number; frames: number; conectada: boolean }
export interface StatusAtual {
  sessao: number | null;
  ts: number | null;
  estado: "preparando" | "processando" | "pausada" | "erro" | null;
  erro: string | null;
  uptime_s: number | null;
  versao: string | null;
  modelo: string | null;
  dispositivo: string | null;
  fps: number | null;
  lat_ms_media: number | null;
  lat_ms_p95: number | null;
  instantes: number | null;
  cameras: Record<string, CameraStatus> | null;
  pendentes: number | null;
  recursos: { cpu_pct: number | null; ram_pct: number | null; gpu_pct: number | null; gpu_nome?: string | null; gpu_mem_pct?: number | null } | null;
  provisorio?: boolean;
}
export interface PontoHistorico { ts: number; fps: number | null; lat_ms_p95: number | null; gpu_pct: number | null; cpu_pct: number | null; ram_pct: number | null }
export interface Status {
  online: boolean;
  conexao: "online" | "offline" | null;
  ultimo_contato_s: number | null;
  atual: StatusAtual | null;
  historico: PontoHistorico[];
}

export interface Kpis {
  visitantes_unicos: number;
  ocupacao_agora: number;
  ocupacao_media: number;
  ocupacao_pico: number;
  tempo_medio_na_cena_s: number;
  dwell_medio_s: number;
  taxa_engajamento: number;
  eventos_permanencia: number;
  distancia_media_m: number;
  velocidade_media_m_s: number;
}
export interface LinhaZona {
  zona: string;
  visitantes: number;
  engajados: number;
  conversao_parada: number;
  tempo_total_s: number;
  tempo_medio_por_visitante_s: number;
}
export interface MapaCalor { res_m: number; extent: Limites; unidade: string; grade: number[][]; max: number }
export interface Analise {
  de: number;
  ate: number;
  kpis: Kpis;
  por_zona: LinhaZona[];
  zonas: Zonas;
  ocupacao_serie: { freq: string | null; ts: number[]; pessoas: number[] };
  /** ocupação total */
  heatmap: MapaCalor | null;
  /** só pontos andando */
  heatmap_transito: MapaCalor | null;
  /** só pontos em parada */
  heatmap_permanencia: MapaCalor | null;
  config_versao: string;
}

export interface CameraConfig {
  cam_id: string;
  ativa: boolean;
  calibrada: boolean;
  origem_calibracao: "upload" | "config" | null;
  formato_calibracao: string | null;
  calibracao_ts: number | null;
  resolucao: [number, number] | null;
  canal: number | null;
  na_cena: boolean;
}
export interface Config {
  loja: string;
  versao: string;
  limites: Limites | null;
  zonas: Zonas;
  zonas_personalizadas: boolean;
  parametros: Record<string, number>;
  faixas: Record<string, { min: number; max: number }>;
  cameras: CameraConfig[];
  simulacao: { ligada: boolean; atualizado_ts?: number };
}
export interface Imagens { planta_jpg_b64: string | null; limites: Limites | null; cameras: Record<string, string | null> }

// ------------------------------------------------------------------ rotas
const l = (loja: string) => `/api/lojas/${encodeURIComponent(loja)}`;

export const api = {
  lojas: () => requisitar<{ lojas: string[] }>("/api/lojas"),
  aoVivo: (loja: string) => requisitar<AoVivo>(`${l(loja)}/ao-vivo`),
  status: (loja: string) => requisitar<Status>(`${l(loja)}/status`),
  analise: (loja: string, minutos: number) => requisitar<Analise>(`${l(loja)}/analise?minutos=${minutos}`),
  config: (loja: string) => requisitar<Config>(`${l(loja)}/config`),
  salvarConfig: (loja: string, corpo: { zonas?: Zonas; restaurar_zonas?: boolean; parametros?: Record<string, number>; cameras?: Record<string, { ativa: boolean }> }) =>
    requisitar<Config>(`${l(loja)}/config`, json(corpo, "PUT")),
  imagens: (loja: string) => requisitar<Imagens>(`${l(loja)}/imagens`),
  simulacao: (loja: string, ligada: boolean) => requisitar<{ ligada: boolean; publicado: boolean }>(`${l(loja)}/simulacao`, json({ ligada })),
  calibracao: (loja: string, camId: string, arquivo: File) => {
    const fd = new FormData();
    fd.append("arquivo", arquivo);
    return requisitar<{ cam_id: string; formato_origem: string; largura: number; altura: number; aplicada: boolean }>(
      `${l(loja)}/cameras/${encodeURIComponent(camId)}/calibracao`, { method: "POST", body: fd });
  },
};
