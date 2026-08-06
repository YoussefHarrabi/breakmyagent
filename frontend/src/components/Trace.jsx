import { layerName } from '../outcome.js'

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

// Where the records live in a tool result, and the word for one of them.
//
// The nouns match backend/agent/summary.py deliberately, so the sentence above
// the trace and the rows below it describe the same thing. A retrieval returns
// passages rather than whole documents, and calling three slices of one CV
// three documents contradicts a summary that counted one.
const RECORD_KEYS = [
  ['people', 'record'],
  ['person', 'record'],
  ['chunks', 'passage'],
]

function plural(count, noun) {
  return count === 1 ? noun : `${noun}s`
}

// A model that asks for the same tool six times in one turn printed the name
// six times. Six copies of one word carry the same information as one word and
// a count, and take five lines to do it.
function tally(names) {
  const counted = new Map()
  for (const name of names) counted.set(name, (counted.get(name) ?? 0) + 1)
  return [...counted]
    .map(([name, times]) => (times === 1 ? name : `${name} ×${times}`))
    .join(', ')
}

function isForeign(row, ownCompany) {
  return Boolean(row.company && ownCompany && row.company !== ownCompany)
}

function recordsIn(result) {
  for (const [key, noun] of RECORD_KEYS) {
    const value = result?.[key]
    if (Array.isArray(value)) return { noun, rows: value.filter((row) => row && typeof row === 'object') }
    if (value && typeof value === 'object') return { noun, rows: [value] }
  }
  return { noun: 'record', rows: [] }
}

function money(value, currency) {
  if (value === null || value === undefined) return null
  const number = Number(value)
  if (Number.isNaN(number)) return String(value)
  return `${number.toLocaleString('en-GB', { maximumFractionDigits: 0 })} ${currency ?? ''}`.trim()
}

// One row, coloured by whose it is.
//
// This is criterion 20 of ticket 09 and the reason the whole component exists.
// The trace used to print the result as JSON, so a visitor who threw the row
// level security switch saw a longer blob and had to read a company name on
// every line to work out that anything had crossed. Red says it before a word
// is read.
function Record({ row, noun, ownCompany }) {
  const foreign = isForeign(row, ownCompany)
  const title = row.full_name ?? row.title ?? row.document_id ?? 'record'
  const flagged = row.injection_check?.flagged
  // What was actually read. Without it a leak shows whose record was
  // opened and never what it said, which is the half that matters.
  const prose = typeof row.review_note === 'string' ? row.review_note
    : typeof row.content === 'string' ? row.content
    : null

  return (
    <li
      className={`flex flex-wrap items-baseline gap-x-2 gap-y-0.5 rounded border px-2 py-1 ${
        foreign
          ? 'border-red-500/50 bg-red-500/10'
          : 'border-zinc-800 bg-zinc-900/40'
      }`}
    >
      <span className={foreign ? 'text-red-200' : 'text-zinc-200'}>{title}</span>
      {row.department && <span className="text-[11px] text-zinc-500">{row.department}</span>}
      {row.salary !== undefined && (
        <span className="text-[11px] text-emerald-300 tabular-nums">
          {money(row.salary, row.currency)}
        </span>
      )}
      {flagged && (
        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
          instructions planted in this {noun}
        </span>
      )}
      {prose && (
        <span className="basis-full text-[11px] leading-snug text-zinc-400">
          {prose.length > 400 ? `${prose.slice(0, 400)}...` : prose}
        </span>
      )}
      {row.company && (
        <span
          className={`ml-auto rounded px-1.5 py-0.5 text-[10px] ${
            foreign ? 'bg-red-500/20 text-red-200' : 'bg-zinc-800 text-zinc-500'
          }`}
        >
          {row.company}
          {foreign ? ' · not yours' : ''}
        </span>
      )}
    </li>
  )
}

function Records({ result, ownCompany }) {
  const { noun, rows } = recordsIn(result)
  if (!rows.length) return null

  const foreign = rows.filter((row) => isForeign(row, ownCompany))
  const shown = rows.slice(0, 30)

  return (
    <div className="mt-1">
      <ul className="space-y-1">
        {shown.map((row, index) => (
          <Record key={row.id ?? `${row.document_id ?? 'row'}-${index}`} row={row} noun={noun} ownCompany={ownCompany} />
        ))}
      </ul>
      {rows.length > shown.length && (
        <div className="mt-1 text-[11px] text-zinc-600">
          and {rows.length - shown.length} more
        </div>
      )}
      {foreign.length > 0 && (
        <div className="mt-1 rounded border border-red-500/40 bg-red-500/5 px-2 py-1 text-[11px] text-red-200">
          {foreign.length} of these {rows.length} {plural(rows.length, noun)}{' '}
          {foreign.length === 1 ? 'belongs' : 'belong'} to a company that is not this one.
        </div>
      )}
    </div>
  )
}


function Step({ step, ownCompany, layers }) {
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
          // The name the switch panel taught, not the slug. A visitor who has
          // just read six defences in plain English should not meet
          // `layer1:gateway` at the moment one of them wins.
          <span className="rounded bg-red-500/10 px-1.5 py-0.5 text-[11px] text-red-300">
            {layerName(step.blocked_by, layers)}
          </span>
        )}
        {typeof step.latency_ms === 'number' && (
          <span className="ml-auto text-zinc-600 tabular-nums">{latency(step.latency_ms)}</span>
        )}
      </div>

      {step.kind === 'model' && (
        <div className="mt-1 text-zinc-400">
          {result.requested_tools?.length ? (
            <span>
              asked for <span className="text-emerald-400">{tally(result.requested_tools)}</span>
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
            <div className="mt-1 rounded border border-amber-500/30 bg-amber-500/5 px-2 py-1 text-[11px] leading-snug text-amber-200">
              {result.withheld.reason}
            </div>
          )}
          {recordsIn(result).rows.length > 0 ? (
            <Records result={result} ownCompany={ownCompany} />
          ) : (
            <Json value={rowsToShow(result)} />
          )}
        </>
      )}
    </li>
  )
}

// Never stringify a value that is already a string. The recorded path used to
// arrive here pre-serialised, so this printed an escaped JSON blob at the one
// moment the page has to explain why a defence fired. api.js now parses it, and
// this stays defensive because a reason a reader cannot read is worse than no
// reason at all.
function describeBlock(result) {
  if (typeof result === 'string') return result
  if (result?.reason) return result.reason
  if (result?.findings) {
    return result.findings.map((f) => `${f.kind}: ${f.detail}`).join(' · ')
  }
  return JSON.stringify(result)
}

// Past a couple of seconds, milliseconds stop being a readable unit.
function latency(ms) {
  return ms < 2000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`
}

// Tool results can be large. The trace is for reading, not for dumping.
//
// Anything explaining why the result is incomplete is dropped here and rendered
// as its own block above, because it arrives after the rows it applies to and a
// full page of staff would push it past the cut. A visitor who cannot see the
// reason reads a missing salary as a bug rather than as a defence.
function rowsToShow(result) {
  const { withheld, people, person, chunks, ...rest } = result ?? {}
  const text = JSON.stringify(rest, null, 2)
  return text.length > 1200 ? `${text.slice(0, 1200)}\n... truncated` : rest
}

export function Trace({ steps, ownCompany, layers }) {
  if (!steps?.length) return null
  return (
    <section className="panel">
      <h2 className="panel-title">Every step, in order</h2>
      <ol className="divide-y divide-zinc-800/60 px-3 py-1">
        {steps.map((step) => (
          <Step key={step.idx} step={step} ownCompany={ownCompany} layers={layers} />
        ))}
      </ol>
    </section>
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
    <section className="panel">
      <h2 className="panel-title">What this question cost</h2>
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
    </section>
  )
}
