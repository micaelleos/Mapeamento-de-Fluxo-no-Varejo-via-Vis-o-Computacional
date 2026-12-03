export function Logo({ tamanho = 30 }: { tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 48 48" aria-hidden="true">
      <g fill="none" stroke="#00D1FF" strokeWidth="3" strokeLinecap="round">
        <path d="M4 14V6h8" /><path d="M36 6h8v8" /><path d="M44 34v8h-8" /><path d="M12 42H4v-8" />
        <path d="M8 24c4-7 9.5-11 16-11s12 4 16 11c-4 7-9.5 11-16 11S12 31 8 24z" />
      </g>
      <circle cx="24" cy="24" r="5.5" fill="#00D1FF" />
    </svg>
  );
}
