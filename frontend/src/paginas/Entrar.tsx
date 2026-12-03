import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate, Link } from "react-router-dom";
import { MODO_LOCAL, mensagemErroAuth, useAuth } from "../auth";
import { Logo } from "../componentes/Logo";

export function Entrar() {
  const { autenticado, carregando, entrar, recuperarSenha } = useAuth();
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
          <form onSubmit={enviar}>
            <label>E-mail<input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            <label>Senha<input type="password" autoComplete="current-password" required value={senha} onChange={(e) => setSenha(e.target.value)} /></label>
            {erro && <div className="erro-caixa" role="alert" style={{ marginTop: 0 }}>{erro}</div>}
            {info && <div className="dica" style={{ marginTop: 0 }}>{info}</div>}
            <button className="botao" type="submit" disabled={enviando}>{enviando ? "Entrando…" : "Entrar"}</button>
            <button type="button" onClick={esqueci} style={{ background: "none", border: 0, color: "#00D1FF", cursor: "pointer", minHeight: 44 }}>Esqueci minha senha</button>
          </form>
        )}
      </div>
    </div>
  );
}
