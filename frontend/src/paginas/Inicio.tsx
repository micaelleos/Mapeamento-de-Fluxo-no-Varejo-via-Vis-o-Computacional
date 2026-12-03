// Home do site (docs/design-frontend/Main.dc.html).
import { Link } from "react-router-dom";
import { Logo } from "../componentes/Logo";
import { CabecalhoSite, IconeSeta, PaginaSite } from "../componentes/Site";

const ic = { width: 40, height: 40, viewBox: "0 0 24 24", fill: "none", stroke: "#00D1FF", strokeWidth: 1.6, "aria-hidden": true, style: { flex: "none" } } as const;

const RECURSOS = [
  { t: "Mapas de calor", d: "Veja as áreas de maior interesse", i: <svg {...ic} strokeLinejoin="round"><path d="M12 3l9 4.5-9 4.5-9-4.5z" /><path d="M3 12l9 4.5 9-4.5M3 16.5L12 21l9-4.5" /></svg> },
  { t: "Trajetórias", d: "Os caminhos mais comuns na loja", i: <svg {...ic} strokeLinecap="round"><circle cx="18" cy="5" r="2.5" /><circle cx="6" cy="19" r="2.5" /><path d="M8.5 19h5a3.5 3.5 0 000-7h-3a3.5 3.5 0 010-7h5" /></svg> },
  { t: "Tempo de permanência", d: "Onde e por quanto tempo param", i: <svg {...ic} strokeLinecap="round"><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg> },
  { t: "Decisões com dados", d: "Layout, exposição e equipe", i: <svg {...ic} strokeLinecap="round"><path d="M5 20V14M10 20V9M15 20V12M20 20V5" /></svg> },
];

const PROBLEMAS = [
  ["Corredor cheio não é corredor que vende", "Áreas de passagem parecem movimentadas. Separar quem só passa de quem para muda a leitura do espaço."],
  ["Várias câmeras, contagem duplicada", "Uma pessoa vista por três câmeras vira três. A VIZORA projeta todas na mesma planta e conta uma vez."],
  ["Decisões de layout no escuro", "Mudar uma gôndola de lugar sem medir antes e depois é uma aposta. Com o mapa, vira comparação."],
];

const PASSOS = [
  ["01", "Conecta ao NVR", "Um computador na loja lê as câmeras pelo NVR, sem mexer na gravação de segurança."],
  ["02", "Processa na loja", "Detecta pessoas, projeta cada uma na planta em metros e junta o que várias câmeras viram."],
  ["03", "Mostra na planta", "Só coordenadas anônimas sobem para a nuvem, onde viram mapas de calor e indicadores."],
];

const INDICADORES = [
  ["Mapa de calor", "Tempo acumulado por área, separado em trânsito e permanência."],
  ["Permanência por zona", "Quem passou pela zona e quem parou nela, por pelo menos alguns segundos."],
  ["Ocupação ao longo do dia", "Pessoas simultâneas na loja, para planejar equipe e caixas."],
  ["Trajetórias", "Caminhos mais comuns, com IDs anônimos que não identificam ninguém."],
];

const pequeno = { width: 20, height: 20, viewBox: "0 0 24 24", fill: "none", stroke: "#00D1FF", strokeWidth: 2, strokeLinecap: "round", "aria-hidden": true } as const;

export function Inicio() {
  return (
    <PaginaSite home>
      <section className="hero">
        <CabecalhoSite transparente />

        <div className="largura hero-conteudo">
          <div style={{ flex: "0 1 620px", minWidth: 0 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
              <span style={{ flex: "none", display: "flex" }}><Logo tamanho={120} /></span>
              <div>
                <div style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 600, fontSize: "clamp(44px, 6vw, 76px)", lineHeight: 1, letterSpacing: "0.04em" }}>VIZORA</div>
                <div style={{ marginTop: 10, fontSize: 15, fontWeight: 500, letterSpacing: "0.42em", color: "#00D1FF" }}>RETAIL INTELLIGENCE</div>
              </div>
            </div>
            <h1>Entenda o fluxo.<br /><span style={{ color: "#00D1FF" }}>Transforme o varejo.</span></h1>
            <p className="lead">Mapeamento do fluxo de clientes com visão computacional, usando as câmeras que a loja já tem, para decisões de layout, exposição e equipe.</p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginTop: 36 }}>
              <Link className="cta" to="/contato">Conheça a VIZORA {IconeSeta}</Link>
              <Link className="cta contorno" to="/como-funciona">Ver como funciona</Link>
            </div>
          </div>

          <div style={{ flex: "0 1 300px", minWidth: 0, display: "flex", flexDirection: "column", gap: 16, paddingTop: 8 }}>
            <div className="cartao-vidro">
              <div className="rotulo"><svg {...pequeno}><path d="M5 20V14M10 20V9M15 20V12M20 20V5" /></svg>Visitantes únicos hoje</div>
              <div className="valor">842</div>
              <svg viewBox="0 0 240 40" aria-hidden="true" style={{ width: "100%", height: 40, marginTop: 4 }}><path d="M0 32 C30 30 45 22 70 25 S110 34 135 22 S180 8 205 14 S230 6 240 4" fill="none" stroke="#00D1FF" strokeWidth="2" /></svg>
            </div>
            <div className="cartao-vidro">
              <div className="rotulo"><svg {...pequeno}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>Permanência média</div>
              <div className="valor">2 min 18 s</div>
              <div style={{ fontSize: 12, color: "#9AA6BA", marginTop: 6 }}>Dados de demonstração · sáb, 10h–14h</div>
            </div>
          </div>
        </div>

        <ul className="largura recursos">
          {RECURSOS.map((r) => (
            <li key={r.t}>{r.i}<div><strong>{r.t}</strong><span>{r.d}</span></div></li>
          ))}
        </ul>
        <div className="arco" aria-hidden="true" style={{ right: -180, bottom: -260, border: "26px solid rgba(0,209,255,0.55)" }} />
        <div className="arco" aria-hidden="true" style={{ right: -230, bottom: -330, border: "22px solid rgba(122,92,255,0.7)" }} />
      </section>

      <section className="faixa">
        <div className="largura">
          <span>Usa o CFTV e o NVR que a loja já tem</span><span style={{ color: "#00D1FF" }} aria-hidden="true">·</span>
          <span>Processamento dentro da loja</span><span style={{ color: "#00D1FF" }} aria-hidden="true">·</span>
          <span>Só coordenadas anônimas vão para a nuvem</span><span style={{ color: "#00D1FF" }} aria-hidden="true">·</span>
          <span>Várias câmeras, uma contagem só</span>
        </div>
      </section>

      <section>
        <div className="largura secao">
          <p className="sobretitulo lilas">O PROBLEMA</p>
          <h2>O contador da porta diz quantos entraram. Não diz o que aconteceu lá dentro.</h2>
          <div className="cartoes">
            {PROBLEMAS.map(([t, d]) => <article key={t}><h3>{t}</h3><p>{d}</p></article>)}
          </div>
        </div>
      </section>

      <section style={{ background: "#0B1220" }}>
        <div className="largura secao">
          <p className="sobretitulo lilas">COMO FUNCIONA</p>
          <h2>Três passos, sem câmera nova</h2>
          <ol className="passos">
            {PASSOS.map(([n, t, d], i) => (
              <li key={n} className={i === 2 ? "violeta" : undefined}><span className="num">{n}</span><h3>{t}</h3><p>{d}</p></li>
            ))}
          </ol>
          <Link to="/como-funciona" className="link-seta" style={{ marginTop: 40 }}>Entenda a arquitetura completa →</Link>
        </div>
      </section>

      <section>
        <div className="largura secao">
          <p className="sobretitulo lilas">O QUE VOCÊ PASSA A VER</p>
          <h2>Indicadores com nome, unidade e período</h2>
          <div className="indicadores">
            {INDICADORES.map(([t, d]) => <div key={t}><h3>{t}</h3><p>{d}</p></div>)}
          </div>
          <Link to="/recursos" className="link-seta" style={{ marginTop: 32 }}>Ver todos os recursos →</Link>
        </div>
      </section>

      <section style={{ background: "#0B1220", borderTop: "1px solid #1E2A3F" }}>
        <div className="largura" style={{ paddingTop: 96, paddingBottom: 96, display: "flex", flexWrap: "wrap", gap: 48, alignItems: "center" }}>
          <div style={{ flex: "1 1 440px", minWidth: 0 }}>
            <p className="sobretitulo" style={{ marginBottom: 12 }}>PRIVACIDADE POR ARQUITETURA</p>
            <h2 style={{ fontSize: 34, lineHeight: 1.25 }}>O vídeo fica na loja. Para a nuvem vão só pontos na planta.</h2>
            <p style={{ margin: "18px 0 0", fontSize: 17, lineHeight: 1.6, color: "#C9D1DE" }}>A VIZORA não faz reconhecimento facial nem identifica pessoas. Ela mede o uso do espaço, de forma agregada.</p>
            <Link to="/privacidade" className="link-seta" style={{ marginTop: 24 }}>Como tratamos os dados →</Link>
          </div>
          <div className="codigo" style={{ flex: "1 1 440px", minWidth: 0 }}>
            <div className="nota" style={{ marginBottom: 8 }}>O que sai da loja a cada meio segundo</div>
            <div>{'{ "loja": "centro_01",'}</div>
            <div>{'  "p": [ [17, '}<span style={{ color: "#00D1FF" }}>12.41, 3.08</span>{'],'}</div>
            <div>{'        [18, '}<span style={{ color: "#00D1FF" }}>4.90, 7.33</span>{'] ] }'}</div>
            <div className="nota" style={{ marginTop: 8 }}>ID anônimo e posição em metros. Nenhuma imagem.</div>
          </div>
        </div>
      </section>

      <section style={{ position: "relative", overflow: "hidden" }}>
        <div className="largura" style={{ paddingTop: 112, paddingBottom: 112, textAlign: "center", position: "relative", zIndex: 1 }}>
          <h2 style={{ margin: "0 auto", fontSize: "clamp(30px, 3.2vw, 40px)", maxWidth: 760 }}>Veja o mapa da sua loja antes de mudar o layout</h2>
          <p style={{ margin: "16px auto 0", fontSize: 18, lineHeight: 1.6, color: "#C9D1DE", maxWidth: 600 }}>Mostramos a plataforma com dados de demonstração e avaliamos com você as câmeras e o NVR da loja.</p>
          <Link className="cta" to="/contato" style={{ marginTop: 36, padding: "16px 32px" }}>Agendar demonstração {IconeSeta}</Link>
        </div>
        <div aria-hidden="true" style={{ position: "absolute", left: -200, top: -220, width: 440, height: 440, borderRadius: "50%", border: "1px solid rgba(0,209,255,0.35)" }} />
        <div aria-hidden="true" style={{ position: "absolute", left: -160, top: -180, width: 440, height: 440, borderRadius: "50%", border: "1px solid rgba(0,209,255,0.18)" }} />
      </section>
    </PaginaSite>
  );
}
