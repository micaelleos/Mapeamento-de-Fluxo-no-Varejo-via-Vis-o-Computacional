// docs/design-frontend/Privacidade.dc.html
import { IconeCheck, IconeX, PaginaSite } from "../../componentes/Site";

const NAO_FAZ = [
  "Não faz reconhecimento facial.",
  "Não identifica nem acompanha uma pessoa específica entre visitas.",
  "Não envia imagens para a nuvem.",
  "Não cruza posições com cadastro, CPF ou dados de clientes.",
];

const CONTROLES = [
  "Conexões só de saída, criptografadas (TLS). Nenhuma porta aberta na loja.",
  "Senhas do NVR guardadas fora dos arquivos de configuração.",
  "Os números de trajeto são temporários e recomeçam a cada sessão.",
  "A fila de envio local é apagada assim que a nuvem confirma o recebimento.",
];

const FAQ = [
  ["A VIZORA grava vídeo?", "Não. Ela lê as imagens ao vivo ou as gravações que o NVR já faz, calcula as posições e descarta as imagens."],
  ["Dá para saber quem é a pessoa pelo número do trajeto?", "O número não carrega nome, rosto ou imagem e recomeça a cada sessão de processamento."],
  ["E se a internet da loja cair?", "As posições ficam numa fila local e são enviadas quando a conexão volta. As imagens continuam sem sair da loja."],
  ["Preciso avisar os clientes?", "Essa definição é do seu jurídico. Podemos fornecer a descrição técnica do que é coletado para apoiar a decisão."],
];

export function Privacidade() {
  return (
    <PaginaSite>
      <section className="fundo-tinta">
        <div className="largura abertura">
          <p className="sobretitulo">PRIVACIDADE E RESPONSABILIDADE</p>
          <h1>Medimos o uso do espaço. Não identificamos pessoas.</h1>
          <p className="lead">A privacidade da VIZORA começa na arquitetura: o vídeo é analisado dentro da loja e só posições anônimas na planta seguem para a nuvem.</p>
        </div>
      </section>

      <section>
        <div className="largura secao">
          <h2 className="titulo-secao">O que fica e o que sai da loja</h2>
          <div className="grade" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(340px, 1fr))", gap: 24 }}>
            <div className="fundo-cinza" style={{ border: "1px solid #CBD2DC", borderRadius: 16, padding: 28 }}>
              <h3 style={{ margin: "0 0 16px", fontWeight: 600, fontSize: 20 }}>Fica na loja</h3>
              <ul className="lista-pontos">
                <li>O vídeo e as imagens das câmeras</li>
                <li>A gravação de segurança, que continua no NVR como antes</li>
                <li>As detecções de cada câmera, descartadas após o cálculo</li>
              </ul>
            </div>
            <div style={{ border: "2px solid #00D1FF", borderRadius: 16, padding: 27 }}>
              <h3 style={{ margin: "0 0 16px", fontWeight: 600, fontSize: 20 }}>Vai para a nuvem</h3>
              <ul className="lista-pontos">
                <li>Um número temporário por trajeto, sem ligação com quem é a pessoa</li>
                <li>A posição na planta, em metros, e o horário</li>
                <li>Dados técnicos: câmeras conectadas, latência e pendências de envio</li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      <section className="fundo-cinza">
        <div className="largura secao duas-colunas">
          <div>
            <h2 className="titulo-secao" style={{ marginBottom: 24 }}>O que a VIZORA não faz</h2>
            <ul className="lista-icones" style={{ gap: 14 }}>{NAO_FAZ.map((t) => <li key={t}>{IconeX}<span>{t}</span></li>)}</ul>
          </div>
          <div>
            <h2 className="titulo-secao" style={{ marginBottom: 24 }}>Controles técnicos</h2>
            <ul className="lista-icones" style={{ gap: 14 }}>{CONTROLES.map((t) => <li key={t}>{IconeCheck}<span>{t}</span></li>)}</ul>
          </div>
        </div>
      </section>

      <section>
        <div className="largura secao">
          <div className="caixa-compartilhada">
            <h2>Responsabilidade compartilhada</h2>
            <p>A arquitetura reduz o risco, mas não garante, sozinha, conformidade com a LGPD. A base legal, o aviso aos clientes na loja e a política de retenção são definidos com o seu jurídico ou encarregado de dados. Ajudamos com a documentação técnica dessa avaliação.</p>
          </div>

          <h2 className="titulo-secao" style={{ margin: "72px 0 24px" }}>Perguntas frequentes</h2>
          <div className="faq">
            {FAQ.map(([p, r], i) => (
              <details key={p} open={i === 0}><summary>{p}</summary><p>{r}</p></details>
            ))}
          </div>
        </div>
      </section>
    </PaginaSite>
  );
}
