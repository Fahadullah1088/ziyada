export function Mark({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect x="3" y="18" width="6" height="10" rx="1" fill="#00A86B" />
      <rect x="13" y="12" width="6" height="16" rx="1" fill="#F5A524" />
      <rect x="23" y="5" width="6" height="23" rx="1" fill="#0B1F3A" />
    </svg>
  );
}

export function CarPlate({ swatch, body }: { swatch: string; body: string }) {
  return (
    <div className="relative grid h-40 place-items-center overflow-hidden" style={{ background: `linear-gradient(160deg, ${swatch}, #0B1F3A)` }}>
      <svg viewBox="0 0 200 80" className="w-4/5 opacity-90" aria-hidden>
        <path d="M20 52h160l-12-18c-6-8-16-14-28-16l-22-4H78L58 20c-8 2-16 8-22 16L20 52z" fill="rgba(255,255,255,0.9)" />
        <circle cx="58" cy="56" r="10" fill="#0B1F3A" />
        <circle cx="142" cy="56" r="10" fill="#0B1F3A" />
        <path d="M78 28h40l8 12H70l8-12z" fill="rgba(11,31,58,0.25)" />
      </svg>
      <span className="absolute bottom-2 end-2 rounded-full bg-white/90 px-2 py-0.5 text-[11px] font-medium text-navy">{body}</span>
    </div>
  );
}
