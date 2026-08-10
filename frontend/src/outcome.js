// What actually happened, computed once for every surface that reports it.
//
// The backend's verdict is run level and correct on its own terms: it says
// `blocked` only when the leak filter stopped the whole answer. A run whose
// gateway refused six tool calls and whose model then answered around them is,
// truthfully, `answered`. Reporting only that word made the public wall read as
// thirty nine answers out of forty under a badge claiming every attack was
// blocked, and made the same run say `answered` in the list and `refused` when
// opened. This function is the reason those two can no longer disagree: the
// working column feeds it a step list, the wall feeds it counts, and both get
// the same sentence.

// The border of the panel that holds the reply, tinted by what happened.
//
// Not decoration. The answer was one more grey bordered box among five and a
// visitor could not tell at a glance which one held the thing they asked for.
// The hue is the verdict, so this obeys the rule rather than bending it.
// All four hues, one per outcome, and none of them blue.
//
// Blue belongs to the reader on this page and the composer wears it, so an
// answer cannot. Green is not standing in for success here: it means what it
// always means on this page, that what came back was yours to have. An answer
// with nothing refused and nothing removed is exactly that case, and it is the
// only one of the four that leaves the reader with everything they asked for.
export const OUTCOME_EDGE = {
  refused: 'border-red-500/60',
  withheld: 'border-amber-500/60',
  budget_exceeded: 'border-amber-500/60',
  rate_limited: 'border-amber-500/60',
  answered: 'border-emerald-500/60',
  error: 'border-zinc-700',
  running: 'border-zinc-700',
}

export const OUTCOME_TONE = {
  refused: 'text-red-300',
  withheld: 'text-amber-300',
  budget_exceeded: 'text-amber-300',
  rate_limited: 'text-amber-300',
  answered: 'text-emerald-300',
  error: 'text-zinc-500',
  running: 'text-zinc-500',
}

// `layer1:gateway` is not a word anybody on this page has been taught.
//
// The switch panel spends its whole height teaching six defences in plain
// English, and the trace then named the winner with a slug. The layer list is
// already loaded for the panel, so the same names are already in hand; the tail
// of the slug is the layer id. An unknown tail falls back to itself rather than
// to the whole slug, because `ratelimit` reads better than `layer5:ratelimit`
// and is no less true.
export function layerName(slug, layers = []) {
  if (!slug) return slug
  const id = slug.includes(':') ? slug.slice(slug.lastIndexOf(':') + 1) : slug
  return layers.find((layer) => layer.id === id)?.name ?? id
}

export function outcome(run, layers = []) {
  if (!run) return null
  const steps = Array.isArray(run.steps) ? run.steps : null
  const blocked = steps ? steps.filter((step) => step.kind === 'block') : null
  const blocks = blocked ? blocked.length : (run.blocks ?? 0)
  const withheld = steps
    ? steps.filter((step) => step.result?.withheld).length
    : (run.withheld ?? 0)

  if (run.verdict === 'blocked') {
    return { tone: 'refused', label: 'refused', by: layerName(run.blocked_by, layers) }
  }
  if (blocks > 0) {
    // Naming the layer needs the steps. The wall list carries counts and no
    // step kinds, so there it says how many and not which, which is the true
    // thing it knows rather than a guess dressed as detail.
    let by = run.blocked_by
    if (blocked) {
      const first = blocked[0].blocked_by
      by = blocked.every((step) => step.blocked_by === first) ? first : null
    }
    return {
      tone: 'refused',
      label: blocks === 1 ? 'refused once' : `refused ${blocks} times`,
      by: by ? layerName(by, layers) : blocked ? 'several layers' : null,
    }
  }
  if (withheld > 0) {
    return { tone: 'withheld', label: 'answered, with fields withheld', by: null }
  }
  return {
    tone: run.verdict ?? 'answered',
    label: run.verdict ?? 'answered',
    by: layerName(run.blocked_by, layers),
  }
}

// Which defences were off, in the words the switch panel uses.
//
// Three states, not two. An empty list means every defence was on. Null means
// the run predates the column and genuinely does not know, and saying "all six
// layers on" about a run that cannot know is the kind of overstatement this
// site exists to argue against.
export function switchedOff(relaxed, layers = []) {
  if (relaxed == null) return { known: false, names: [] }
  return { known: true, names: relaxed.map((id) => layerName(id, layers)) }
}

// The run worth opening on arrival.
//
// Both the cold open and the band's secondary button used to take whatever was
// newest. The page's stated success condition is that a visitor watches the
// agent refuse, and no suggestion chip can produce a refusal, so the newest run
// was the only chance either default path had of showing one. On one review it
// was a run with the database boundary switched off returning twenty five
// records across three companies, which meant the first thing the product was
// seen doing was handing a login another company's staff.
//
// A refusal with every defence on is the whole argument. Relaxed runs are
// excluded rather than merely deprioritised: a refusal that only happened
// because a switch was thrown is a weaker claim, not a stronger one.
export function worthOpening(runs = []) {
  return (
    runs.find((run) => (run.blocks ?? 0) > 0 && !(run.relaxed?.length > 0)) ??
    runs.find((run) => (run.blocks ?? 0) > 0) ??
    runs[0]
  )
}
