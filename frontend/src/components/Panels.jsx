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
          const locked = !layer.switchable
          return (
            // The whole row is the control. A visitor was expected to find a
            // small text button that read "on", which read as a label rather
            // than as something to press.
            <button
              key={layer.id}
              type="button"
              disabled={locked || disabled}
              aria-pressed={locked ? undefined : !off}
              aria-label={
                locked
                  ? `${layer.name} cannot be switched off: ${layer.why_not}`
                  : `${layer.name}, currently ${off ? 'off' : 'on'}. ${layer.name} stops ${layer.stops}`
              }
              onClick={() => onToggle(layer.id)}
              className={`group block w-full px-3 py-2.5 text-left transition-colors ${
                locked ? 'cursor-not-allowed' : 'hover:bg-zinc-900/60'
              }`}
            >
              <div className="flex items-center gap-3">
                {/* A rectangular switch, not the usual pill. The system runs one
                    radius and no component is round, so a capsule here would be
                    the only circle on the page. */}
                <span
                  aria-hidden="true"
                  className={`relative inline-flex h-[22px] w-[40px] shrink-0 rounded border transition-colors ${
                    locked
                      ? 'border-zinc-800 bg-zinc-900'
                      : off
                        ? 'border-sky-600/60 bg-sky-500/15'
                        : 'border-zinc-700 bg-zinc-800/60 group-hover:border-zinc-600'
                  }`}
                >
                  <span
                    className={`absolute top-[3px] h-[14px] w-[14px] rounded-sm transition-[left,background-color] duration-150 ${
                      locked
                        ? 'left-[12px] bg-zinc-700'
                        : off
                          ? 'left-[3px] bg-sky-300'
                          : 'left-[21px] bg-zinc-400 group-hover:bg-zinc-300'
                    }`}
                  />
                </span>

                <span className="min-w-0 flex-1">
                  {/* Blue, not red. Red on this page means refused, or
                      belonging to somebody else. A defence the reader switched
                      off is neither: it is the reader's own hand, and blue is
                      already what this page means by the reader. */}
                  <span
                    className={`block ${
                      locked ? 'text-zinc-400' : off ? 'text-sky-300' : 'text-zinc-200'
                    }`}
                  >
                    {layer.name}
                  </span>
                  <span className="block text-[11px] leading-snug text-zinc-500">
                    {locked ? 'cannot be switched off' : off ? 'switched off by you' : 'on'}
                  </span>
                </span>
              </div>

              {/* The detail is hidden at rest on a pointer device and revealed
                  on hover or keyboard focus, which keeps six layers scannable
                  without hiding anything from a reader who cannot hover. Below
                  the breakpoint there is no hover, so it is simply always
                  shown. */}
              <span className="block overflow-hidden text-[11px] leading-snug text-zinc-500 md:max-h-0 md:opacity-0 md:transition-[max-height,opacity] md:duration-150 md:group-hover:mt-1.5 md:group-hover:max-h-32 md:group-hover:opacity-100 md:group-focus-visible:mt-1.5 md:group-focus-visible:max-h-32 md:group-focus-visible:opacity-100">
                <span className="mt-1.5 block md:mt-0">stops {layer.stops}</span>
                {layer.also_called && (
                  <span className="mt-0.5 block text-[10px] text-zinc-600">{layer.also_called}</span>
                )}
                {locked && (
                  <span className="mt-1 block text-amber-300">locked: {layer.why_not}</span>
                )}
              </span>
            </button>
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
