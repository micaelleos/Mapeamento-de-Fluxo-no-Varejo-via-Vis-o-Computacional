// Planta da loja em vista de topo, em metros. Camadas: imagem da planta, mapa de calor, zonas,
// rastros e pessoas. Linha 0 da imagem e da grade = y mínimo (igual ao backend), então y cresce
// para baixo na tela.
import { useEffect, useMemo, useRef, useState } from "react";
import type { Limites, Pessoa, Zonas } from "../api";

export interface DestaqueZona { borda?: string; fundo?: string; texto?: string }

interface Props {
  limites: Limites | null | undefined;
  plantaB64?: string | null;
  heatmap?: { grade: number[][]; max: number; extent: Limites } | null;
  zonas?: Zonas;
  destaques?: Record<string, DestaqueZona>;
  pessoas?: Pessoa[];
  trilhas?: Record<string, [number, number, number][]>;
  opacidadePlanta?: number;
  vazio?: string;
  rotulo: string;
}

const LARGURA = 1200;

function corCalor(t: number): [number, number, number, number] {
  // ciano → laranja → vermelho (escala do design)
  const a: [number, number, number] = [0, 209, 255], b: [number, number, number] = [255, 170, 0], c: [number, number, number] = [255, 80, 60];
  const [p, q, u] = t < 0.5 ? [a, b, t / 0.5] : [b, c, (t - 0.5) / 0.5];
  return [p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, p[2] + (q[2] - p[2]) * u, 0.15 + 0.7 * t];
}

function usarImagem(b64?: string | null) {
  return useMemo(() => {
    if (!b64) return null;
    const img = new Image();
    img.src = `data:image/jpeg;base64,${b64}`;
    return img;
  }, [b64]);
}

export function PlantaCanvas({ limites, plantaB64, heatmap, zonas, destaques, pessoas, trilhas, opacidadePlanta = 0.5, vazio, rotulo }: Props) {
  const ref = useRef<HTMLCanvasElement>(null);
  // o canvas tem LARGURA px internos; k converte "px de tela" em px internos (texto legível em qualquer largura)
  const [k, setK] = useState(1);
  useEffect(() => {
    const cv = ref.current;
    if (!cv) return;
    const obs = new ResizeObserver(() => cv.clientWidth && setK(LARGURA / cv.clientWidth));
    obs.observe(cv);
    return () => obs.disconnect();
  }, [!!limites]); // eslint-disable-line react-hooks/exhaustive-deps
  const imagem = usarImagem(plantaB64);
  const [x0, x1, y0, y1] = limites ?? [0, 1, 0, 1];
  const altura = Math.max(200, Math.round(LARGURA * ((y1 - y0) / Math.max(x1 - x0, 1e-6))));

  const calor = useMemo(() => {
    if (!heatmap || !heatmap.grade.length || heatmap.max <= 0) return null;
    const ny = heatmap.grade.length, nx = heatmap.grade[0].length;
    const c = document.createElement("canvas");
    c.width = nx;
    c.height = ny;
    const ctx = c.getContext("2d")!;
    const dados = ctx.createImageData(nx, ny);
    for (let j = 0; j < ny; j++)
      for (let i = 0; i < nx; i++) {
        const v = heatmap.grade[j][i] / heatmap.max;
        const k = (j * nx + i) * 4;
        if (v < 0.03) continue;
        const [r, g, b, a] = corCalor(Math.sqrt(v));
        dados.data.set([r, g, b, a * 255], k);
      }
    ctx.putImageData(dados, 0, 0);
    return c;
  }, [heatmap]);

  useEffect(() => {
    const cv = ref.current;
    if (!cv || !limites) return;
    const dpr = window.devicePixelRatio || 1;
    cv.width = LARGURA * dpr;
    cv.height = altura * dpr;
    const ctx = cv.getContext("2d")!;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, LARGURA, altura);
    const sx = LARGURA / (x1 - x0), sy = altura / (y1 - y0);
    const px = (x: number) => (x - x0) * sx, py = (y: number) => (y - y0) * sy;

    const desenhar = () => {
      ctx.clearRect(0, 0, LARGURA, altura);
      if (imagem?.complete && imagem.naturalWidth) {
        ctx.globalAlpha = opacidadePlanta;
        ctx.drawImage(imagem, 0, 0, LARGURA, altura);
        ctx.globalAlpha = 1;
      }
      if (calor && heatmap) {
        const [hx0, hx1, hy0, hy1] = heatmap.extent;
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(calor, px(hx0), py(hy0), (hx1 - hx0) * sx, (hy1 - hy0) * sy);
      }
      for (const [nome, [a, b, c, d]] of Object.entries(zonas ?? {})) {
        const dz = destaques?.[nome] ?? {};
        const X = px(a), Y = py(c), W = (b - a) * sx, H = (d - c) * sy;
        ctx.fillStyle = dz.fundo ?? "rgba(0,209,255,0.06)";
        ctx.fillRect(X + 2, Y + 2, W - 4, H - 4);
        ctx.strokeStyle = dz.borda ?? "#00D1FF";
        ctx.lineWidth = 1.5 * k;
        ctx.beginPath();
        ctx.roundRect(X + 2, Y + 2, W - 4, H - 4, 6 * k);
        ctx.stroke();
        ctx.fillStyle = "#FFFFFF";
        ctx.font = `500 ${12 * k}px Roboto, sans-serif`;
        ctx.fillText(nome, X + 8 * k, Y + 18 * k, W - 16 * k);
        if (dz.texto) {
          ctx.font = `700 ${15 * k}px Roboto, sans-serif`;
          ctx.fillText(dz.texto, X + 8 * k, Y + 37 * k, W - 16 * k);
        }
      }
      const vivos = new Set((pessoas ?? []).map((p) => String(p.id)));
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      for (const [id, tr] of Object.entries(trilhas ?? {})) {
        if (!vivos.has(id) || tr.length < 2) continue;
        ctx.strokeStyle = "rgba(0,209,255,0.45)";
        ctx.lineWidth = 2 * k;
        ctx.beginPath();
        tr.forEach(([, x, y], k) => (k ? ctx.lineTo(px(x), py(y)) : ctx.moveTo(px(x), py(y))));
        ctx.stroke();
      }
      for (const p of pessoas ?? []) {
        ctx.beginPath();
        ctx.arc(px(p.x), py(p.y), 6 * k, 0, Math.PI * 2);
        ctx.fillStyle = p.n_cameras > 1 ? "#00D1FF" : "#7FE6FF";
        ctx.fill();
        ctx.lineWidth = 2 * k;
        ctx.strokeStyle = "#0B1220";
        ctx.stroke();
        ctx.fillStyle = "#FFFFFF";
        ctx.font = `500 ${11 * k}px Roboto, sans-serif`;
        ctx.fillText(String(p.id % 1000), px(p.x) + 8 * k, py(p.y) - 7 * k);
      }
    };
    desenhar();
    if (imagem && !imagem.complete) imagem.onload = desenhar;
  }, [limites, x0, x1, y0, y1, altura, imagem, calor, heatmap, zonas, destaques, pessoas, trilhas, opacidadePlanta, k]);

  if (!limites) return <div className="planta" style={{ height: 320 }}><div className="vazio">{vazio ?? "Aguardando a loja enviar a cena das câmeras…"}</div></div>;
  return (
    <div className="planta">
      <canvas ref={ref} role="img" aria-label={rotulo} style={{ aspectRatio: `${LARGURA} / ${altura}` }} />
      {vazio && <div className="vazio" style={{ pointerEvents: "none" }}>{vazio}</div>}
    </div>
  );
}
