// docs/design-frontend/Contato.dc.html
import { useState, type FormEvent } from "react";
import { CONTATO, PaginaSite } from "../../componentes/Site";

const PASSOS = [
  `Respondemos em até ${CONTATO.prazoResposta} para marcar o horário.`,
  "Na demonstração, você vê o mapa de calor, as zonas e os indicadores.",
  "Se fizer sentido, combinamos a avaliação técnica de uma loja piloto.",
];

export function Contato() {
  const [enviado, setEnviado] = useState(false);

  // TODO: ainda não há destino para o pedido (backend/e-mail). Como no design, só confirma na tela.
  const enviar = (e: FormEvent) => {
    e.preventDefault();
    setEnviado(true);
  };

  return (
    <PaginaSite>
      <main className="largura" style={{ paddingTop: 72, paddingBottom: 96, display: "flex", flexWrap: "wrap", gap: 48, alignItems: "flex-start" }}>
        <div style={{ flex: "1 1 380px", minWidth: 0 }}>
          <p className="sobretitulo violeta">DEMONSTRAÇÃO</p>
          <h1 style={{ fontWeight: 700, fontSize: "clamp(32px, 3.6vw, 40px)", lineHeight: 1.15 }}>Veja a VIZORA com dados de demonstração</h1>
          <p className="paragrafo" style={{ marginTop: 20 }}>Em uma conversa de cerca de 30 minutos, mostramos o dashboard e avaliamos se as câmeras e o NVR da sua loja atendem.</p>
          <h2 style={{ margin: "40px 0 16px", fontWeight: 600, fontSize: 18 }}>O que acontece depois</h2>
          <ol style={{ margin: 0, padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: 16 }}>
            {PASSOS.map((t, i) => (
              <li key={i} style={{ display: "flex", gap: 14 }}><span className="passo-num">{i + 1}</span><span style={{ fontSize: 16, lineHeight: 1.5, paddingTop: 4 }}>{t}</span></li>
            ))}
          </ol>
          <p style={{ margin: "40px 0 0", fontSize: 15, color: "#475569" }}>Prefere falar direto? {CONTATO.email} · {CONTATO.telefone}</p>
        </div>

        <div style={{ flex: "1 1 520px", minWidth: 0, background: "#fff", border: "1px solid #E5E7EB", borderRadius: 16, padding: 36 }}>
          {enviado ? (
            <div role="status" style={{ textAlign: "center", padding: "48px 8px" }}>
              <svg width="56" height="56" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#CCF6FF" /><path d="M7 12.5l3.2 3.2L17 9" fill="none" stroke="#0B1220" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
              <h2 style={{ margin: "16px 0 8px", fontWeight: 700, fontSize: 24 }}>Pedido recebido</h2>
              <p style={{ margin: "0 auto", fontSize: 16, lineHeight: 1.6, color: "#475569", maxWidth: 380 }}>Vamos entrar em contato pelo e-mail informado para marcar a demonstração.</p>
              <button type="button" onClick={() => setEnviado(false)} style={{ marginTop: 28, fontWeight: 700, fontSize: 15, background: "none", border: "1px solid #0B1220", color: "#0B1220", borderRadius: 8, padding: "12px 22px", minHeight: 44, cursor: "pointer" }}>Enviar outro pedido</button>
            </div>
          ) : (
            <form className="form-contato" onSubmit={enviar}>
              <label className="campo">Nome<input name="nome" autoComplete="name" required /></label>
              <label className="campo">Empresa<input name="empresa" autoComplete="organization" required /></label>
              <label className="campo">E-mail de trabalho<input name="email" type="email" autoComplete="email" required /></label>
              <label className="campo">Telefone<input name="telefone" type="tel" autoComplete="tel" /></label>
              <label className="campo">Número de lojas<select name="lojas"><option>1</option><option>2 a 10</option><option>11 a 50</option><option>Mais de 50</option></select></label>
              <label className="campo">Marca do NVR<select name="nvr"><option>Hikvision</option><option>Intelbras</option><option>Dahua</option><option>Outra</option><option>Não sei</option></select></label>
              <label className="campo inteiro">O que você quer entender na loja?<textarea name="mensagem" rows={4} placeholder="Ex.: se a nova área de promoções faz as pessoas pararem" /></label>
              <label className="inteiro" style={{ display: "flex", gap: 10, alignItems: "flex-start", fontSize: 14, lineHeight: 1.5, color: "#475569" }}>
                <input type="checkbox" required style={{ width: 20, height: 20, margin: "1px 0 0", accentColor: "#0B1220" }} />Concordo em ser contatado pela VIZORA sobre esta demonstração.
              </label>
              <button type="submit" className="inteiro" style={{ fontWeight: 700, fontSize: 16, background: "#00D1FF", color: "#0B1220", border: 0, borderRadius: 8, padding: 16, minHeight: 52, cursor: "pointer" }}>Pedir demonstração</button>
            </form>
          )}
        </div>
      </main>
    </PaginaSite>
  );
}
