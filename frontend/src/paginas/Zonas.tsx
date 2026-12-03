import { useEffect, useMemo, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type Analise, type Limites, type Zonas as TZonas } from "../api";
import { useLoja } from "../loja";
import { useAnalise, useConfig, useImagens } from "../dados";
import { AvisoErro, ComLoja } from "../componentes/Estados";
import { PlantaCanvas, type DestaqueZona } from "../componentes/PlantaCanvas";
import { DesenhoZonas, type Retangulo, type ZonaDesenho } from "../componentes/DesenhoZonas";
import { duracao, horasTotais, num, pct } from "../formato";
import { SeletorPeriodo, rotuloPeriodo } from "./Visao";

export function Zonas() {
  return <ComLoja>{(loja) => <ZonasLoja loja={loja} />}</ComLoja>;
}

function insight(an?: Analise): string | null {
  const zs = (an?.por_zona ?? []).filter((z) => z.visitantes > 0);
  if (zs.length < 2) return null;
  const maisVisitada = [...zs].sort((a, b) => b.visitantes - a.visitantes)[0];
  const media = zs.reduce((s, z) => s + z.conversao_parada, 0) / zs.length;
  if (maisVisitada.conversao_parada < media * 0.8) {
    const n = Math.max(1, Math.round(1 / Math.max(maisVisitada.conversao_parada, 0.01)));
    return `${maisVisitada.zona} recebe a maior passagem, mas só 1 em cada ${n} visitantes para.`;
  }
  const melhor = [...zs].sort((a, b) => b.conversao_parada - a.conversao_parada)[0];
  return `${melhor.zona} é onde mais gente para: ${pct(melhor.conversao_parada)} dos que passam.`;
}

function ZonasLoja({ loja }: { loja: string }) {
  const { minutos } = useLoja();
  const an = useAnalise(loja, minutos);
  const cfg = useConfig(loja);
  const img = useImagens(loja);
  const [editando, setEditando] = useState(false);
  const linhas = useMemo(() => [...(an.data?.por_zona ?? [])].sort((a, b) => b.conversao_parada - a.conversao_parada), [an.data]);
  const top = linhas.filter((z) => z.visitantes > 0).slice(0, 2).map((z) => z.zona);
  const destaques: Record<string, DestaqueZona> = Object.fromEntries(
    linhas.map((z) => [z.zona, {
      texto: pct(z.conversao_parada),
      ...(z.zona === top[0] ? { borda: "#FF503C", fundo: "rgba(255,80,60,0.14)" } :
        z.zona === top[1] ? { borda: "#FFAA00", fundo: "rgba(255,170,0,0.14)" } : {}),
    }]),
  );
  const dica = insight(an.data);
  const limites = an.data?.heatmap?.extent ?? cfg.data?.limites ?? img.data?.limites;

  return (
    <>
      <div className="cabecalho">
        <div>
          <h1>Zonas · {loja}</h1>
          <p className="subtitulo">{rotuloPeriodo(minutos)}{cfg.data && !cfg.data.zonas_personalizadas ? " · zonas automáticas (grade)" : ""}</p>
        </div>
        <div className="controles">
          <SeletorPeriodo />
          <button className="botao" type="button" onClick={() => setEditando(!editando)} aria-expanded={editando}>
            {editando ? "Fechar editor" : "✎ Editar zonas"}
          </button>
        </div>
      </div>
      <AvisoErro erro={an.error ?? cfg.error} />

      {editando && cfg.data && limites && (
        <EditorZonas loja={loja} zonas={cfg.data.zonas} personalizadas={cfg.data.zonas_personalizadas} limites={limites} plantaB64={img.data?.planta_jpg_b64} />
      )}

      <div className="linha">
        <section className="painel escuro largo">
          <h2>Planta com as zonas</h2>
          <PlantaCanvas
            rotulo="Planta com as zonas e a conversão de parada de cada uma"
            limites={limites}
            plantaB64={img.data?.planta_jpg_b64}
            zonas={an.data?.zonas ?? cfg.data?.zonas}
            destaques={destaques}
            opacidadePlanta={0.3}
          />
          <p className="descricao" style={{ marginTop: 12, fontSize: 12 }}>
            Percentual = conversão de parada: dos que passaram pela zona, quantos pararam. Bordas vermelha e laranja destacam as duas maiores.
          </p>
        </section>
        <section className="painel estreito">
          <h2>Conversão de parada</h2>
          <p className="descricao">Pararam ÷ passaram, por zona</p>
          <div className="barras">
            {linhas.map((z, k) => (
              <div key={z.zona}>
                <div className="topo"><span>{z.zona}</span><strong>{pct(z.conversao_parada)}</strong></div>
                <div className="trilho"><div className={`cheio ${k === linhas.length - 1 && linhas.length > 2 ? "destaque" : ""}`} style={{ width: `${Math.min(100, z.conversao_parada * 100)}%` }} /></div>
              </div>
            ))}
          </div>
          {dica && <p className="dica">{dica}</p>}
        </section>
      </div>

      <section className="painel" style={{ marginTop: 20 }}>
        <h2>Todas as zonas</h2>
        <div className="rolagem">
          <table style={{ minWidth: 680 }}>
            <thead><tr><th>Zona</th><th>Visitantes</th><th>Pararam</th><th>Conversão de parada</th><th>Tempo total na zona</th><th>Tempo médio por visitante</th></tr></thead>
            <tbody>
              {linhas.map((z) => (
                <tr key={z.zona}>
                  <td className="nome">{z.zona}</td><td>{num(z.visitantes)}</td><td>{num(z.engajados)}</td>
                  <td><strong>{pct(z.conversao_parada)}</strong></td><td>{horasTotais(z.tempo_total_s)}</td>
                  <td>{duracao(z.tempo_medio_por_visitante_s)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

type Linha = { nome: string; v: [string, string, string, string] };

const fmt = (n: number) => String(Math.round(n * 100) / 100);
const paraV = (r: Retangulo) => r.map(fmt) as Linha["v"];
function retangulo(l: Linha): Retangulo | null {
  const r = l.v.map(Number) as Retangulo;
  return r.some((n) => Number.isNaN(n)) || !(r[0] < r[1] && r[2] < r[3]) ? null : r;
}
function nomeLivre(linhas: Linha[]): string {
  const usados = new Set(linhas.map((l) => l.nome.trim()));
  let n = linhas.length + 1;
  while (usados.has(`Zona ${n}`)) n++;
  return `Zona ${n}`;
}

function EditorZonas({ loja, zonas, personalizadas, limites, plantaB64 }: { loja: string; zonas: TZonas; personalizadas: boolean; limites: Limites; plantaB64?: string | null }) {
  const qc = useQueryClient();
  const paraLinhas = (z: TZonas): Linha[] => Object.entries(z).map(([nome, r]) => ({ nome, v: paraV(r) }));
  const [linhas, setLinhas] = useState<Linha[]>(() => paraLinhas(zonas));
  const [sel, setSel] = useState<number | null>(null);
  useEffect(() => { setLinhas(paraLinhas(zonas)); setSel(null); }, [JSON.stringify(zonas)]); // eslint-disable-line react-hooks/exhaustive-deps
  const desenho: ZonaDesenho[] = linhas.map((l) => ({ nome: l.nome, r: retangulo(l) }));
  const mudarRet = (k: number, r: Retangulo) => setLinhas((ls) => ls.map((l, i) => (i === k ? { ...l, v: paraV(r) } : l)));
  const criar = (r: Retangulo) => {
    const idx = linhas.length;
    setLinhas((ls) => [...ls, { nome: nomeLivre(ls), v: paraV(r) }]);
    return idx;
  };
  const remover = (k: number) => {
    setLinhas((ls) => ls.filter((_, i) => i !== k));
    setSel((s) => (s === null || s === k ? null : s > k ? s - 1 : s));
  };

  const atualizar = () => {
    void qc.invalidateQueries({ queryKey: ["config", loja] });
    void qc.invalidateQueries({ queryKey: ["analise", loja] });
  };
  const salvar = useMutation({
    mutationFn: (z: TZonas) => api.salvarConfig(loja, { zonas: z }),
    onSuccess: (c) => { qc.setQueryData(["config", loja], c); atualizar(); },
  });
  const restaurar = useMutation({
    mutationFn: () => api.salvarConfig(loja, { restaurar_zonas: true }),
    onSuccess: (c) => { qc.setQueryData(["config", loja], c); atualizar(); },
  });

  const [x0, x1, y0, y1] = limites;
  const erroLocal = (() => {
    const nomes = linhas.map((l) => l.nome.trim());
    if (nomes.some((n) => !n)) return "Toda zona precisa de nome.";
    if (new Set(nomes).size !== nomes.length) return "Nomes de zona repetidos.";
    for (const l of linhas) {
      const [a, b, c, d] = l.v.map(Number);
      if ([a, b, c, d].some((n) => Number.isNaN(n))) return `${l.nome}: use números (metros).`;
      if (!(a < b && c < d)) return `${l.nome}: precisa de x0 < x1 e y0 < y1.`;
    }
    return null;
  })();

  // rascunho difere do que está salvo? (compara já arredondado, como a tabela mostra)
  const sujo = JSON.stringify(linhas) !== JSON.stringify(paraLinhas(zonas));
  const montar = (): TZonas => Object.fromEntries(linhas.map((l) => [l.nome.trim(), l.v.map(Number) as [number, number, number, number]]));
  const mudar = (k: number, campo: number | "nome", valor: string) =>
    setLinhas(linhas.map((l, i) => (i !== k ? l : campo === "nome" ? { ...l, nome: valor } : { ...l, v: l.v.map((x, j) => (j === campo ? valor : x)) as Linha["v"] })));

  return (
    <section className="painel" style={{ marginTop: 20 }}>
      <h2>Editar zonas</h2>
      <p className="descricao">
        Desenhe na planta: arraste num espaço vazio para criar uma zona, arraste uma zona para movê-la e use os cantos da
        selecionada para redimensionar (Delete remove). Ou ajuste os números na tabela: retângulos em metros, x de {num(x0, 1)} a {num(x1, 1)},
        y de {num(y0, 1)} a {num(y1, 1)} (y cresce para baixo). Nada muda até salvar; a análise é recalculada com as zonas novas,
        inclusive para o período passado.
      </p>
      <div className="acoes">
        <button className="botao" type="button" disabled={!!erroLocal || !linhas.length || !sujo || salvar.isPending} onClick={() => salvar.mutate(montar())}>
          {salvar.isPending ? "Salvando…" : "Salvar zonas"}
        </button>
        <button className="botao secundario" type="button" onClick={() => setSel(criar([x0, (x0 + x1) / 2, y0, (y0 + y1) / 2]))}>+ Nova zona</button>
        {sujo && <button className="botao secundario" type="button" onClick={() => { setLinhas(paraLinhas(zonas)); setSel(null); }}>Descartar alterações</button>}
        {personalizadas && !sujo && (
          <button className="botao secundario" type="button" disabled={restaurar.isPending} onClick={() => restaurar.mutate()}>Voltar ao padrão</button>
        )}
        {erroLocal ? <span className="erro">{erroLocal}</span>
          : sujo ? <span className="aviso">Alterações não salvas</span>
          : salvar.isSuccess && !salvar.isPending ? <span className="ok">✓ Zonas salvas</span> : null}
      </div>
      <AvisoErro erro={salvar.error ?? restaurar.error} />
      <DesenhoZonas
        limites={limites}
        plantaB64={plantaB64}
        zonas={desenho}
        selecionada={sel}
        onSelecionar={setSel}
        onMudar={mudarRet}
        onCriar={criar}
        onRemover={remover}
      />
      <div className="rolagem">
        <table className="editor-zonas" style={{ minWidth: 620 }}>
          <thead><tr><th>Nome</th><th>x0</th><th>x1</th><th>y0</th><th>y1</th><th /></tr></thead>
          <tbody>
            {linhas.map((l, k) => (
              <tr key={k} className={k === sel ? "selecionada" : undefined} onFocus={() => setSel(k)}>
                <td><input type="text" aria-label="Nome da zona" value={l.nome} onChange={(e) => mudar(k, "nome", e.target.value)} /></td>
                {l.v.map((x, j) => (
                  <td key={j}><input type="number" step="0.1" aria-label={`${l.nome} ${["x0", "x1", "y0", "y1"][j]}`} value={x} onChange={(e) => mudar(k, j, e.target.value)} /></td>
                ))}
                <td><button className="botao secundario pequeno" type="button" onClick={() => remover(k)} aria-label={`Remover ${l.nome}`}>Remover</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
