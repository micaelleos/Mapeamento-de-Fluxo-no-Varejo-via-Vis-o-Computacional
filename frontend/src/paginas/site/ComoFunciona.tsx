// docs/design-frontend/ComoFunciona.dc.html
import { Link } from "react-router-dom";
import { IconeCheck, PaginaSite } from "../../componentes/Site";

const ETAPAS = [
  ["01", "Detecção", "Um modelo de visão computacional encontra as pessoas em cada imagem e marca o ponto dos pés."],
  ["02", "Projeção na planta", "A calibração de cada câmera converte o ponto dos pés em metros na planta baixa da loja."],
  ["03", "Fusão entre câmeras", "Pontos de câmeras diferentes que caem no mesmo lugar viram uma pessoa só. Nada de contagem dupla."],
  ["04", "Trajeto anônimo", "Cada ponto ganha um número temporário que segue a pessoa pela loja, inclusive entre câmeras."],
];

const REQUISITOS: [string, string][] = [
  ["NVR com acesso por RTSP", " e um stream secundário configurado para análise (ex.: 1280×720, 10 fps)."],
  ["Um computador com placa NVIDIA", " na mesma rede do NVR."],
  ["Internet comum.", " Se cair, os dados ficam guardados na loja e são enviados depois."],
  ["Planta baixa e uma calibração por câmera:", " quatro ou mais pontos do chão medidos na planta."],
];

const IMPLANTACAO = [
  ["1. Avaliação", "Revisamos câmeras, NVR e planta e definimos as zonas."],
  ["2. Instalação", "Computador na rede da loja e ajuste do stream de análise."],
  ["3. Calibração", "Pontos do chão de cada câmera ligados à planta, com conferência visual."],
  ["4. Operação", "Dados no dashboard e monitoramento da saúde do sistema."],
];

export function ComoFunciona() {
  return (
    <PaginaSite>
      <section className="fundo-tinta">
        <div className="largura abertura">
          <p className="sobretitulo">COMO FUNCIONA</p>
          <h1>Do NVR ao mapa de calor, sem trocar nenhuma câmera</h1>
          <p className="lead">O vídeo é analisado por um computador dentro da loja. Só a posição anônima de cada pessoa na planta segue para a nuvem, onde vira indicador.</p>
        </div>
      </section>

      <section>
        <div className="largura secao">
          <h2 className="titulo-secao">A arquitetura em uma imagem</h2>
          <div className="arquitetura">
            <div className="bloco fundo-cinza" style={{ flex: "3 1 560px" }}>
              <p>Na loja · rede local</p>
              <div className="fila">
                <div className="no"><strong>Câmeras</strong><span>As que já existem</span></div>
                <span className="seta" aria-hidden="true">→</span>
                <div className="no"><strong>NVR</strong><span>Continua gravando</span></div>
                <span className="seta" aria-hidden="true">→</span>
                <div className="no escuro"><strong>Computador VIZORA</strong><span>Detecta, projeta e conta</span></div>
              </div>
            </div>
            <div style={{ flex: "0 1 150px", display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", textAlign: "center", padding: 8 }}>
              <span aria-hidden="true" style={{ color: "#00D1FF", fontSize: 32, lineHeight: 1 }}>→</span>
              <span style={{ fontSize: 13, fontWeight: 700, marginTop: 6 }}>Só coordenadas</span>
              <span style={{ fontSize: 12, color: "#475569" }}>poucos KB por segundo</span>
            </div>
            <div className="bloco" style={{ flex: "2 1 340px" }}>
              <p>Na nuvem</p>
              <div className="fila">
                <div className="no"><strong>Plataforma</strong><span>Guarda e calcula</span></div>
                <span className="seta" aria-hidden="true">→</span>
                <div className="no destaque"><strong>Dashboard</strong><span>Mapas e indicadores</span></div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="fundo-cinza">
        <div className="largura secao">
          <h2 className="titulo-secao" style={{ margin: 0 }}>O que acontece a cada meio segundo</h2>
          <p className="paragrafo" style={{ marginTop: 12, maxWidth: 720 }}>Duas vezes por segundo, o computador da loja pega uma imagem de cada câmera e faz quatro etapas.</p>
          <ol className="grade" style={{ listStyle: "none", padding: 0, margin: "40px 0 0", gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))" }}>
            {ETAPAS.map(([n, t, d]) => (
              <li key={n} className="cartao"><span className="numero">{n}</span><h3>{t}</h3><p>{d}</p></li>
            ))}
          </ol>
        </div>
      </section>

      <section>
        <div className="largura secao duas-colunas">
          <div>
            <h2 className="titulo-secao" style={{ marginBottom: 24 }}>O que a loja precisa ter</h2>
            <ul className="lista-icones">
              {REQUISITOS.map(([f, r]) => <li key={f}>{IconeCheck}<span><strong>{f}</strong>{r}</span></li>)}
            </ul>
          </div>
          <div>
            <h2 className="titulo-secao" style={{ marginBottom: 24 }}>Dois jeitos de rodar</h2>
            <div className="grade" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))", gap: 16 }}>
              <div className="cartao" style={{ padding: 22 }}><h3 style={{ marginTop: 0, fontSize: 18 }}>Tempo real</h3><p>Analisa enquanto acontece. Indicado para ocupação e filas.</p></div>
              <div className="cartao" style={{ padding: 22 }}><h3 style={{ marginTop: 0, fontSize: 18 }}>Análise noturna</h3><p>Processa as gravações do dia com a loja fechada. Indicado para layout e permanência.</p></div>
            </div>
          </div>
        </div>
      </section>

      <section className="fundo-cinza">
        <div className="largura secao">
          <h2 className="titulo-secao">Como é a implantação</h2>
          <ol className="implantacao">
            {IMPLANTACAO.map(([t, d]) => <li key={t}><strong>{t}</strong><span>{d}</span></li>)}
          </ol>
          <div style={{ marginTop: 56, display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center" }}>
            <Link to="/contato" className="botao-escuro">Avaliar a minha loja</Link>
            <Link to="/privacidade" className="link-seta">Ler sobre privacidade →</Link>
          </div>
        </div>
      </section>
    </PaginaSite>
  );
}
