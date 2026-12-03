import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useAoVivo, useConfig, useImagens, useStatus } from "../dados";
import { AvisoErro, ComLoja } from "../componentes/Estados";
import { Kpi } from "../componentes/Kpi";
import { SeloEstado, SeloStatus } from "../componentes/SeloStatus";
import { PlantaCanvas } from "../componentes/PlantaCanvas";
import { haQuanto, hora, num } from "../formato";

export function AoVivo() {
  return <ComLoja>{(loja) => <AoVivoLoja loja={loja} />}</ComLoja>;
}

function AoVivoLoja({ loja }: { loja: string }) {
  const [congelar, setCongelar] = useState(false);
  const vivo = useAoVivo(loja, !congelar);
  const st = useStatus(loja);
  const cfg = useConfig(loja);
  const img = useImagens(loja);
  const qc = useQueryClient();
  const estado = st.data?.atual?.estado;
  const pausada = estado === "pausada" || cfg.data?.simulacao.ligada === false;

  const alternar = useMutation({
    mutationFn: (ligada: boolean) => api.simulacao(loja, ligada),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["status", loja] });
      void qc.invalidateQueries({ queryKey: ["config", loja] });
    },
  });
  const pedido = alternar.isPending ? alternar.variables : null;
  const aguardando = alternar.isSuccess && cfg.data && (cfg.data.simulacao.ligada ? estado === "pausada" : estado === "processando");

  const multi = vivo.data?.pessoas.filter((p) => p.n_cameras > 1).length ?? 0;
  const atraso = vivo.data?.ts ? Date.now() / 1000 - vivo.data.ts : null;

  return (
    <>
      <div className="cabecalho">
        <div>
          <h1>{loja} · ao vivo</h1>
          <p className="subtitulo">Posições na planta, atualizadas a cada segundo · último instante {hora(vivo.data?.ts ?? null, true)}</p>
        </div>
        <div className="controles">
          <SeloStatus status={st.data} />
          {pausada ? (
            <button className="botao" type="button" disabled={alternar.isPending || !st.data?.online} onClick={() => alternar.mutate(true)}>
              ▶ {pedido === true ? "Retomando…" : "Retomar"}
            </button>
          ) : (
            <button className="botao perigo" type="button" disabled={alternar.isPending || !st.data?.online} onClick={() => alternar.mutate(false)}>
              ❚❚ {pedido === false ? "Pausando…" : "Pausar"}
            </button>
          )}
        </div>
      </div>
      <AvisoErro erro={vivo.error ?? alternar.error} />
      {st.data && !st.data.online && (
        <div className="aviso-topo">O servidor da loja está offline (último contato {haQuanto(st.data.ultimo_contato_s)}). Inicie o notebook do Colab ou o serviço da loja.</div>
      )}
      {aguardando && <div className="dica">Comando enviado. A loja aplica em alguns segundos…</div>}

      <div className="grade-kpis">
        <Kpi nome="Pessoas agora" valor={num(vivo.data?.pessoas.length)} nota="na área coberta" />
        <Kpi nome="Vistas por 2+ câmeras" valor={num(multi)} nota="unidas na mesma posição" />
        <div className="kpi">
          <div className="nome">Servidor da loja</div>
          <div style={{ marginTop: 12 }}><SeloEstado status={st.data} /></div>
          <div className="nota" style={{ marginTop: 10 }}>{num(st.data?.atual?.fps, 1)} instantes/s</div>
        </div>
        <Kpi nome="Atraso" valor={atraso == null ? "—" : atraso < 60 ? `${num(atraso, 1)} s` : haQuanto(atraso)} nota="do instante até a tela" />
      </div>

      <section className="painel escuro" style={{ marginTop: 20 }}>
        <div className="topo-painel">
          <h2>Planta · pessoas e rastros de 10 s</h2>
          <label className="interruptor" style={{ color: "#C9D1DE" }}>
            <input type="checkbox" checked={congelar} onChange={(e) => setCongelar(e.target.checked)} />Congelar imagem
          </label>
        </div>
        <PlantaCanvas
          rotulo={`Planta da loja com ${vivo.data?.pessoas.length ?? 0} pessoas`}
          limites={vivo.data?.limites ?? img.data?.limites}
          plantaB64={img.data?.planta_jpg_b64}
          zonas={cfg.data?.zonas}
          destaques={Object.fromEntries(Object.keys(cfg.data?.zonas ?? {}).map((z) => [z, { borda: "rgba(0,209,255,0.35)", fundo: "rgba(0,0,0,0)" }]))}
          pessoas={vivo.data?.pessoas}
          trilhas={vivo.data?.trilhas}
          opacidadePlanta={0.6}
          vazio={vivo.data && !vivo.data.pessoas.length && vivo.data.limites ? (pausada ? "Loja pausada" : "Ninguém na área coberta agora") : undefined}
        />
        <div className="legenda">
          <span style={{ display: "flex", gap: 16 }}>
            <span><span style={{ color: "#00D1FF" }}>●</span> vista por 2+ câmeras</span>
            <span><span style={{ color: "#7FE6FF" }}>●</span> vista por 1 câmera</span>
          </span>
          <span>números = ID do rastreamento (reinicia a cada sessão)</span>
        </div>
      </section>
    </>
  );
}
