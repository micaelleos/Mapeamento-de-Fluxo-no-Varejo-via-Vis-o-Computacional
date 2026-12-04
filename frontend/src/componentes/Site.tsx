// Moldura do site público (cabeçalho e rodapé do design docs/design-frontend/*.dc.html).
import { useEffect, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { Logo } from "./Logo";
import { LinkGitHub } from "./GitHub";

// Dados de contato ainda não definidos no design: preencha aqui.
export const CONTATO = {
  cnpj: "[CNPJ]",
  email: "[E-MAIL DE CONTATO]",
  telefone: "[TELEFONE]",
  prazoResposta: "[PRAZO]",
};

function Cabecalho({ transparente }: { transparente: boolean }) {
  return (
    <header className={transparente ? "site-topo transparente" : "site-topo"}>
      <div className="nav">
        <Link to="/" className="marca" aria-label="VIZORA, página inicial">
          <Logo tamanho={transparente ? 34 : 36} />
          <span className="marca-nome" style={{ fontSize: transparente ? 21 : 22 }}>VIZORA</span>
        </Link>
        <nav aria-label="Site">
          <NavLink to="/como-funciona">Como funciona</NavLink>
          <NavLink to="/recursos">Recursos</NavLink>
          <NavLink to="/privacidade">Privacidade</NavLink>
          <Link to="/app">Ver o produto</Link>
        </nav>
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <LinkGitHub tamanho={22} />
          <Link className="cta-topo" to="/contato">Agendar demonstração</Link>
        </div>
      </div>
    </header>
  );
}

function Rodape({ home }: { home: boolean }) {
  return (
    <footer className={home ? "site-rodape home" : "site-rodape"}>
      <div>
        <div className="marca-rodape">
          {home && <Logo tamanho={28} />}
          <span className="nome">VIZORA</span>
          {home ? <span className="slogan-tag">RETAIL INTELLIGENCE</span> : <span>Entenda o fluxo. Transforme o varejo.</span>}
        </div>
        {home && <span style={{ fontStyle: "italic", color: "#C9D1DE" }}>Entenda o fluxo. Transforme o varejo.</span>}
        <span style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
          <span>© 2026 VIZORA · {CONTATO.cnpj} · {CONTATO.email}</span>
          <LinkGitHub tamanho={18} comTexto />
        </span>
      </div>
    </footer>
  );
}

/** Página do site: rola para o topo ao trocar de rota e aplica cabeçalho/rodapé.
 *  Na home o cabeçalho fica dentro do hero (ela usa <CabecalhoSite transparente />). */
export function PaginaSite({ home = false, children }: { home?: boolean; children: ReactNode }) {
  const { pathname } = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [pathname]);
  return (
    <div className={home ? "site home" : "site"}>
      {!home && <Cabecalho transparente={false} />}
      {children}
      <Rodape home={home} />
    </div>
  );
}

export { Cabecalho as CabecalhoSite };

export const IconeCheck = (
  <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12l5 5 9-10" fill="none" stroke="#0B1220" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" /></svg>
);
export const IconeX = (
  <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="#0B1220" strokeWidth="2.2" strokeLinecap="round" /></svg>
);
export const IconeSeta = (
  <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7" fill="none" stroke="#0B1220" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
);
