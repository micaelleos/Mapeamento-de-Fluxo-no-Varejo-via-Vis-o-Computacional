import { Link } from "react-router-dom";
import { Logo } from "../componentes/Logo";
import { useAuth } from "../auth";

const RECURSOS = [
  ["Mapas de calor", "Veja as áreas de maior interesse"],
  ["Trajetórias", "Os caminhos mais comuns na loja"],
  ["Tempo de permanência", "Onde e por quanto tempo param"],
  ["Decisões com dados", "Layout, exposição e equipe"],
];

export function Inicio() {
  const { autenticado } = useAuth();
  const entrar = autenticado ? "/app" : "/entrar";
  return (
    <div className="site">
      <section className="hero">
        <header className="nav">
          <Link to="/" style={{ display: "flex", alignItems: "center", gap: 12, textDecoration: "none" }} aria-label="VIZORA, página inicial">
            <Logo tamanho={34} />
            <span className="marca-nome" style={{ fontSize: 21 }}>VIZORA</span>
          </Link>
          <nav>
            <a href="#como-funciona">Como funciona</a>
            <a href="#problema">O problema</a>
            <a href="#privacidade">Privacidade</a>
            <Link to="/app">Ver o produto</Link>
          </nav>
          <Link className="pilula" to={entrar}>{autenticado ? "Abrir o painel" : "Entrar"}</Link>
        </header>

        <div className="conteudo">
          <div style={{ flex: "0 1 620px", minWidth: 0 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 22 }}>
              <Logo tamanho={72} />
              <div>
                <div style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 600, fontSize: "clamp(44px, 6vw, 76px)", lineHeight: 1, letterSpacing: "0.04em" }}>VIZORA</div>
                <div style={{ marginTop: 10, fontSize: 15, fontWeight: 500, letterSpacing: "0.42em", color: "#00D1FF" }}>RETAIL INTELLIGENCE</div>
              </div>
            </div>
            <h1>Entenda o fluxo.<br /><span style={{ color: "#00D1FF" }}>Transforme o varejo.</span></h1>
            <p className="lead">Mapeamento do fluxo de clientes com visão computacional, usando as câmeras que a loja já tem, para decisões de layout, exposição e equipe.</p>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginTop: 36 }}>
              <Link className="cta" to={entrar}>{autenticado ? "Abrir o painel" : "Entrar no painel"} →</Link>
              <a className="cta contorno" href="#como-funciona">Ver como funciona</a>
            </div>
          </div>
          <div style={{ flex: "0 1 300px", minWidth: 0, display: "flex", flexDirection: "column", gap: 16, paddingTop: 8 }}>
            <div className="cartao-vidro">
              <div style={{ fontSize: 14, color: "#D3DAE6" }}>Visitantes únicos</div>
              <div style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 700, fontSize: 34, marginTop: 6 }}>842</div>
              <div style={{ fontSize: 12, color: "#9AA6BA", marginTop: 6 }}>Exemplo ilustrativo</div>
            </div>
            <div className="cartao-vidro">
              <div style={{ fontSize: 14, color: "#D3DAE6" }}>Permanência média</div>
              <div style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 700, fontSize: 34, marginTop: 6 }}>2 min 18 s</div>
              <div style={{ fontSize: 12, color: "#9AA6BA", marginTop: 6 }}>Exemplo ilustrativo</div>
            </div>
          </div>
        </div>

        <ul className="recursos">
          {RECURSOS.map(([t, d]) => <li key={t}><strong>{t}</strong><span>{d}</span></li>)}
        </ul>
      </section>

      <section className="faixa">
        <div>
          <span>Usa as câmeras que a loja já tem</span><span style={{ color: "#00D1FF" }} aria-hidden="true">·</span>
          <span>Detecção perto das câmeras</span><span style={{ color: "#00D1FF" }} aria-hidden="true">·</span>
          <span>Coordenadas anônimas na nuvem</span><span style={{ color: "#00D1FF" }} aria-hidden="true">·</span>
          <span>Várias câmeras, uma contagem só</span>
        </div>
      </section>

      <section id="problema" className="secao">
        <p className="sobretitulo">O PROBLEMA</p>
        <h2>O contador da porta diz quantos entraram. Não diz o que aconteceu lá dentro.</h2>
        <div className="cartoes">
          <article><h3>Corredor cheio não é corredor que vende</h3><p>Áreas de passagem parecem movimentadas. Separar quem só passa de quem para muda a leitura do espaço.</p></article>
          <article><h3>Várias câmeras, contagem duplicada</h3><p>Uma pessoa vista por três câmeras vira três. A VIZORA projeta todas na mesma planta e conta uma vez.</p></article>
          <article><h3>Decisões de layout no escuro</h3><p>Mudar uma gôndola de lugar sem medir antes e depois é uma aposta. Com o mapa, vira comparação.</p></article>
        </div>
      </section>

      <section id="como-funciona" style={{ background: "#0B1220" }}>
        <div className="secao">
          <p className="sobretitulo">COMO FUNCIONA</p>
          <h2>Três passos, sem câmera nova</h2>
          <ol className="passos">
            <li><span style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 700, color: "#00D1FF" }}>01</span><h3>Lê as câmeras</h3><p>O servidor da loja lê as câmeras (ou as gravações) e detecta as pessoas com YOLO.</p></li>
            <li><span style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 700, color: "#00D1FF" }}>02</span><h3>Projeta na planta</h3><p>Cada pessoa vira um ponto em metros na planta; o que várias câmeras viram é unido numa pessoa só.</p></li>
            <li className="violeta"><span style={{ fontFamily: "Montserrat, sans-serif", fontWeight: 700, color: "#A897FF" }}>03</span><h3>Mostra os indicadores</h3><p>Mapas de calor, permanência e conversão por zona, ao vivo e por período.</p></li>
          </ol>
        </div>
      </section>

      <section id="privacidade" className="secao">
        <p className="sobretitulo">PRIVACIDADE</p>
        <h2>Pessoas viram pontos, não rostos.</h2>
        <div className="cartoes">
          <article><h3>Sem reconhecimento facial</h3><p>O sistema só detecta a silhueta para saber onde a pessoa pisa. Não identifica ninguém.</p></article>
          <article><h3>IDs temporários</h3><p>Cada trilha recebe um número que só vale enquanto a pessoa está na cena.</p></article>
          <article><h3>Acesso restrito</h3><p>O painel exige login, e as imagens de referência das câmeras só aparecem para usuários autorizados.</p></article>
        </div>
      </section>

      <footer>
        <div>
          <span>VIZORA · Retail Intelligence — projeto de demonstração</span>
          <Link to={entrar} style={{ color: "#00D1FF" }}>{autenticado ? "Abrir o painel" : "Entrar"}</Link>
        </div>
      </footer>
    </div>
  );
}
