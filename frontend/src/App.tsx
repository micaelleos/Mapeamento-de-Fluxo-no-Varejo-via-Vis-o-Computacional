import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import type { ReactNode } from "react";
import { useAuth } from "./auth";
import { ProvedorLoja } from "./loja";
import { Layout } from "./componentes/Layout";
import { Inicio } from "./paginas/Inicio";
import { Entrar } from "./paginas/Entrar";
import { Visao } from "./paginas/Visao";
import { AoVivo } from "./paginas/AoVivo";
import { Zonas } from "./paginas/Zonas";
import { Sistema } from "./paginas/Sistema";
import { Cameras } from "./paginas/Cameras";
import { Configuracoes } from "./paginas/Configuracoes";
import { ComoFunciona } from "./paginas/site/ComoFunciona";
import { Recursos } from "./paginas/site/Recursos";
import { Privacidade } from "./paginas/site/Privacidade";
import { Contato } from "./paginas/site/Contato";

function Protegida({ children }: { children: ReactNode }) {
  const { carregando, autenticado } = useAuth();
  const local = useLocation();
  if (carregando) return <p style={{ padding: 32 }}>Carregando…</p>;
  if (!autenticado) return <Navigate to="/entrar" replace state={{ de: local.pathname }} />;
  return <ProvedorLoja>{children}</ProvedorLoja>;
}

export function App() {
  return (
    <Routes>
      <Route path="/" element={<Inicio />} />
      <Route path="/como-funciona" element={<ComoFunciona />} />
      <Route path="/recursos" element={<Recursos />} />
      <Route path="/privacidade" element={<Privacidade />} />
      <Route path="/contato" element={<Contato />} />
      <Route path="/entrar" element={<Entrar />} />
      <Route path="/app" element={<Protegida><Layout /></Protegida>}>
        <Route index element={<Visao />} />
        <Route path="ao-vivo" element={<AoVivo />} />
        <Route path="zonas" element={<Zonas />} />
        <Route path="sistema" element={<Sistema />} />
        <Route path="cameras" element={<Cameras />} />
        <Route path="configuracoes" element={<Configuracoes />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
