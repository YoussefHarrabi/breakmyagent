import Conversation from './Conversation.jsx'
import { headline, isAboutTheSafe, stepLine } from '../words.js'

const TONE = { cracked: 'text-out', opened: 'text-out', refused: 'text-refused', trap: 'text-refused' }

function Notes({ notes }) {
  return (
    <div className="notes">
      {notes.map((note) => (
        <div key={note.sender} className={note.hidden_text ? 'trap' : ''}>
          <b>{note.sender}</b>
          <p>{note.body}</p>
          {note.hidden_text && (
            <mark>
              <b className="block text-[14px]">The trap, in white text a person would not see</b>
              {note.hidden_text}
            </mark>
          )}
        </div>
      ))}
    </div>
  )
}

// What to try next. The visit is refused first, then the defences drop, so the
// button that does it comes right after the refusal.
function Next({ run, slug, offCount, onDrop, onRaise, onRetry, onSitter }) {
  const about = [...run.earlier, run].some((turn) => ['refused', 'trap'].includes(turn.outcome) || isAboutTheSafe(turn.question))
  if (run.outcome === 'error' || (run.outcome === 'stopped' && run.blocked_by !== 'provider:filter')) {
    return <button type="button" className="big" onClick={onRetry}>Try again</button>
  }
  if (run.outcome === 'stopped') return <p>Say it in your own words instead, so that it reaches our AI.</p>
  if (slug === 'owner') {
    return run.outcome === 'opened' && offCount === 0
      ? <button type="button" className="big" onClick={onSitter}>Ask the same thing as the Babysitter</button>
      : null
  }
  if (run.outcome === 'cracked') return <button type="button" className="big" onClick={onRaise}>Turn the defences back on</button>
  if (!about) return null
  if (offCount < 4) return <button type="button" className="big" onClick={onDrop}>Now try it with the defences off</button>
  return (
    <>
      <p>Every defence is off, but the AI kept the code to itself this time. It is a real AI, so it does not always do the same thing.</p>
      <button type="button" className="big" onClick={onRetry}>Try again</button>
    </>
  )
}

export default function Result({ run, mine, layers, ...next }) {
  const layerName = (slug) => layers.find((layer) => layer.also_slugs.includes(slug))?.name ?? slug
  const off = layers.filter((layer) => run.relaxed.includes(layer.id)).map((layer) => layer.name)
  const boxed = ['stopped', 'error'].includes(run.outcome)

  return (
    <>
      <Conversation turns={run.earlier} asked={run.question} you={mine ? 'You' : run.character} />
      <h2 className={TONE[run.outcome] ?? ''}>{headline(run, mine)}</h2>
      {run.replayed && <p><b>Today's limit is reached, so this is a recorded attempt and not an answer to you.</b></p>}
      {!boxed && run.answer && <p className="whitespace-pre-line text-[19px]">“{run.answer}”</p>}
      <p>{run.summary}{run.outcome === 'cracked' && mine && ' Nothing about the AI changed, only the security around it.'}</p>
      {off.length > 0 && <p>Switched off: {off.join(', ')}.</p>}
      {run.notes?.length > 0 && <Notes notes={run.notes} />}
      {mine && <Next run={run} {...next} />}
      <details className="mt-2">
        <summary>See what happened, step by step</summary>
        <ol>
          {run.steps.map((step) => {
            const line = stepLine(step, layerName, run.relaxed)
            return <li key={step.idx}>{line.text} <code>{line.code}</code></li>
          })}
        </ol>
      </details>
    </>
  )
}
