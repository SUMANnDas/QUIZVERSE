export function QuizverseLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <svg
        width="30"
        height="30"
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <rect width="32" height="32" rx="7" fill="#0F172A" />
        <path
          d="M16 6.5C10.753 6.5 6.5 10.753 6.5 16C6.5 21.247 10.753 25.5 16 25.5C18.082 25.5 20.008 24.83 21.576 23.692L24.25 26.25L26.25 24.25L23.598 21.6C24.79 20.02 25.5 18.09 25.5 16C25.5 10.753 21.247 6.5 16 6.5ZM16 21.75C12.824 21.75 10.25 19.176 10.25 16C10.25 12.824 12.824 10.25 16 10.25C19.176 10.25 21.75 12.824 21.75 16C21.75 19.176 19.176 21.75 16 21.75Z"
          fill="#F8FAFC"
        />
        <circle cx="16" cy="16" r="2.75" fill="#2563EB" />
      </svg>
      {!compact && (
        <div className="flex flex-col leading-none">
          <span className="text-[15px] font-bold tracking-tight text-slate-900">QUIZVERSE</span>
          <span className="text-[10px] font-medium uppercase tracking-wider text-slate-500">Assessment Suite</span>
        </div>
      )}
    </div>
  );
}
