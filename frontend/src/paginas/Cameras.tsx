import { useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, type CameraConfig } from "../api";
import { useConfig, useImagens } from "../dados";
import { AvisoErro, ComLoja } from "../componentes/Estados";
import { hora, nomeCamera } from "../formato";

export function Cameras() {
  return <ComLoja>{(loja) => <CamerasLoja loja={loja} />}</ComLoja>;
}

function CamerasLoja({ loja }: { loja: string }) {
  const cfg = useConfig(loja);
  const img = useImagens(loja);
  const cams = cfg.data?.cameras ?? [];
  const calibradas = cams.filter((c) => c.calibrada).length;
  return (
    <>
      <h1>Câmeras · {loja}</h1>
      <p className="subtitulo">
        {cams.length} câmeras · {calibradas} calibradas. Envie o JSON de calibração de cada câmera: o da NVIDIA
        (<code>calibration_2025_format.json</code> da cena ou <code>camera_XXXX/calibration.json</code>) ou a homografia
        gerada por <code>scripts/calibrar_homografia.py</code>.
      </p>
      <AvisoErro erro={cfg.error} />
      {cfg.data && !cams.length && <div className="aviso-topo">A loja ainda não enviou a lista de câmeras. Inicie o servidor da loja.</div>}
      <div className="grade-cameras">
        {cams.map((c) => <CartaoCamera key={c.cam_id} loja={loja} cam={c} jpg={img.data?.cameras[c.cam_id] ?? null} />)}
      </div>
    </>
  );
}

function CartaoCamera({ loja, cam, jpg }: { loja: string; cam: CameraConfig; jpg: string | null }) {
  const qc = useQueryClient();
  const arquivo = useRef<HTMLInputElement>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const atualizar = () => ["config", "imagens", "analise", "ao-vivo"].forEach((k) => void qc.invalidateQueries({ queryKey: [k, loja] }));

  const enviar = useMutation({
    mutationFn: (f: File) => api.calibracao(loja, cam.cam_id, f),
    onSuccess: (r) => {
      setMsg(`Calibração ${r.formato_origem} aceita (${r.largura}×${r.altura})${r.aplicada ? " e aplicada." : ". Será aplicada quando a loja enviar a cena."}`);
      atualizar();
    },
    onError: () => setMsg(null),
  });
  const ativar = useMutation({
    mutationFn: (ativa: boolean) => api.salvarConfig(loja, { cameras: { [cam.cam_id]: { ativa } } }),
    onSuccess: (c) => { qc.setQueryData(["config", loja], c); atualizar(); },
  });

  return (
    <article className="camera">
      <div className="imagem">
        {jpg ? <img src={`data:image/jpeg;base64,${jpg}`} alt={`Imagem atual da ${nomeCamera(cam.cam_id)}`} /> : <span>{cam.na_cena ? "Sem imagem" : "Fora da sessão atual"}</span>}
      </div>
      <div className="corpo">
        <div className="titulo">
          <span>{nomeCamera(cam.cam_id)}</span>
          {cam.calibrada ? <span className="ok">✓ Calibrada</span> : <span className="aviso">Sem calibração</span>}
        </div>
        <div className="meta">
          {cam.cam_id}{cam.canal != null ? ` · canal ${cam.canal}` : ""}{cam.resolucao ? ` · ${cam.resolucao[0]}×${cam.resolucao[1]}` : ""}
          {cam.calibrada && (cam.origem_calibracao === "upload" ? ` · enviada às ${hora(cam.calibracao_ts)} (${cam.formato_calibracao ?? "?"})` : " · da configuração do servidor")}
        </div>
        <label className="interruptor">
          <input type="checkbox" checked={cam.ativa} disabled={ativar.isPending} onChange={(e) => ativar.mutate(e.target.checked)} />
          Usar na contagem
        </label>
        <input ref={arquivo} type="file" accept="application/json,.json" hidden
          onChange={(e) => { const f = e.target.files?.[0]; if (f) enviar.mutate(f); e.target.value = ""; }} />
        <button className="botao secundario" type="button" disabled={enviar.isPending} onClick={() => arquivo.current?.click()}>
          {enviar.isPending ? "Enviando…" : cam.calibrada ? "Trocar calibração (JSON)" : "Enviar calibração (JSON)"}
        </button>
        {msg && enviar.isSuccess && <span className="ok" style={{ whiteSpace: "normal" }}>{msg}</span>}
        {enviar.error && <span className="erro" role="alert" style={{ whiteSpace: "normal" }}>{(enviar.error as Error).message}</span>}
        <AvisoErro erro={ativar.error} />
      </div>
    </article>
  );
}
