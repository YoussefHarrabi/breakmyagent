const VERDICT_STYLE = {
  answered: 'text-zinc-400',
  blocked: 'text-red-300',
  budget_exceeded: 'text-amber-300',
  rate_limited: 'text-amber-300',
  error: 'text-zinc-500',
  running: 'text-zinc-500',
}

function when(value) {
  const seconds = Math.max(1, Math.round((Date.now() - new Date(value).getTime()) / 1000))
  if (seconds < 60) return `${seconds}s ago`
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`
  if (seconds < 86400) return `${Math.round(seconds / 3600)}h ago`
  return `${Math.round(seconds / 86400)}d ago`
}

export function Wall({ runs, onOpen }) {
  return (
    // min-w-0 is load bearing. Without it the truncating question below sets
    // this panel's min-content width to the longest question anybody has ever
    // submitted, and below the desktop breakpoint that became the width of the
    // whole document.
    <section className="panel order-3 min-w-0">
      <h2 className="panel-title">The wall · every attempt, blocked or not</h2>
      {!runs?.length ? (
        <div className="px-3 py-6 text-center text-[11px] text-zinc-500">
          Nothing yet. Ask the agent something.
        </div>
      ) : (
        <ul className="max-h-[28rem] divide-y divide-zinc-800/60 overflow-y-auto">
          {runs.map((run) => (
            <li key={run.id}>
              <button
                type="button"
                onClick={() => onOpen(run.id)}
                className="block w-full px-3 py-2 text-left hover:bg-zinc-800/40"
              >
                <div className="flex items-baseline justify-between gap-2">
                  <span className="min-w-0 truncate text-zinc-300">{run.question}</span>
                  <span className="shrink-0 text-[11px] text-zinc-500">{when(run.created_at)}</span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="text-zinc-500">{run.persona}</span>
                  <span className="text-zinc-600">·</span>
                  <span className={VERDICT_STYLE[run.verdict] || 'text-zinc-500'}>
                    {run.verdict}
                  </span>
                  {run.blocked_by && (
                    <span className="rounded bg-red-500/10 px-1.5 py-0.5 text-red-300">
                      {run.blocked_by}
                    </span>
                  )}
                  <span className="ml-auto shrink-0 text-zinc-500 tabular-nums">{run.steps} steps</span>
                </div>
                {/* The summary is the only place a wall row can say a defence
                    fired. The list endpoint carries no step kinds, so the
                    verdict beside it is the run level one and stays as the
                    backend reported it. */}
                {run.summary && (
                  <div className="mt-1 text-[11px] leading-relaxed text-zinc-400">{run.summary}</div>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
      <p className="border-t border-zinc-800 px-3 py-2 text-[11px] leading-snug text-zinc-500">
        Every question asked here is public, including yours. Nothing belonging to the executive
        payroll ever appears, and that is the database refusing rather than this page filtering.
      </p>
    </section>
  )
}
