import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useConfig } from "../dados";
import { AvisoErro, ComLoja } from "../componentes/Estados";
import { num } from "../formato";

const PARAMETROS: Record<string, { nome: string; ajuda: string; unidade: string; passo: number }> = {
  vel_parado_m_s: { nome: "Velocidade de “parado”", ajuda: "Abaixo dela a pessoa conta como parada.", unidade: "m/s", passo: 0.05 },
  permanencia_min_s: { nome: "Parada mínima", ajuda: "Tempo parado para virar um evento de permanência.", unidade: "s", passo: 0.5 },
  janela_vel_s: { nome: "Janela da velocidade", ajuda: "Período usado para medir a velocidade.", unidade: "s", passo: 0.5 },
  min_pontos_trilha: { nome: "Pontos mínimos por trilha", ajuda: "Trilhas mais curtas são descartadas (ruído).", unidade: "pontos", passo: 1 },
  fusao_dist_m: { nome: "Distância de fusão", ajuda: "Detecções de câmeras diferentes mais próximas que isso viram uma pessoa.", unidade: "m", passo: 0.1 },
  res_grade_m: { nome: "Resolução do mapa de calor", ajuda: "Tamanho de cada célula da grade.", unidade: "m", passo: 0.05 },
  sigma_m: { nome: "Suavização do mapa de calor", ajuda: "Raio do desfoque gaussiano.", unidade: "m", passo: 0.1 },
};

export function Configuracoes() {
  return <ComLoja>{(loja) => <ConfiguracoesLoja loja={loja} />}</ComLoja>;
}

function ConfiguracoesLoja({ loja }: { loja: string }) {
  const cfg = useConfig(loja);
  const qc = useQueryClient();
  const [valores, setValores] = useState<Record<string, string>>({});
  useEffect(() => {
    if (cfg.data) setValores(Object.fromEntries(Object.entries(cfg.data.parametros).map(([k, v]) => [k, String(v)])));
  }, [cfg.data?.versao]); // eslint-disable-line react-hooks/exhaustive-deps

  const salvar = useMutation({
    mutationFn: (p: Record<string, number>) => api.salvarConfig(loja, { parametros: p }),
    onSuccess: (c) => {
      qc.setQueryData(["config", loja], c);
      void qc.invalidateQueries({ queryKey: ["analise", loja] });
    },
  });

  const faixas = cfg.data?.faixas ?? {};
  const erros: Record<string, string> = {};
  for (const [k, v] of Object.entries(valores)) {
    const f = faixas[k];
    const n = Number(v);
    if (v.trim() === "" || Number.isNaN(n)) erros[k] = "Digite um número.";
    else if (f && (n < f.min || n > f.max)) erros[k] = `Entre ${num(f.min, 2)} e ${num(f.max, 2)}.`;
  }
  const mudou = cfg.data && Object.entries(valores).some(([k, v]) => Number(v) !== cfg.data!.parametros[k]);

  return (
    <>
      <h1>Configurações · {loja}</h1>
      <p className="subtitulo">Parâmetros da análise. Valem na hora para o ao vivo e recalculam os indicadores de qualquer período.</p>
      <AvisoErro erro={cfg.error} />
      <section className="painel" style={{ marginTop: 24 }}>
        <h2>Parâmetros de análise</h2>
        <div className="campos">
          {Object.entries(PARAMETROS).filter(([k]) => k in valores).map(([k, p]) => (
            <label key={k} className={`campo ${erros[k] ? "invalido" : ""}`}>
              <span><strong>{p.nome}</strong> ({p.unidade})</span>
              <input type="number" step={p.passo} min={faixas[k]?.min} max={faixas[k]?.max} value={valores[k]}
                aria-invalid={!!erros[k]} onChange={(e) => setValores({ ...valores, [k]: e.target.value })} />
              <span className="ajuda">{p.ajuda} Faixa: {num(faixas[k]?.min, 2)}–{num(faixas[k]?.max, 2)}.</span>
              {erros[k] && <span className="msg-erro">{erros[k]}</span>}
            </label>
          ))}
        </div>
        <div className="acoes">
          <button className="botao" type="button" disabled={!mudou || Object.keys(erros).length > 0 || salvar.isPending}
            onClick={() => salvar.mutate(Object.fromEntries(Object.entries(valores).map(([k, v]) => [k, Number(v)])))}>
            {salvar.isPending ? "Salvando…" : "Salvar parâmetros"}
          </button>
          {mudou && <button className="botao secundario" type="button" onClick={() => cfg.data && setValores(Object.fromEntries(Object.entries(cfg.data.parametros).map(([k, v]) => [k, String(v)])))}>Descartar</button>}
          {salvar.isSuccess && !mudou && <span className="ok">✓ Salvo</span>}
        </div>
        <AvisoErro erro={salvar.error} />
      </section>
      <section className="painel" style={{ marginTop: 20 }}>
        <h2>Outras configurações</h2>
        <ul style={{ margin: "12px 0 0", paddingLeft: 20, lineHeight: 1.8, fontSize: 14 }}>
          <li>Zonas: na tela <Link to="/app/zonas">Zonas</Link> → Editar zonas.</li>
          <li>Calibração e câmeras ativas: na tela <Link to="/app/cameras">Câmeras</Link>.</li>
          <li>Pausar e retomar o servidor da loja: na tela <Link to="/app/ao-vivo">Ao vivo</Link>.</li>
        </ul>
      </section>
    </>
  );
}
