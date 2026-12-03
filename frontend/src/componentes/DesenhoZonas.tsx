// Editor de zonas com o mouse: SVG em metros sobre a planta (viewBox = limites, y cresce para baixo,
// igual ao PlantaCanvas). Arrastar no vazio desenha uma zona; arrastar uma zona a move; arrastar perto
// de um canto (ou pelas alças da selecionada) redimensiona; Delete/Backspace remove a selecionada.
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import type { Limites } from "../api";

export type Retangulo = [number, number, number, number];   // x0, x1, y0, y1 (metros)
export interface ZonaDesenho { nome: string; r: Retangulo | null }   // r = null: coordenadas inválidas na tabela

type Canto = "nw" | "ne" | "sw" | "se";
type Gesto =
  | { tipo: "criar"; idx: number; ini: [number, number] }
  | { tipo: "mover"; idx: number; ini: [number, number]; orig: Retangulo }
  | { tipo: "redim"; idx: number; canto: Canto; orig: Retangulo };

const PASSO = 0.1;          // grade de encaixe, em metros
const MIN = 0.3;            // menor lado de uma zona criada com o mouse
const arred = (v: number) => Number((Math.round(v / PASSO) * PASSO).toFixed(2));

interface Props {
  limites: Limites;
  plantaB64?: string | null;
  zonas: ZonaDesenho[];
  selecionada: number | null;
  onSelecionar: (idx: number | null) => void;
  onMudar: (idx: number, r: Retangulo) => void;
  onCriar: (r: Retangulo) => number;      // devolve o índice da zona criada
  onRemover: (idx: number) => void;
}

export function DesenhoZonas({ limites, plantaB64, zonas, selecionada, onSelecionar, onMudar, onCriar, onRemover }: Props) {
  const [x0, x1, y0, y1] = limites;
  const w = x1 - x0, h = y1 - y0;
  const svg = useRef<SVGSVGElement>(null);
  const gesto = useRef<Gesto | null>(null);
  const [pxPorM, setPxPorM] = useState(20);
  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    // px de tela por metro: escala real do desenho (com "meet" pode ser limitada pela altura)
    const obs = new ResizeObserver(() => { const a = el.getScreenCTM()?.a; if (a) setPxPorM(a); });
    obs.observe(el);
    return () => obs.disconnect();
  }, [w]);
  const m = (px: number) => px / pxPorM;     // tamanho em metros de algo com `px` pixels na tela

  const prender = (x: number, y: number): [number, number] =>
    [Math.min(x1, Math.max(x0, arred(x))), Math.min(y1, Math.max(y0, arred(y)))];

  const ponto = (e: PointerEvent): [number, number] => {
    const el = svg.current!;
    const p = el.createSVGPoint();
    p.x = e.clientX;
    p.y = e.clientY;
    const q = p.matrixTransform(el.getScreenCTM()!.inverse());
    return [q.x, q.y];
  };

  const iniciar = (e: PointerEvent, g: Gesto) => {
    e.stopPropagation();
    e.preventDefault();
    svg.current?.setPointerCapture(e.pointerId);
    svg.current?.focus();
    gesto.current = g;
    onSelecionar(g.idx);
  };

  const noVazio = (e: PointerEvent) => {
    if (e.button !== 0) return;
    const [x, y] = prender(...ponto(e));
    const idx = onCriar([x, x, y, y]);
    iniciar(e, { tipo: "criar", idx, ini: [x, y] });
  };

  const mover = (e: PointerEvent) => {
    const g = gesto.current;
    if (!g) return;
    const [x, y] = ponto(e);
    if (g.tipo === "criar") {
      const [px, py] = prender(x, y);
      onMudar(g.idx, [Math.min(g.ini[0], px), Math.max(g.ini[0], px), Math.min(g.ini[1], py), Math.max(g.ini[1], py)]);
    } else if (g.tipo === "mover") {
      const [a, b, c, d] = g.orig;
      const dx = Math.min(x1 - b, Math.max(x0 - a, arred(x - g.ini[0])));
      const dy = Math.min(y1 - d, Math.max(y0 - c, arred(y - g.ini[1])));
      onMudar(g.idx, [a + dx, b + dx, c + dy, d + dy]);
    } else {
      let [a, b, c, d] = g.orig;
      const [px, py] = prender(x, y);
      if (g.canto.includes("w")) a = Math.min(px, b - PASSO); else b = Math.max(px, a + PASSO);
      if (g.canto.includes("n")) c = Math.min(py, d - PASSO); else d = Math.max(py, c + PASSO);
      onMudar(g.idx, [a, b, c, d]);
    }
  };

  const soltar = (e: PointerEvent) => {
    const g = gesto.current;
    gesto.current = null;
    if (svg.current?.hasPointerCapture(e.pointerId)) svg.current.releasePointerCapture(e.pointerId);
    if (g?.tipo === "criar") {
      const r = zonas[g.idx]?.r;
      if (!r || r[1] - r[0] < MIN || r[3] - r[2] < MIN) {   // clique sem arrastar: não cria zona
        onRemover(g.idx);
        onSelecionar(null);
      }
    }
  };

  const tecla = (e: KeyboardEvent) => {
    if (selecionada === null) return;
    if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      onRemover(selecionada);
      onSelecionar(null);
    } else if (e.key === "Escape") {
      onSelecionar(null);
    }
  };

  const fonte = m(13);
  return (
    <div className="desenho-zonas">
      <svg
        ref={svg}
        viewBox={`${x0} ${y0} ${w} ${h}`}
        preserveAspectRatio="xMidYMid meet"
        style={{ aspectRatio: `${w} / ${h}` }}
        tabIndex={0}
        role="application"
        aria-label="Planta para desenhar zonas: arraste no vazio para criar, arraste uma zona para mover, use os cantos para redimensionar, Delete remove a selecionada"
        onPointerDown={noVazio}
        onPointerMove={mover}
        onPointerUp={soltar}
        onPointerCancel={soltar}
        onKeyDown={tecla}
      >
        {plantaB64 && <image href={`data:image/jpeg;base64,${plantaB64}`} x={x0} y={y0} width={w} height={h} preserveAspectRatio="none" opacity={0.45} />}
        {zonas.map((z, i) => {
          if (!z.r) return null;
          const [a, b, c, d] = z.r;
          const sel = i === selecionada;
          return (
            <g key={i}>
              <rect
                x={a} y={c} width={b - a} height={d - c} rx={m(4)}
                fill={sel ? "rgba(0,209,255,0.22)" : "rgba(0,209,255,0.08)"}
                stroke={sel ? "#FFFFFF" : "#00D1FF"} strokeWidth={sel ? 2 : 1.5} vectorEffect="non-scaling-stroke"
                strokeDasharray={sel ? "6 4" : undefined}
                style={{ cursor: "move" }}
                onPointerDown={(e) => {
                  if (e.button !== 0) return;
                  const [x, y] = ponto(e);
                  // perto de um canto (até 12 px): redimensiona, mesmo sem a zona estar selecionada
                  const canto = (["nw", "ne", "sw", "se"] as Canto[]).find((k) =>
                    Math.hypot(x - (k.includes("w") ? a : b), y - (k.includes("n") ? c : d)) <= m(12));
                  iniciar(e, canto ? { tipo: "redim", idx: i, canto, orig: z.r! } : { tipo: "mover", idx: i, ini: [x, y], orig: z.r! });
                }}
              />
              <text x={a + m(6)} y={c + fonte + m(4)} fontSize={fonte} fill="#FFFFFF" fontFamily="Roboto, sans-serif" fontWeight={500} pointerEvents="none">
                {z.nome}
              </text>
              {sel && (["nw", "ne", "sw", "se"] as Canto[]).map((k) => (
                <rect
                  key={k}
                  x={(k.includes("w") ? a : b) - m(6)} y={(k.includes("n") ? c : d) - m(6)} width={m(12)} height={m(12)}
                  fill="#00D1FF" stroke="#0B1220" strokeWidth={1.5} vectorEffect="non-scaling-stroke"
                  style={{ cursor: k === "nw" || k === "se" ? "nwse-resize" : "nesw-resize" }}
                  onPointerDown={(e) => e.button === 0 && iniciar(e, { tipo: "redim", idx: i, canto: k, orig: z.r! })}
                />
              ))}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
