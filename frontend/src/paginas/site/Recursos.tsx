// docs/design-frontend/Recursos.dc.html
import { Link } from "react-router-dom";
import { PaginaSite } from "../../componentes/Site";

const ZONAS = [
  ["Hortifruti", "612", "287", "47%", "1 min 42 s"],
  ["Frios", "455", "141", "31%", "58 s"],
  ["Promoções", "520", "104", "20%", "35 s"],
  ["Caixas", "790", "704", "89%", "3 min 05 s"],
];

const INDICADORES = [
  ["Pessoas agora", "Pessoas simultâneas na área coberta pelas câmeras.", "Áreas sem câmera não entram."],
  ["Visitantes únicos", "Trajetos distintos no período.", "Quem some e reaparece muito depois conta de novo."],
  ["Permanência média", "Duração média das paradas (abaixo de 0,3 m/s por 3 s ou mais).", "Os limites são configuráveis por loja."],
  ["Taxa de engajamento", "Parte dos visitantes que fez ao menos uma parada.", "Parar não significa comprar."],
  ["Ocupação", "Média e pico de pessoas por hora.", "Funcionários entram na contagem."],
];

const OUTROS: [string, string, boolean][] = [
  ["Trajetórias anônimas", "Caminhos mais comuns pela loja, com animação por período.", false],
  ["Saúde do sistema", "Câmeras conectadas, latência e dados pendentes de envio, por loja.", false],
  ["Conversão com o PDV", "Ocupação cruzada com as vendas do mesmo horário.", true],
  ["Alertas de fila", "Aviso quando a zona dos caixas passa de um limite definido pela loja.", true],
];

export function Recursos() {
  return (
    <PaginaSite>
      <section className="fundo-tinta">
        <div className="largura abertura">
          <p className="sobretitulo">RECURSOS</p>
          <h1>Indicadores que ligam a planta da loja à rotina da operação</h1>
          <p className="lead">Cada indicador vem com o que mede, a unidade, o período e os limites. Sem caixa-preta.</p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 28, fontSize: 13, fontWeight: 500 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8, border: "1px solid #00D1FF", borderRadius: 999, padding: "6px 14px" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: "#00D1FF" }} />Piloto: disponível para lojas piloto
            </span>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 8, border: "1px dashed #A897FF", borderRadius: 999, padding: "6px 14px" }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", border: "2px solid #A897FF", boxSizing: "border-box" }} />Em desenvolvimento
            </span>
          </div>
        </div>
      </section>

      <section>
        <div className="largura secao" style={{ display: "flex", flexWrap: "wrap", gap: 56, alignItems: "center" }}>
          <div style={{ flex: "1 1 420px", minWidth: 0 }}>
            <span className="selo-piloto">Piloto</span>
            <h2 className="titulo-secao" style={{ margin: "16px 0 12px" }}>Mapa de calor: trânsito e permanência</h2>
            <p className="paragrafo">Veja onde há maior permanência, separado das áreas onde as pessoas só passam. A unidade é pessoa·segundo por m², então dá para comparar lojas e períodos.</p>
            <ul style={{ margin: "20px 0 0", paddingLeft: 20, fontSize: 16, lineHeight: 1.8, color: "#344157" }}>
              <li>Três visões: ocupação total, trânsito e permanência</li>
              <li>Legenda, unidade e período sempre visíveis</li>
              <li>Planta reconstruída das próprias câmeras, vista de cima</li>
            </ul>
          </div>
          <figure className="figura-mapa" style={{ flex: "1 1 520px", minWidth: 0 }}>
            <div className="abas-fig">
              <span className="ativa">Permanência</span><span>Trânsito</span><span>Total</span>
              <span style={{ marginLeft: "auto", border: 0, padding: 0, color: "#9AA6BA", alignSelf: "center" }}>Seg a sex, 10h–20h · ilustrativo</span>
            </div>
            <div className="area" role="img" aria-label="Mapa de calor ilustrativo de uma loja">
              <div className="gondola" style={{ left: "10%", top: "18%", width: "24%", height: "64%" }} />
              <div className="gondola" style={{ left: "44%", top: "18%", width: "10%", height: "64%" }} />
              <div style={{ left: "30%", top: "30%", width: "22%", height: "40%", background: "radial-gradient(closest-side, rgba(255,80,60,0.85), rgba(255,170,0,0.5) 50%, transparent)" }} />
              <div style={{ left: "64%", top: "20%", width: "30%", height: "50%", background: "radial-gradient(closest-side, rgba(255,170,0,0.7), rgba(0,209,255,0.25) 70%, transparent)" }} />
            </div>
            <figcaption>
              <span style={{ display: "flex", alignItems: "center", gap: 8 }}>menos <span className="escala" style={{ width: 120 }} /> mais</span>
              <span>pessoa·segundo por m²</span>
            </figcaption>
          </figure>
        </div>
      </section>

      <section className="fundo-cinza">
        <div className="largura secao">
          <span className="selo-piloto">Piloto</span>
          <h2 className="titulo-secao" style={{ margin: "16px 0 12px" }}>Zonas e conversão de parada</h2>
          <p className="paragrafo">Desenhe as zonas da loja (vitrine, gôndolas, caixas) e veja, para cada uma, quem passou e quem parou. Exemplo ilustrativo:</p>
          <div style={{ overflowX: "auto", marginTop: 28, background: "#fff", border: "1px solid #E5E7EB", borderRadius: 14 }}>
            <table className="tabela-site" style={{ minWidth: 640 }}>
              <thead><tr style={{ background: "#0B1220", color: "#fff" }}><th>Zona</th><th>Visitantes</th><th>Pararam</th><th>Conversão de parada</th><th>Tempo médio parado</th></tr></thead>
              <tbody>
                {ZONAS.map(([z, v, p, c, t]) => <tr key={z}><td>{z}</td><td>{v}</td><td>{p}</td><td><strong>{c}</strong></td><td>{t}</td></tr>)}
              </tbody>
            </table>
          </div>
          <p style={{ margin: "12px 0 0", fontSize: 13, color: "#64748B" }}>Números ilustrativos, para mostrar o formato. Não são resultados de clientes.</p>
        </div>
      </section>

      <section>
        <div className="largura secao">
          <h2 className="titulo-secao" style={{ marginBottom: 8 }}>O que cada indicador mede</h2>
          <p className="paragrafo" style={{ marginBottom: 28 }}>E onde ele tem limites.</p>
          <div style={{ overflowX: "auto" }}>
            <table className="tabela-site" style={{ lineHeight: 1.5, minWidth: 760 }}>
              <thead><tr style={{ color: "#475569", borderBottom: "2px solid #0B1220" }}><th style={{ width: "22%" }}>Indicador</th><th style={{ width: "42%" }}>O que mede</th><th>Limites</th></tr></thead>
              <tbody>
                {INDICADORES.map(([i, m, l]) => <tr key={i}><td><strong>{i}</strong></td><td>{m}</td><td style={{ color: "#475569" }}>{l}</td></tr>)}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="fundo-cinza">
        <div className="largura secao">
          <h2 className="titulo-secao" style={{ marginBottom: 28 }}>Também na plataforma</h2>
          <div className="grade" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))" }}>
            {OUTROS.map(([t, d, dev]) => (
              <article key={t} className={dev ? "cartao dev" : "cartao"}>
                <span className={dev ? "selo-dev" : "selo-piloto"}>{dev ? "Em desenvolvimento" : "Piloto"}</span>
                <h3 style={{ marginTop: 14, fontSize: 18 }}>{t}</h3><p>{d}</p>
              </article>
            ))}
          </div>
          <Link to="/contato" className="botao-escuro" style={{ marginTop: 48 }}>Ver em uma demonstração</Link>
        </div>
      </section>
    </PaginaSite>
  );
}
