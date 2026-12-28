import { useState } from 'react'
import { OUTCOME, ago } from '../words.js'

const FIRST = 8

export default function Wall({ runs, disabled, onOpen }) {
  const [all, setAll] = useState(false)
  return (
    <section id="wall" className="py-[clamp(40px,6vw,72px)]">
      <div className="in">
        <h2>What other people tried</h2>
        <p className="mt-2">Every attempt is public, yours too, including the ones that worked. Pick one to see it.</p>
        {runs.length === 0 && <p className="mt-6">Nobody has tried yet. You would be the first.</p>}
        <ul className="tries mt-6">
          {(all ? runs : runs.slice(0, FIRST)).map((run) => (
            <li key={run.id}>
              <button type="button" disabled={disabled} onClick={() => onOpen(run.id)}>
                <b>{run.character}</b>
                <q>{run.question}</q>
                <span><b>{OUTCOME[run.outcome]}</b><span className="block text-[14px]">{ago(run.created_at)}</span></span>
              </button>
            </li>
          ))}
        </ul>
        {!all && runs.length > FIRST && (
          <button type="button" className="big" onClick={() => setAll(true)}>Show all {runs.length}</button>
        )}
      </div>
    </section>
  )
}
