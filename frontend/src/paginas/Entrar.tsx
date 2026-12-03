import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate, Link } from "react-router-dom";
import { MODO_LOCAL, mensagemErroAuth, useAuth } from "../auth";
import { Logo } from "../componentes/Logo";

export function Entrar() {
  const { autenticado, carregando, entrar, entrarComGoogle, recuperarSenha } = useAuth();
  const nav = useNavigate();
  const destino = (useLocation().state as { de?: string } | null)?.de ?? "/app";
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (!carregando && autenticado) return <Navigate to={destino} replace />;

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(email.trim(), senha);
      nav(destino, { replace: true });
    } catch (ex) {
      setErro(mensagemErroAuth(ex));
    } finally {
      setEnviando(false);
    }
  }

  async function google() {
    setErro(null);
    setEnviando(true);
    try {
      await entrarComGoogle();
      nav(destino, { replace: true });
    } catch (ex) {
      setErro(mensagemErroAuth(ex));
    } finally {
      setEnviando(false);
    }
  }

  async function esqueci() {
    if (!email.trim()) return setErro("Digite seu e-mail para receber o link.");
    try {
      await recuperarSenha(email.trim());
      setInfo("Se o e-mail estiver cadastrado, você receberá um link para criar uma nova senha.");
    } catch (ex) {
      setErro(mensagemErroAuth(ex));
    }
  }

  return (
    <div className="tela-entrar">
      <div className="cartao-entrar">
        <Link to="/" style={{ display: "flex", alignItems: "center", gap: 10, textDecoration: "none" }} aria-label="VIZORA, página inicial">
          <Logo tamanho={34} />
          <span className="marca-nome">VIZORA</span>
        </Link>
        <h1 style={{ marginTop: 28, fontSize: 24 }}>Entrar</h1>
        <p style={{ margin: "6px 0 0", fontSize: 14, color: "#9AA6BA" }}>Acesso para lojistas cadastrados.</p>
        {MODO_LOCAL ? (
          <p className="dica">Modo local: o Firebase não está configurado. <Link to="/app">Abrir o painel</Link></p>
        ) : (
          <>
          <button type="button" className="botao secundario" onClick={google} disabled={enviando} style={{ width: "100%", marginTop: 24 }}>
            <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.5H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 12.9 4 4 12.9 4 24s8.9 20 20 20 20-8.9 20-20c0-1.3-.1-2.4-.4-3.5z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 7.9 3.1l5.7-5.7C34 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.9-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16.2 44 24 44z"/><path fill="#1976D2" d="M43.6 20.5H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C37 39.2 44 34 44 24c0-1.3-.1-2.4-.4-3.5z"/></svg>
            Entrar com Google
          </button>
          <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 20, color: "#9AA6BA", fontSize: 13 }}>
            <span style={{ flex: 1, height: 1, background: "#1E2A3F" }} />ou com e-mail<span style={{ flex: 1, height: 1, background: "#1E2A3F" }} />
          </div>
          <form onSubmit={enviar} style={{ marginTop: 8 }}>
            <label>E-mail<input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            <label>Senha<input type="password" autoComplete="current-password" required value={senha} onChange={(e) => setSenha(e.target.value)} /></label>
            {erro && <div className="erro-caixa" role="alert" style={{ marginTop: 0 }}>{erro}</div>}
            {info && <div className="dica" style={{ marginTop: 0 }}>{info}</div>}
            <button className="botao" type="submit" disabled={enviando}>{enviando ? "Entrando…" : "Entrar"}</button>
            <button type="button" onClick={esqueci} style={{ background: "none", border: 0, color: "#00D1FF", cursor: "pointer", minHeight: 44 }}>Esqueci minha senha</button>
          </form>
          </>
        )}
      </div>
    </div>
  );
}
