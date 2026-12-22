export function BarberChairArt({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 420 520"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="chair-fade" x1="210" y1="40" x2="210" y2="500">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.95" />
          <stop offset="0.72" stopColor="#ffffff" stopOpacity="0.28" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
      </defs>
      <g stroke="url(#chair-fade)" strokeWidth="1.4" strokeLinecap="round">
        <path d="M158 88c0-18 14-32 32-32h44c18 0 32 14 32 32v22H158z" />
        <path d="M170 110h68" opacity=".5" />
        <path d="M152 128c0-8 7-14 15-14h90c8 0 15 6 15 14v104c0 10-8 18-18 18h-84c-10 0-18-8-18-18z" />
        <path d="M170 146c20 14 62 14 82 0" opacity=".45" />
        <path d="M170 188h82" opacity=".35" />
        <path d="M136 236h152c12 0 22 10 22 22v28c0 12-10 22-22 22H136c-12 0-22-10-22-22v-28c0-12 10-22 22-22z" />
        <path d="M112 246c-18 2-30 12-30 28v18c0 14 12 24 28 24h20" />
        <path d="M312 246c18 2 30 12 30 28v18c0 14-12 24-28 24h-20" />
        <path d="M170 308v18h84v-18" />
        <path d="M196 326v44m32-44v44" />
        <path d="M168 370h88" />
        <path d="M186 370l-10 70m62-70l10 70" />
        <path d="M154 442h116" />
        <path d="M168 458h88" opacity=".55" />
        <path d="M122 310c-8 20-8 42 2 64" opacity=".35" />
        <path d="M302 310c8 20 8 42-2 64" opacity=".35" />
      </g>
      <g stroke="#ffffff" strokeOpacity=".14" strokeWidth="1">
        <path d="M42 454h336" />
        <path d="M70 470h280" />
        <path d="M104 486h212" />
      </g>
    </svg>
  )
}
