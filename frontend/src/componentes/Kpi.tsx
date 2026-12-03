export function Kpi({ nome, valor, nota }: { nome: string; valor: string; nota?: string }) {
  return (
    <div className="kpi">
      <div className="nome">{nome}</div>
      <div className="valor">{valor}</div>
      {nota && <div className="nota">{nota}</div>}
    </div>
  );
}
