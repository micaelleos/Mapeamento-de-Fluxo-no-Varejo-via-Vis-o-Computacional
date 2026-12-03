// Gráfico de linha em SVG no estilo do design ("Pessoas simultâneas"): grade leve, área ciano,
// linha escura e o pico marcado em violeta.
import { hora } from "../formato";

export interface Serie { nome: string; cor: string; valores: (number | null)[]; area?: boolean }

interface Props {
  ts: number[];
  series: Serie[];
  rotulo: string;
  yMax?: number;
  marcarPico?: boolean;
  unidade?: string;
}

const L = 340, A = 220, ESQ = 36, DIR = 330, TOPO = 20, BASE = 190;

function teto(v: number) {
  if (v <= 5) return 5;
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  return Math.ceil(v / p) * p;
}

export function GraficoLinha({ ts, series, rotulo, yMax, marcarPico, unidade = "" }: Props) {
  const todos = series.flatMap((s) => s.valores.filter((v): v is number => v != null));
  if (ts.length < 2 || !todos.length)
    return <p className="descricao" style={{ marginTop: 24 }}>Sem dados suficientes no período.</p>;
  const ymax = yMax ?? teto(Math.max(...todos) * 1.1);
  const t0 = ts[0], t1 = ts[ts.length - 1];
  const X = (t: number) => ESQ + ((t - t0) / Math.max(t1 - t0, 1e-6)) * (DIR - ESQ);
  const Y = (v: number) => BASE - (v / ymax) * (BASE - TOPO);
  const marcasY = [0, ymax / 3, (2 * ymax) / 3, ymax];
  const marcasX = [0, 1 / 3, 2 / 3, 1].map((f) => t0 + f * (t1 - t0));
  const curta = t1 - t0 < 1800;

  return (
    <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label={rotulo} style={{ width: "100%", height: "auto", maxHeight: 260, marginTop: 12 }}>
      <g stroke="#E5E7EB" strokeWidth="1">
        {marcasY.map((v, k) => <line key={k} x1={ESQ} y1={Y(v)} x2={DIR} y2={Y(v)} stroke={k === 0 ? "#CBD2DC" : undefined} />)}
      </g>
      <g fontFamily="Roboto, sans-serif" fontSize="11" fill="#64748B">
        {marcasY.map((v, k) => <text key={k} x={28} y={Y(v) + 4} textAnchor="end">{Math.round(v)}{unidade}</text>)}
        {marcasX.map((t, k) => (
          <text key={k} x={X(t)} y={210} textAnchor={k === 0 ? "start" : k === 3 ? "end" : "middle"}>{hora(t, curta)}</text>
        ))}
      </g>
      {series.map((s) => {
        const pts = s.valores.map((v, k) => (v == null ? null : [X(ts[k]), Y(v)] as const)).filter(Boolean) as (readonly [number, number])[];
        if (!pts.length) return null;
        const d = pts.map(([x, y], k) => `${k ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
        return (
          <g key={s.nome}>
            {s.area && <path d={`${d} L${pts[pts.length - 1][0]} ${BASE} L${pts[0][0]} ${BASE} Z`} fill="#00D1FF" fillOpacity="0.18" />}
            <path d={d} fill="none" stroke={s.cor} strokeWidth="2" />
          </g>
        );
      })}
      {marcarPico && (() => {
        const v = series[0].valores;
        let k = 0;
        v.forEach((x, i) => { if (x != null && x > (v[k] ?? -1)) k = i; });
        if (v[k] == null) return null;
        const cx = X(ts[k]), cy = Y(v[k]!);
        return (
          <g>
            <circle cx={cx} cy={cy} r="4.5" fill="#7A5CFF" />
            <text x={Math.min(Math.max(cx, 60), 300)} y={cy - 10} textAnchor="middle" fontFamily="Roboto, sans-serif" fontSize="12" fontWeight="700" fill="#0B1220">
              pico {Math.round(v[k]! * 10) / 10}
            </text>
          </g>
        );
      })()}
    </svg>
  );
}

export function Legenda({ series }: { series: Serie[] }) {
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 14, fontSize: 12, color: "#475569", marginTop: 4 }}>
      {series.map((s) => (
        <span key={s.nome} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
          <span style={{ width: 14, height: 3, background: s.cor, borderRadius: 2 }} />{s.nome}
        </span>
      ))}
    </div>
  );
}
