import { useState } from "react";
import { Link } from "react-router-dom";
import { useLoja, PERIODOS } from "../loja";
import { useAnalise, useAoVivo, useImagens, useStatus } from "../dados";
import { AvisoErro, ComLoja } from "../componentes/Estados";
import { Kpi } from "../componentes/Kpi";
import { SeloStatus } from "../componentes/SeloStatus";
import { PlantaCanvas } from "../componentes/PlantaCanvas";
import { GraficoLinha } from "../componentes/GraficoLinha";
import { duracao, hora, num, pct } from "../formato";

export function SeletorPeriodo() {
  const { minutos, setMinutos } = useLoja();
  return (
    <div className="segmentado" role="group" aria-label="Período">
      {PERIODOS.map((p) => (
        <button key={p.minutos} type="button" aria-pressed={minutos === p.minutos} onClick={() => setMinutos(p.minutos)}>{p.rotulo}</button>
      ))}
    </div>
  );
}

type TipoMapa = "permanencia" | "transito" | "total";
const MAPAS: { tipo: TipoMapa; rotulo: string; titulo: string; descricao: string }[] = [
  { tipo: "permanencia", rotulo: "Permanência", titulo: "permanência", descricao: "onde as pessoas pararam" },
  { tipo: "transito", rotulo: "Trânsito", titulo: "trânsito", descricao: "por onde as pessoas só passaram" },
  { tipo: "total", rotulo: "Total", titulo: "ocupação total", descricao: "toda a presença, parada ou andando" },
];

export const rotuloPeriodo = (m: number) => `últimos ${PERIODOS.find((p) => p.minutos === m)?.rotulo ?? `${m} min`}`;

export function Visao() {
  return <ComLoja>{(loja) => <VisaoLoja loja={loja} />}</ComLoja>;
}

function VisaoLoja({ loja }: { loja: string }) {
  const { minutos } = useLoja();
  const an = useAnalise(loja, minutos);
  const st = useStatus(loja);
  const vivo = useAoVivo(loja);
  const img = useImagens(loja);
  const k = an.data?.kpis;
  const zonas = [...(an.data?.por_zona ?? [])].sort((a, b) => b.conversao_parada - a.conversao_parada).slice(0, 3);
  const vazio = an.data && k?.visitantes_unicos === 0;
  const [tipoMapa, setTipoMapa] = useState<TipoMapa>("permanencia");
  const mapa = MAPAS.find((m) => m.tipo === tipoMapa)!;
  const heatmap = tipoMapa === "transito" ? an.data?.heatmap_transito
    : tipoMapa === "permanencia" ? an.data?.heatmap_permanencia : an.data?.heatmap;

  return (
    <>
      <div className="cabecalho">
        <div>
          <h1>{loja} · visão geral</h1>
          <p className="subtitulo">
            {rotuloPeriodo(minutos)} · atualizado às {hora(an.data?.ate ?? null, true)}
          </p>
        </div>
        <div className="controles">
          <SeletorPeriodo />
          <SeloStatus status={st.data} />
        </div>
      </div>
      <AvisoErro erro={an.error ?? st.error} />
      {vazio && <div className="aviso-topo">Nenhum visitante no período. Confira se a loja está online em <Link to="/app/sistema">Saúde do sistema</Link>.</div>}

      <div className="grade-kpis">
        <Kpi nome="Pessoas agora" valor={num(vivo.data?.pessoas.length)} nota="na área coberta" />
        <Kpi nome="Visitantes únicos" valor={num(k?.visitantes_unicos)} nota={rotuloPeriodo(minutos)} />
        <Kpi nome="Ocupação média / pico" valor={k ? `${num(k.ocupacao_media)} / ${num(k.ocupacao_pico)}` : "—"} nota="pessoas simultâneas" />
        <Kpi nome="Taxa de engajamento" valor={pct(k?.taxa_engajamento)} nota="pararam pelo menos uma vez" />
        <Kpi nome="Permanência média" valor={duracao(k?.dwell_medio_s)} nota="por parada" />
        <Kpi nome="Tempo médio na loja" valor={duracao(k?.tempo_medio_na_cena_s)} nota="por visitante" />
      </div>

      <div className="linha">
        <section className="painel escuro largo">
          <div className="topo-painel">
            <h2>Mapa de calor · {mapa.titulo}</h2>
            <Link to="/app/zonas" style={{ color: "#00D1FF", fontSize: 14, fontWeight: 700 }}>Ver zonas →</Link>
          </div>
          <div className="topo-painel" style={{ margin: "12px 0" }}>
            <div className="segmentado escuro" role="group" aria-label="Tipo de mapa de calor">
              {MAPAS.map((m) => (
                <button key={m.tipo} type="button" aria-pressed={tipoMapa === m.tipo} onClick={() => setTipoMapa(m.tipo)}>{m.rotulo}</button>
              ))}
            </div>
            <p className="descricao" style={{ margin: 0 }}>{mapa.descricao}</p>
          </div>
          <PlantaCanvas
            rotulo={`Mapa de calor de ${mapa.titulo} sobre a planta da loja`}
            limites={heatmap?.extent ?? img.data?.limites}
            plantaB64={img.data?.planta_jpg_b64}
            heatmap={heatmap}
            zonas={an.data?.zonas}
            opacidadePlanta={0.35}
          />
          <div className="legenda">
            <span style={{ display: "flex", alignItems: "center", gap: 8 }}>menos <span className="escala" /> mais tempo</span>
            <span>pessoa·segundo por m² · {rotuloPeriodo(minutos)}</span>
          </div>
        </section>
        <section className="painel estreito">
          <h2>Pessoas simultâneas</h2>
          <p className="descricao">Média a cada {an.data?.ocupacao_serie.freq === "1min" ? "1 min" : "10 s"} · {rotuloPeriodo(minutos)}</p>
          <GraficoLinha
            rotulo="Número de pessoas simultâneas na loja ao longo do período"
            ts={an.data?.ocupacao_serie.ts ?? []}
            series={[{ nome: "Pessoas", cor: "#0B1220", valores: an.data?.ocupacao_serie.pessoas ?? [], area: true }]}
            marcarPico
          />
        </section>
      </div>

      <section className="painel" style={{ marginTop: 20 }}>
        <div className="topo-painel" style={{ alignItems: "baseline" }}>
          <h2>Zonas com mais permanência</h2>
          <Link to="/app/zonas" style={{ fontSize: 14, fontWeight: 700 }}>Ver todas as zonas →</Link>
        </div>
        <div className="rolagem">
          <table style={{ minWidth: 560 }}>
            <thead><tr><th>Zona</th><th>Visitantes</th><th>Pararam</th><th>Conversão de parada</th><th>Tempo médio na zona</th></tr></thead>
            <tbody>
              {zonas.map((z) => (
                <tr key={z.zona}>
                  <td className="nome">{z.zona}</td><td>{num(z.visitantes)}</td><td>{num(z.engajados)}</td>
                  <td><strong>{pct(z.conversao_parada)}</strong></td>
                  <td>{duracao(z.tempo_medio_por_visitante_s)}</td>
                </tr>
              ))}
              {!zonas.length && <tr><td colSpan={5} style={{ color: "#64748B" }}>Sem dados no período.</td></tr>}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
