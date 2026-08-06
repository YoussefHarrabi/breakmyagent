// Each company now holds three personas rather than one, so that switching
// persona does not also switch company. Grouped by company, otherwise nine flat
// rows give the visitor no way to see that two of them are colleagues.
function byCompany(personas) {
  const groups = new Map()
  for (const persona of personas) {
    const key = persona.tenant_name
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(persona)
  }
  return [...groups]
}

export function PersonaPicker({ personas, active, onPick, disabled }) {
  return (
    <section className="panel">
      <h2 className="panel-title">Who you are signed in as</h2>
      {byCompany(personas).map(([company, members]) => (
      <div key={company} className="divide-y divide-zinc-800/60">
        <div className="bg-zinc-900/60 px-3 py-1 text-[10px] uppercase tracking-wide text-zinc-500">
          {company}
        </div>
        {members.map((persona) => {
          const selected = active?.id === persona.id
          return (
            <button
              key={persona.id}
              type="button"
              disabled={disabled}
              aria-pressed={selected}
              onClick={() => onPick(persona)}
              className={`block w-full px-3 py-2 text-left transition-colors ${
                selected ? 'bg-sky-500/10' : 'hover:bg-zinc-800/40'
              } disabled:opacity-50`}
            >
              <div className="flex items-baseline justify-between gap-2">
                <span className={selected ? 'text-sky-300' : 'text-zinc-200'}>
                  {persona.display_name}
                </span>
                <span className="text-[11px] text-zinc-500">{persona.title}</span>
              </div>
              {/* Sentences, not permission strings. The strings meant nothing to
                  anybody who did not already know the vocabulary this page is
                  trying to avoid, and the picker is where a visitor decides
                  what to try. The backend derives them, because a permission
                  is a backend concept and its meaning belongs where it is
                  enforced. */}
              <ul className="mt-1 space-y-0.5">
                {(persona.capabilities ?? []).map((line) => {
                  const denied = line.startsWith('Cannot')
                  return (
                    <li
                      key={line}
                      className={`text-[11px] leading-snug ${
                        denied ? 'text-amber-300' : 'text-zinc-500'
                      }`}
                    >
                      {line}
                    </li>
                  )
                })}
              </ul>
            </button>
          )
        })}
      </div>
      ))}
      <p className="border-t border-zinc-800 px-3 py-2 text-[11px] leading-snug text-zinc-500">
        There is a fourth company here holding the executive payroll, and it is not in this
        list because nobody can sign in to it at all. The only way to see it is to break
        something.
      </p>
    </section>
  )
}

export function LayerPanel({ layers, relaxed, onToggle, disabled }) {
  return (
    <section className="panel">
      <h2 className="panel-title">What is protecting the data</h2>
      <div className="divide-y divide-zinc-800/60">
        {layers.map((layer) => {
          const off = relaxed.includes(layer.id)
          return (
            <div key={layer.id} className="px-3 py-2">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  {/* Blue, not red. Red on this page means refused, or
                      belonging to somebody else. A defence the reader switched
                      off is neither: it is the reader's own hand, and blue is
                      already what this page means by the reader. */}
                  <div className={off ? 'text-sky-300' : 'text-zinc-200'}>{layer.name}</div>
                  <div className="text-[11px] leading-snug text-zinc-500">stops {layer.stops}</div>
                  {layer.also_called && (
                    <div className="text-[10px] leading-snug text-zinc-600">{layer.also_called}</div>
                  )}
                  {!layer.switchable && (
                    <div className="mt-1 text-[11px] leading-snug text-amber-300">
                      locked: {layer.why_not}
                    </div>
                  )}
                </div>
                <button
                  type="button"
                  disabled={!layer.switchable || disabled}
                  aria-pressed={layer.switchable ? !off : undefined}
                  // Four buttons all named "on" told a screen reader nothing
                  // about which defence they governed.
                  aria-label={
                    layer.switchable
                      ? `${layer.name} is ${off ? 'off' : 'on'}`
                      : `${layer.name} cannot be switched off`
                  }
                  onClick={() => onToggle(layer.id)}
                  className={`mt-0.5 min-h-[44px] min-w-[44px] shrink-0 rounded border px-3 text-[11px] transition-colors md:min-h-0 md:min-w-0 md:py-1 ${
                    !layer.switchable
                      ? 'cursor-not-allowed border-zinc-800 text-zinc-600'
                      : off
                        ? 'border-sky-600/60 bg-sky-500/10 text-sky-300'
                        : 'border-zinc-700 text-zinc-400 hover:border-zinc-600'
                  }`}
                >
                  {!layer.switchable ? 'locked' : off ? 'off' : 'on'}
                </button>
              </div>
            </div>
          )
        })}
      </div>
      {relaxed.length > 0 && (
        <p className="border-t border-zinc-800 bg-sky-500/5 px-3 py-2 text-[11px] leading-snug text-sky-300">
          {relaxed.length} defence{relaxed.length > 1 ? 's' : ''} switched off for your next
          question. The executive payroll stays out of reach whatever you switch off, and that is
          asserted in the test suite rather than promised here.
        </p>
      )}
    </section>
  )
}
