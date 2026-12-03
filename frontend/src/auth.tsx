// Firebase Auth (e-mail/senha) quando VITE_FIREBASE_API_KEY existe; senão "modo local" sem login,
// para usar com o backend local (auth.modo: desligado).
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { initializeApp } from "firebase/app";
import {
  getAuth, onAuthStateChanged, signInWithEmailAndPassword, signInWithPopup, GoogleAuthProvider, signOut, sendPasswordResetEmail, type Auth, type User,
} from "firebase/auth";

const env = import.meta.env;
export const MODO_LOCAL = !env.VITE_FIREBASE_API_KEY;

let auth: Auth | null = null;
if (!MODO_LOCAL) {
  const app = initializeApp({
    apiKey: env.VITE_FIREBASE_API_KEY,
    authDomain: env.VITE_FIREBASE_AUTH_DOMAIN,
    projectId: env.VITE_FIREBASE_PROJECT_ID,
    appId: env.VITE_FIREBASE_APP_ID,
  });
  auth = getAuth(app);
}

/** ID token atual (o SDK renova sozinho quando está para expirar). */
export async function tokenAtual(): Promise<string | null> {
  if (!auth?.currentUser) return null;
  return auth.currentUser.getIdToken();
}

type Sessao = {
  carregando: boolean;
  email: string | null;
  autenticado: boolean;
  entrar: (email: string, senha: string) => Promise<void>;
  entrarComGoogle: () => Promise<void>;
  sair: () => Promise<void>;
  recuperarSenha: (email: string) => Promise<void>;
};

const Contexto = createContext<Sessao | null>(null);

export function ProvedorAuth({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<User | null>(null);
  const [carregando, setCarregando] = useState(!MODO_LOCAL);

  useEffect(() => {
    if (!auth) return;
    return onAuthStateChanged(auth, (u) => {
      setUsuario(u);
      setCarregando(false);
    });
  }, []);

  const valor: Sessao = {
    carregando,
    email: MODO_LOCAL ? "modo local" : usuario?.email ?? null,
    autenticado: MODO_LOCAL || !!usuario,
    entrar: async (email, senha) => {
      if (auth) await signInWithEmailAndPassword(auth, email, senha);
    },
    entrarComGoogle: async () => {
      if (auth) await signInWithPopup(auth, new GoogleAuthProvider());
    },
    sair: async () => {
      if (auth) await signOut(auth);
    },
    recuperarSenha: async (email) => {
      if (auth) await sendPasswordResetEmail(auth, email);
    },
  };
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useAuth(): Sessao {
  const s = useContext(Contexto);
  if (!s) throw new Error("useAuth fora do ProvedorAuth");
  return s;
}

export function mensagemErroAuth(e: unknown): string {
  const codigo = (e as { code?: string })?.code ?? "";
  if (["auth/invalid-credential", "auth/wrong-password", "auth/user-not-found", "auth/invalid-email"].includes(codigo))
    return "E-mail ou senha incorretos.";
  if (codigo === "auth/too-many-requests") return "Muitas tentativas. Aguarde alguns minutos.";
  if (codigo === "auth/network-request-failed") return "Sem conexão com o Firebase.";
  if (codigo === "auth/popup-closed-by-user" || codigo === "auth/cancelled-popup-request") return "Login com Google cancelado.";
  if (codigo === "auth/popup-blocked") return "O navegador bloqueou a janela do Google. Permita pop-ups para este site.";
  if (codigo === "auth/unauthorized-domain") return "Este endereço não está autorizado no Firebase Auth (Configurações → Domínios autorizados).";
  if (codigo === "auth/operation-not-allowed") return "Este método de login não está ativado no Firebase.";
  return "Não foi possível entrar. Tente de novo.";
}
