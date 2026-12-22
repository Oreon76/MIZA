export function DevPreviewBanner() {
  return (
    <div className="flex items-center justify-center gap-2 border-b border-line bg-elevated px-4 py-2 text-center">
      <span className="mono text-[9px] font-bold uppercase tracking-[0.16em] text-white-72">
        Dev preview
      </span>
      <span className="text-[10px] text-faint">· без Telegram-авторизации</span>
    </div>
  )
}
