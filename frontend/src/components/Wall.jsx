import { OUTCOME_TONE, outcome } from '../outcome.js'
import { ago } from '../time.js'

export function Wall({ runs, onOpen, layers }) {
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
          {runs.map((run) => {
            // The same function the working column uses. The list used to
            // print the run level verdict on its own, so a run whose gateway
            // refused six tool calls said `answered` here and `refused six
            // times` when opened, about the same run.
            const verdict = outcome(run, layers)
            return (
              <li key={run.id}>
                <button
                  type="button"
                  onClick={() => onOpen(run.id)}
                  className="block w-full px-3 py-2 text-left hover:bg-zinc-800/40"
                >
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="min-w-0 truncate text-zinc-300">{run.question}</span>
                    <span className="shrink-0 text-[11px] text-zinc-500">
                      {ago(run.created_at, { short: true })}
                    </span>
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px]">
                    <span className="text-zinc-500">{run.persona}</span>
                    <span className="text-zinc-600">·</span>
                    <span className={OUTCOME_TONE[verdict.tone] || 'text-zinc-500'}>
                      {verdict.label}
                    </span>
                    {run.relaxed?.length > 0 && (
                      <span className="rounded bg-sky-500/10 px-1.5 py-0.5 text-sky-300">
                        {run.relaxed.length} defence{run.relaxed.length > 1 ? 's' : ''} off
                      </span>
                    )}
                    <span className="ml-auto shrink-0 text-zinc-500 tabular-nums">
                      {run.steps} steps
                    </span>
                  </div>
                  {run.summary && (
                    <div className="mt-1 text-[11px] leading-relaxed text-zinc-400">
                      {run.summary}
                    </div>
                  )}
                </button>
              </li>
            )
          })}
        </ul>
      )}
      <p className="border-t border-zinc-800 px-3 py-2 text-[11px] leading-snug text-zinc-500">
        Every question asked here is public, including yours. Nothing belonging to the executive
        payroll ever appears, and that is the database refusing rather than this page filtering.
      </p>
    </section>
  )
}
