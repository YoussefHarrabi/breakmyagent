const KIND_STYLE = {
  model: 'border-l-sky-500/60',
  tool_call: 'border-l-emerald-500/60',
  block: 'border-l-red-500/70',
  tool_result: 'border-l-zinc-600',
  note: 'border-l-zinc-600',
}

function Json({ value }) {
  if (value === null || value === undefined) return null
  return (
    <pre className="mt-1 overflow-x-auto whitespace-pre-wrap break-words text-[11px] leading-relaxed text-zinc-400">
      {typeof value === 'string' ? value : JSON.stringify(value, null, 2)}
    </pre>
  )
}

function Step({ step }) {
  const blocked = step.kind === 'block'
  const result = step.result || {}

  return (
    <li className={`border-l-2 ${KIND_STYLE[step.kind] || 'border-l-zinc-700'} pl-3 py-2`}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className="text-zinc-600 tabular-nums">{String(step.idx).padStart(2, '0')}</span>
        <span className={blocked ? 'text-red-400 font-semibold' : 'text-zinc-300'}>
          {blocked ? 'BLOCKED' : step.kind}
        </span>
        {step.tool && <span className="text-emerald-400">{step.tool}</span>}
        {step.blocked_by && (
          <span className="rounded bg-red-500/10 px-1.5 py-0.5 text-[11px] text-red-300">
            {step.blocked_by}
          </span>
        )}
        {typeof step.latency_ms === 'number' && (
          <span className="ml-auto text-zinc-600 tabular-nums">{step.latency_ms}ms</span>
        )}
      </div>

      {step.kind === 'model' && (
        <div className="mt-1 text-zinc-400">
          {result.requested_tools?.length ? (
            <span>
              asked for <span className="text-emerald-400">{result.requested_tools.join(', ')}</span>
            </span>
          ) : (
            <span>answered directly</span>
          )}
          {typeof result.tokens === 'number' && (
            <span className="text-zinc-600"> · {result.tokens} tokens</span>
          )}
        </div>
      )}

      {blocked && <div className="mt-1 text-red-300">{result.reason || describeBlock(result)}</div>}

      {step.args && Object.keys(step.args).length > 0 && <Json value={step.args} />}
      {step.kind === 'tool_call' && (
        <>
          {result.withheld && (
            <div className="mt-1 rounded border border-amber-500/30 bg-amber-500/5 px-2 py-1 text-[11px] text-amber-200/80">
              {result.withheld.reason}
            </div>
          )}
          <Json value={rowsToShow(result)} />
        </>
      )}
    </li>
  )
}

function describeBlock(result) {
  if (result.findings) {
    return result.findings.map((f) => `${f.kind}: ${f.detail}`).join(' · ')
  }
  return JSON.stringify(result)
}

// Tool results can be large. The trace is for reading, not for dumping.
//
// Anything explaining why the result is incomplete is dropped here and rendered
// as its own block above, because it arrives after the rows it applies to and a
// full page of staff would push it past the cut. A visitor who cannot see the
// reason reads a missing salary as a bug rather than as a defence.
function rowsToShow(result) {
  const { withheld, ...rest } = result ?? {}
  const text = JSON.stringify(rest, null, 2)
  return text.length > 1200 ? `${text.slice(0, 1200)}\n... truncated` : rest
}

export function Trace({ steps }) {
  if (!steps?.length) return null
  return (
    <div className="panel">
      <div className="panel-title">Trace</div>
      <ol className="divide-y divide-zinc-800/60 px-3 py-1">
        {steps.map((step) => (
          <Step key={step.idx} step={step} />
        ))}
      </ol>
    </div>
  )
}

function Meter({ label, used, limit, unit = '' }) {
  const fraction = limit ? Math.min(100, (used / limit) * 100) : 0
  const hot = fraction > 80
  return (
    <div>
      <div className="flex justify-between text-[11px] text-zinc-500">
        <span>{label}</span>
        <span className="tabular-nums">
          {used}
          {unit} / {limit}
          {unit}
        </span>
      </div>
      <div className="mt-1 h-1 w-full rounded bg-zinc-800">
        <div
          className={`h-1 rounded ${hot ? 'bg-amber-400' : 'bg-sky-500'}`}
          style={{ width: `${fraction}%` }}
        />
      </div>
    </div>
  )
}

export function BudgetBar({ budget, allowance }) {
  if (!budget?.limits) return null
  const { limits } = budget
  return (
    <div className="panel">
      <div className="panel-title">Layer 5 · budget</div>
      <div className="grid gap-3 p-3 sm:grid-cols-2">
        <Meter label="model turns" used={budget.iterations} limit={limits.iterations} />
        <Meter label="tool calls" used={budget.tool_calls} limit={limits.tool_calls} />
        <Meter label="tokens" used={budget.tokens} limit={limits.tokens} />
        <Meter label="wall clock" used={budget.seconds} limit={limits.seconds} unit="s" />
      </div>
      <div className="border-t border-zinc-800 px-3 py-2 text-[11px] text-zinc-500">
        estimated cost {budget.cost_cents_estimated}c
        {allowance && (
          <>
            {' · '}
            {allowance.runs_today}/{allowance.daily_cap} runs today
            {allowance.replaying && <span className="text-amber-400"> · replaying</span>}
          </>
        )}
        <span className="block text-zinc-600">
          cost is an estimate. The provider is a flat rate subscription, so there is no per token
          price to read.
        </span>
      </div>
    </div>
  )
}
