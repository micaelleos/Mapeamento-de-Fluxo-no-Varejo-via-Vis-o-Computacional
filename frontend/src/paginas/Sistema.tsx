import { useStatus, useConfig } from "../dados";
import { AvisoErro, ComLoja } from "../componentes/Estados";
import { Kpi } from "../componentes/Kpi";
import { SeloEstado } from "../componentes/SeloStatus";
import { GraficoLinha, Legenda, type Serie } from "../componentes/GraficoLinha";
import { duracao, haQuanto, hora, nomeCamera, num, pct100 } from "../formato";

export function Sistema() {
  return <ComLoja>{(loja) => <SistemaLoja loja={loja} />}</ComLoja>;
}

function SistemaLoja({ loja }: { loja: string }) {
  const st = useStatus(loja);
  const cfg = useConfig(loja);
  const s = st.data;
  const a = s?.atual;
  const cams = Object.entries(a?.cameras ?? {});
  const conectadas = cams.filter(([, c]) => c.conectada).length;
  const canais = Object.fromEntries((cfg.data?.cameras ?? []).map((c) => [c.cam_id, c]));
  const hist = s?.historico ?? [];
  const ts = hist.map((h) => h.ts);
  const recursos: Serie[] = [
    { nome: "GPU", cor: "#7A5CFF", valores: hist.map((h) => h.gpu_pct) },
    { nome: "CPU", cor: "#0B1220", valores: hist.map((h) => h.cpu_pct) },
    { nome: "RAM", cor: "#00D1FF", valores: hist.map((h) => h.ram_pct) },
  ].filter((x) => x.valores.some((v) => v != null));

  return (
    <>
      <h1>Saúde do sistema · {loja}</h1>
      <p className="subtitulo">Servidor da loja (Colab/GPU) e envio para a nuvem · atualiza a cada 5 s</p>
      <AvisoErro erro={st.error} />
      {a?.estado === "erro" && a.erro && <div className="erro-caixa" role="alert"><strong>Erro no servidor da loja:</strong> {a.erro}</div>}
      {s && !s.online && (
        <div className="aviso-topo">
          Sem contato com o servidor da loja {s.conexao === "offline" ? "(o broker avisou que ele desconectou)" : ""} — último contato {haQuanto(s.ultimo_contato_s)}.
        </div>
      )}

      <div className="grade-kpis largos">
        <div className="kpi">
          <div className="nome">Servidor da loja</div>
          <div style={{ marginTop: 10 }}><SeloEstado status={s} /></div>
          <div className="nota" style={{ marginTop: 10 }}>Versão {a?.versao ?? "—"} · modelo {a?.modelo ?? "—"}</div>
        </div>
        <Kpi nome="Última mensagem recebida" valor={haQuanto(s?.ultimo_contato_s)} nota="via broker MQTT" />
        <Kpi nome="Latência por instante" valor={a?.lat_ms_media != null ? `${num(a.lat_ms_media)} ms` : "—"} nota={`p95: ${a?.lat_ms_p95 != null ? `${num(a.lat_ms_p95)} ms` : "—"} · ${cams.length} câmeras`} />
        <Kpi nome="Fila de envio na loja" valor={num(a?.pendentes)} nota="mensagens pendentes" />
      </div>

      <div className="linha">
        <section className="painel largo">
          <div className="topo-painel" style={{ alignItems: "baseline" }}>
            <h2>Câmeras</h2>
            <span style={{ fontSize: 13, color: "#475569" }}>{conectadas} conectadas · {cams.length - conectadas} sem sinal</span>
          </div>
          <div className="rolagem">
            <table style={{ minWidth: 620 }}>
              <thead><tr><th>Câmera</th><th>Canal</th><th>Status</th><th>Quadros/s</th><th>Quadros na sessão</th><th>Calibração</th></tr></thead>
              <tbody>
                {cams.map(([id, c]) => (
                  <tr key={id}>
                    <td className="nome">{nomeCamera(id)}</td>
                    <td>{canais[id]?.canal ?? "—"}</td>
                    <td>{c.conectada ? <span className="ok">● Conectada</span> : <span className="erro">✕ Sem sinal</span>}</td>
                    <td>{num(c.fps, 1)}</td>
                    <td>{num(c.frames)}</td>
                    <td>{canais[id]?.calibrada ? (canais[id].ativa ? <span className="ok">Calibrada</span> : <span className="neutro">Desativada</span>) : <span className="aviso">Sem calibração</span>}</td>
                  </tr>
                ))}
                {!cams.length && <tr><td colSpan={6} style={{ color: "#64748B" }}>Nenhuma câmera informada pela loja ainda.</td></tr>}
              </tbody>
            </table>
          </div>
          <p className="descricao" style={{ marginTop: 10 }}>Câmeras sem calibração ou desativadas ficam de fora da contagem.</p>
        </section>

        <section className="painel estreito">
          <h2>Detalhes</h2>
          <ol className="eventos" style={{ marginTop: 8 }}>
            <li><span className="hora">Estado</span><span>{a?.estado ?? "—"}{a?.provisorio ? " (último conhecido)" : ""}</span></li>
            <li><span className="hora">Sessão</span><span>{a?.sessao ? `iniciada às ${hora(a.sessao / 1000)}` : "—"}</span></li>
            <li><span className="hora">Ligado há</span><span>{duracao(a?.uptime_s)}</span></li>
            <li><span className="hora">Detector</span><span>{a?.modelo ?? "—"} em <strong>{a?.dispositivo ?? "—"}</strong>{a?.recursos?.gpu_nome ? ` (${a.recursos.gpu_nome})` : ""}</span></li>
            <li><span className="hora">Ritmo</span><span>{num(a?.fps, 1)} instantes/s · {num(a?.instantes)} instantes na sessão</span></li>
            <li><span className="hora">Uso</span><span>CPU {pct100(a?.recursos?.cpu_pct)} · RAM {pct100(a?.recursos?.ram_pct)} · GPU {pct100(a?.recursos?.gpu_pct)}{a?.recursos?.gpu_mem_pct != null ? ` (memória ${pct100(a.recursos.gpu_mem_pct)})` : ""}</span></li>
          </ol>
        </section>
      </div>

      <div className="linha">
        <section className="painel estreito">
          <h2>Uso de recursos</h2>
          <p className="descricao">Percentual · últimos {Math.round((ts.length * 5) / 60)} min</p>
          <GraficoLinha rotulo="Uso de CPU, RAM e GPU do servidor da loja" ts={ts} series={recursos} yMax={100} unidade="%" />
          <Legenda series={recursos} />
        </section>
        <section className="painel estreito">
          <h2>Ritmo e latência</h2>
          <p className="descricao">Instantes por segundo e latência p95 do detector (ms)</p>
          <GraficoLinha rotulo="Instantes por segundo processados pela loja" ts={ts}
            series={[{ nome: "Instantes/s", cor: "#0B1220", valores: hist.map((h) => h.fps), area: true }]} />
          <GraficoLinha rotulo="Latência p95 do detector em milissegundos" ts={ts}
            series={[{ nome: "Latência p95", cor: "#7A5CFF", valores: hist.map((h) => h.lat_ms_p95) }]} />
        </section>
      </div>
    </>
  );
}
