// Animação ilustrativa do site (docs/design-frontend/Recursos.dc.html): pessoas
// circulam por uma planta fictícia e o mapa de calor se acumula, separado em
// permanência (parado) e trânsito (andando). Não usa dados reais.
import { useEffect, useRef, useState } from "react";

type Modo = "perm" | "trans" | "total";
type Ponto = { x: number; y: number; parar: boolean };
type Agente = { x: number; y: number; pts: Ponto[]; i: number; v: number; parado: number; rastro: [number, number][] };
type Sim = {
  W: number; H: number; NX: number; NY: number;
  perm: Float32Array; trans: Float32Array;
  agentes: Agente[]; t: number; proxEntrada: number; vmax: number;
};

const W = 20, H = 10, NX = 80, NY = 40;

const KERNEL: [number, number, number][] = (() => {
  const k: [number, number, number][] = [];
  for (let dy = -4; dy <= 4; dy++) for (let dx = -4; dx <= 4; dx++) {
    const w = Math.exp(-(dx * dx + dy * dy) / (2 * 2.2 * 2.2));
    if (w > 0.03) k.push([dx, dy, w]);
  }
  return k;
})();

const PONTOS: Record<string, [number, number]> = {
  E: [0.02, 0.93], B1: [0.39, 0.91], B2: [0.6, 0.91], M: [0.39, 0.5], T1: [0.39, 0.09], T2: [0.6, 0.09],
  L: [0.05, 0.5], LT: [0.05, 0.09], R: [0.6, 0.5], O: [0.79, 0.45], S: [0.96, 0.92],
};
// "*" = ponto onde a pessoa pode parar (75% de chance)
const ROTAS = [
  ["E", "B1", "M*", "T1", "T2", "O*", "S"],
  ["E", "B2", "R", "O*", "S"],
  ["E", "L", "LT", "T1", "M*", "B1", "B2", "S"],
  ["E", "B1", "B2", "S"],
  ["E", "B1", "M*", "B1", "B2", "R", "O*", "S"],
];
const GONDOLAS: [number, number, number, number, string][] = [
  [0.1, 0.18, 0.24, 0.64, "Gôndola A"], [0.44, 0.18, 0.1, 0.64, "Gôndola B"], [0.7, 0.86, 0.2, 0.1, "Caixas"],
];

function novaSim(): Sim {
  return { W, H, NX, NY, perm: new Float32Array(NX * NY), trans: new Float32Array(NX * NY), agentes: [], t: 0, proxEntrada: 0, vmax: 1 };
}

function novoAgente(s: Sim) {
  const r = ROTAS[Math.floor(Math.random() * ROTAS.length)];
  const pts = r.map((n) => {
    const parar = n.endsWith("*") && Math.random() < 0.75;
    const b = PONTOS[n.replace("*", "")];
    return { x: (b[0] + (Math.random() - 0.5) * 0.035) * s.W, y: (b[1] + (Math.random() - 0.5) * 0.05) * s.H, parar };
  });
  s.agentes.push({ x: pts[0].x, y: pts[0].y, pts, i: 1, v: 1.1 + Math.random() * 0.6, parado: 0, rastro: [] });
}

function depositar(s: Sim, g: Float32Array, x: number, y: number, dt: number) {
  const cx = Math.floor((x / s.W) * s.NX), cy = Math.floor((y / s.H) * s.NY);
  for (const [dx, dy, w] of KERNEL) {
    const gx = cx + dx, gy = cy + dy;
    if (gx >= 0 && gy >= 0 && gx < s.NX && gy < s.NY) g[gy * s.NX + gx] += w * dt;
  }
}

function passo(s: Sim, dt: number) {
  s.t += dt;
  s.proxEntrada -= dt;
  if (s.proxEntrada <= 0 && s.agentes.length < 14) { novoAgente(s); s.proxEntrada = 1.2 + Math.random() * 2.2; }
  const dec = Math.exp(-dt / 45);
  for (let i = 0; i < s.perm.length; i++) { s.perm[i] *= dec; s.trans[i] *= dec; }
  s.agentes = s.agentes.filter((a) => {
    if (a.parado > 0) {
      a.parado -= dt;
      a.x += (Math.random() - 0.5) * 0.15 * dt;
      a.y += (Math.random() - 0.5) * 0.15 * dt;
    } else {
      const alvo = a.pts[a.i];
      const dx = alvo.x - a.x, dy = alvo.y - a.y, d = Math.hypot(dx, dy);
      const st = a.v * dt;
      if (d <= st) {
        a.x = alvo.x; a.y = alvo.y;
        if (alvo.parar) a.parado = 2.5 + Math.random() * 5;
        a.i++;
        if (a.i >= a.pts.length) return false;
      } else { a.x += (dx / d) * st; a.y += (dy / d) * st; }
    }
    depositar(s, a.parado > 0 ? s.perm : s.trans, a.x, a.y, dt);
    a.rastro.push([a.x, a.y]);
    if (a.rastro.length > 18) a.rastro.shift();
    return true;
  });
}

function cor(t: number): [number, number, number] {
  const a = [0, 209, 255], b = [255, 170, 0], c = [255, 80, 60];
  const [p, q, u] = t < 0.5 ? [a, b, t / 0.5] : [b, c, (t - 0.5) / 0.5];
  return [p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u, p[2] + (q[2] - p[2]) * u];
}

function desenhar(cv: HTMLCanvasElement, off: HTMLCanvasElement, s: Sim, modo: Modo, reduzido: boolean) {
  const dpr = window.devicePixelRatio || 1;
  const cw = cv.clientWidth, ch = cv.clientHeight;
  if (!cw || !ch) return;
  if (cv.width !== Math.round(cw * dpr) || cv.height !== Math.round(ch * dpr)) { cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr); }
  const ctx = cv.getContext("2d");
  const octx = off.getContext("2d");
  if (!ctx || !octx) return;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cw, ch);

  const img = octx.createImageData(s.NX, s.NY);
  const val = (i: number) => (modo === "perm" ? s.perm[i] : modo === "trans" ? s.trans[i] : s.perm[i] + s.trans[i]);
  let mx = 0;
  for (let i = 0; i < s.perm.length; i++) { const v = val(i); if (v > mx) mx = v; }
  s.vmax = Math.max(0.6, s.vmax * 0.98 + mx * 0.02, mx * 0.85);
  for (let i = 0; i < s.perm.length; i++) {
    const t = Math.min(1, val(i) / s.vmax);
    if (t < 0.02) continue;
    const [r, g, b] = cor(t);
    img.data[i * 4] = r; img.data[i * 4 + 1] = g; img.data[i * 4 + 2] = b;
    img.data[i * 4 + 3] = Math.min(235, Math.sqrt(t) * 235);
  }
  octx.putImageData(img, 0, 0);
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(off, 0, 0, cw, ch);

  ctx.font = "11px Roboto, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  for (const [x, y, w, h, nome] of GONDOLAS) {
    ctx.fillStyle = "#16213A"; ctx.strokeStyle = "#3A4A66"; ctx.lineWidth = 1;
    ctx.beginPath(); ctx.rect(x * cw + 0.5, y * ch + 0.5, w * cw, h * ch); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#9AA6BA"; ctx.fillText(nome, (x + w / 2) * cw, (y + h / 2) * ch);
  }

  const px = (x: number) => (x / s.W) * cw, py = (y: number) => (y / s.H) * ch;
  for (const a of s.agentes) {
    const parado = a.parado > 0;
    if (a.rastro.length > 1) {
      ctx.strokeStyle = parado ? "rgba(255,170,0,0.35)" : "rgba(0,209,255,0.35)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      a.rastro.forEach(([x, y], k) => (k ? ctx.lineTo(px(x), py(y)) : ctx.moveTo(px(x), py(y))));
      ctx.stroke();
    }
    ctx.fillStyle = parado ? "#FFAA00" : "#00D1FF";
    ctx.strokeStyle = "#0B1220"; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.arc(px(a.x), py(a.y), 4, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  }

  // relógio fictício: 60 s de animação = 10h–20h
  const min = Math.floor(((s.t % 60) / 60) * 600);
  const hh = String(10 + Math.floor(min / 60)).padStart(2, "0"), mm = String(min % 60).padStart(2, "0");
  const txt = reduzido ? "acumulado" : `ao vivo · ${hh}:${mm}`;
  ctx.font = "500 11px Roboto, sans-serif";
  const tw = ctx.measureText(txt).width + 26;
  ctx.fillStyle = "rgba(11,18,32,0.85)";
  ctx.beginPath(); ctx.rect(cw - tw - 10, 10, tw, 22); ctx.fill();
  ctx.fillStyle = "#00D1FF";
  ctx.beginPath(); ctx.arc(cw - tw + 1, 21, 3, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#E5E7EB"; ctx.textAlign = "left";
  ctx.fillText(txt, cw - tw + 9, 21);
}

const ABAS: [Modo, string][] = [["perm", "Permanência"], ["trans", "Trânsito"], ["total", "Total"]];

export function MapaCalorAnimado() {
  const [modo, setModo] = useState<Modo>("perm");
  const modoRef = useRef<Modo>(modo);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const redesenharRef = useRef<() => void>(() => {});

  useEffect(() => {
    const cv = canvasRef.current;
    if (!cv) return;
    const s = novaSim();
    const off = document.createElement("canvas");
    off.width = NX; off.height = NY;
    const reduzido = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const pintar = () => desenhar(cv, off, s, modoRef.current, reduzido);
    redesenharRef.current = pintar;

    if (reduzido) {
      for (let i = 0; i < 2400; i++) passo(s, 1 / 20);
      pintar();
      window.addEventListener("resize", pintar);
      return () => window.removeEventListener("resize", pintar);
    }

    for (let i = 0; i < 600; i++) passo(s, 1 / 20);
    let raf = 0;
    let ultimo = performance.now();
    const loop = (agora: number) => {
      const dt = Math.min(0.05, (agora - ultimo) / 1000);
      ultimo = agora;
      passo(s, dt);
      pintar();
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, []);

  useEffect(() => {
    modoRef.current = modo;
    redesenharRef.current();
  }, [modo]);

  return (
    <figure className="figura-mapa" style={{ flex: "1 1 520px", minWidth: 0 }}>
      <div className="abas-fig">
        {ABAS.map(([m, rotulo]) => (
          <button key={m} type="button" aria-pressed={modo === m} className={modo === m ? "ativa" : undefined} onClick={() => setModo(m)}>
            {rotulo}
          </button>
        ))}
        <span className="periodo">Seg a sex, 10h–20h · ilustrativo</span>
      </div>
      <div className="area">
        <canvas
          ref={canvasRef}
          role="img"
          aria-label="Animação ilustrativa: pessoas circulam pela planta da loja e o mapa de calor se acumula, separado em permanência e trânsito"
        />
      </div>
      <figcaption>
        <span style={{ display: "flex", alignItems: "center", gap: 8 }}>menos <span className="escala" style={{ width: 120 }} /> mais</span>
        <span style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span className="legenda-ponto"><span style={{ background: "#00D1FF" }} />andando</span>
          <span className="legenda-ponto"><span style={{ background: "#FFAA00" }} />parado</span>
          <span>pessoa·segundo por m²</span>
        </span>
      </figcaption>
    </figure>
  );
}
