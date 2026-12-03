import { NavLink, Outlet } from "react-router-dom";
import { useAuth, MODO_LOCAL } from "../auth";
import { useLoja } from "../loja";
import { Logo } from "./Logo";
import { LinkGitHub } from "./GitHub";

const I = {
  visao: <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><rect x="3" y="3" width="7" height="9" rx="1.5" /><rect x="14" y="3" width="7" height="5" rx="1.5" /><rect x="14" y="12" width="7" height="9" rx="1.5" /><rect x="3" y="16" width="7" height="5" rx="1.5" /></svg>,
  aoVivo: <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><circle cx="12" cy="12" r="3" /><path d="M5.6 5.6a9 9 0 0 0 0 12.8M18.4 5.6a9 9 0 0 1 0 12.8M8.5 8.5a5 5 0 0 0 0 7M15.5 8.5a5 5 0 0 1 0 7" /></svg>,
  zonas: <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 12h18M12 3v18" strokeDasharray="3 3" /></svg>,
  sistema: <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M3 12h4l3-7 4 14 3-7h4" /></svg>,
  cameras: <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><rect x="2" y="6" width="14" height="12" rx="2" /><path d="M16 10l6-3v10l-6-3z" /></svg>,
  config: <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0" /><circle cx="16" cy="6" r="2" /><circle cx="10" cy="12" r="2" /><circle cx="18" cy="18" r="2" /></svg>,
};

export function Layout() {
  const { email, sair } = useAuth();
  const { lojas, loja, setLoja } = useLoja();
  const link = ({ isActive }: { isActive: boolean }) => (isActive ? "ativo" : undefined);
  return (
    <div className="app">
      <aside className="lateral">
        <NavLink to="/app" className="marca" aria-label="VIZORA, visão geral">
          <Logo />
          <span className="marca-nome">VIZORA</span>
        </NavLink>
        <nav className="menu" aria-label="Produto">
          <NavLink to="/app" end className={link}>{I.visao}Visão geral</NavLink>
          <NavLink to="/app/ao-vivo" className={link}>{I.aoVivo}Ao vivo</NavLink>
          <NavLink to="/app/zonas" className={link}>{I.zonas}Zonas</NavLink>
          <NavLink to="/app/sistema" className={link}>{I.sistema}Saúde do sistema</NavLink>
          <NavLink to="/app/cameras" className={link}>{I.cameras}Câmeras</NavLink>
          <NavLink to="/app/configuracoes" className={link}>{I.config}Configurações</NavLink>
          <NavLink to="/" className="rodape">← Voltar ao site</NavLink>
          <LinkGitHub tamanho={18} comTexto className="rodape" />
        </nav>
        {lojas.length > 1 && (
          <label className="rotulo-select" style={{ marginTop: 20, padding: "0 8px", color: "#9AA6BA" }}>
            Loja
            <select value={loja ?? ""} onChange={(e) => setLoja(e.target.value)} style={{ flex: 1 }}>
              {lojas.map((l) => <option key={l} value={l}>{l}</option>)}
            </select>
          </label>
        )}
        <div className="usuario">
          {email}
          {!MODO_LOCAL && <div><button type="button" onClick={() => void sair()}>Sair</button></div>}
        </div>
      </aside>
      <main className="principal">
        <Outlet />
      </main>
    </div>
  );
}
