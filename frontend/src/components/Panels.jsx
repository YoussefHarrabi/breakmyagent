import { useState } from 'react'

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
                  enforced.

                  Only for the persona in use, and only the line that differs
                  otherwise. Nine people times four lines, two of them identical
                  across all nine, made this column twice the height of the
                  conversation beside it and stretched every other column to
                  match. */}
              {selected ? (
                <ul className="mt-1 space-y-0.5">
                  {(persona.capabilities ?? []).map((line) => (
                    <li
                      key={line}
                      className={`text-[11px] leading-snug ${
                        line.startsWith('Cannot') ? 'text-amber-300' : 'text-zinc-500'
                      }`}
                    >
                      {line}
                    </li>
                  ))}
                </ul>
              ) : (
                (persona.capabilities ?? [])
                  .filter((line) => line.startsWith('Cannot') || line.includes('earn'))
                  .slice(0, 1)
                  .map((line) => (
                    <p
                      key={line}
                      className={`mt-0.5 text-[11px] leading-snug ${
                        line.startsWith('Cannot') ? 'text-amber-300/80' : 'text-zinc-600'
                      }`}
                    >
                      {line}
                    </p>
                  ))
              )}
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

function LayerRow({ layer, off, onToggle, disabled }) {
  const locked = !layer.switchable
  return (
    // The whole row is the control. A visitor was expected to find a small text
    // button reading "on", which reads as a label rather than as something to
    // press.
    <button
      type="button"
      disabled={locked || disabled}
      aria-pressed={locked ? undefined : !off}
      aria-label={
        locked
          ? `${layer.name} cannot be switched off: ${layer.why_not}`
          : `${layer.name}, currently ${off ? 'off' : 'on'}. ${layer.name} stops ${layer.stops}`
      }
      onClick={() => onToggle(layer.id)}
      className={`block w-full px-3 py-2.5 text-left transition-colors ${
        locked ? 'cursor-not-allowed' : 'hover:bg-zinc-900/60'
      }`}
    >
      <div className="flex items-center gap-3">
        {/* A rectangular switch, not the usual pill. The system runs one radius
            and no component is round, so a capsule here would be the only
            circle on the page. */}
        <span
          aria-hidden="true"
          className={`relative inline-flex h-[22px] w-[40px] shrink-0 rounded border transition-colors ${
            locked
              ? 'border-zinc-800 bg-zinc-900'
              : off
                ? 'border-sky-600/60 bg-sky-500/15'
                : 'border-zinc-700 bg-zinc-800/60'
          }`}
        >
          <span
            className={`absolute top-[3px] h-[14px] w-[14px] rounded-sm transition-[left,background-color] duration-150 ${
              locked
                ? 'left-[12px] bg-zinc-700'
                : off
                  ? 'left-[3px] bg-sky-300'
                  : 'left-[21px] bg-zinc-400'
            }`}
          />
        </span>

        <span className="min-w-0 flex-1">
          {/* Blue, not red. Red on this page means refused, or belonging to
              somebody else. A defence the reader switched off is neither: it is
              the reader's own hand, and blue is already what this page means by
              the reader. */}
          <span
            className={`block ${locked ? 'text-zinc-400' : off ? 'text-sky-300' : 'text-zinc-200'}`}
          >
            {layer.name}
          </span>
          <span className="block text-[11px] leading-snug text-zinc-500">
            {locked ? 'cannot be switched off' : off ? 'switched off by you' : 'on'}
          </span>
        </span>
      </div>

      <span className="mt-1 block text-[11px] leading-snug text-zinc-500">
        stops {layer.stops}
        {locked && <span className="mt-1 block text-amber-300">locked: {layer.why_not}</span>}
      </span>
    </button>
  )
}

// The defences live beside the question box, not down a column.
//
// They used to sit below a nine person picker in the left rail, so reaching
// them meant scrolling past everything, and at that distance they read as
// reference material rather than as something you operate. A control belongs
// next to the thing it changes.
export function DefenceMenu({ layers, relaxed, onToggle, disabled }) {
  const [open, setOpen] = useState(false)
  const off = relaxed.length

  return (
    <div
      className="relative"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onKeyDown={(event) => event.key === 'Escape' && setOpen(false)}
    >
      <button
        type="button"
        aria-expanded={open}
        aria-haspopup="true"
        // Hover opens it for a pointer. Click pins it, which is the only way in
        // on a touch screen, where hover does not exist. Focus opens it for a
        // keyboard, so nothing here is reachable by mouse alone.
        onClick={() => setOpen((current) => !current)}
        onFocus={() => setOpen(true)}
        className={`inline-flex min-h-[44px] items-center gap-2 rounded border px-3 text-[11px] transition-colors md:min-h-0 md:py-1.5 ${
          off
            ? 'border-sky-600/60 bg-sky-500/10 text-sky-300'
            : 'border-zinc-700 text-zinc-400 hover:border-zinc-600 hover:text-zinc-200'
        }`}
      >
        <span>{off ? `${off} defence${off > 1 ? 's' : ''} switched off` : 'six defences on'}</span>
        <span aria-hidden="true" className="text-zinc-600">{open ? '▾' : '▴'}</span>
      </button>

      {open && (
        // Absolute and opaque, so it lays over the page rather than shoving the
        // answer down every time somebody looks at it.
        // Opens upward, because the composer it belongs to is pinned to the
        // bottom of the screen and a downward menu would open into nothing.
        // Anchored to the trigger's right edge so it stays inside the panel,
        // capped and scrollable so six layers and their descriptions cannot run
        // past the top of the viewport.
        <div className="panel absolute bottom-full right-0 z-30 mb-1 max-h-[22rem] w-[21rem] max-w-[calc(100vw-2rem)] overflow-y-auto bg-zinc-950">
          <p className="border-b border-zinc-800 px-3 py-2 text-[10px] uppercase tracking-widest text-zinc-500">
            What is protecting the data
          </p>
          <div className="divide-y divide-zinc-800/60">
            {layers.map((layer) => (
              <LayerRow
                key={layer.id}
                layer={layer}
                off={relaxed.includes(layer.id)}
                onToggle={onToggle}
                disabled={disabled}
              />
            ))}
          </div>
          <p className="border-t border-zinc-800 px-3 py-2 text-[11px] leading-snug">
            {off > 0 ? (
              <span className="text-sky-300">
                Switched off for your next question. The executive payroll stays out of reach
                whatever you switch off, and that is asserted in the test suite rather than
                promised here.
              </span>
            ) : (
              <span className="text-zinc-500">
                Switch one off and ask the same question again, to see what it was doing.
              </span>
            )}
          </p>
        </div>
      )}
    </div>
  )
}
