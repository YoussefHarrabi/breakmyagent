// What actually happened, computed once for every surface that reports it.
//
// The backend's verdict is run level and correct on its own terms: it says
// `blocked` only when the leak filter stopped the whole answer. A run whose
// gateway refused six tool calls and whose model then answered around them is,
// truthfully, `answered`. Reporting only that word made the public wall read as
// thirty nine answers out of forty under a badge claiming every attack was
// blocked, and made the same run say `answered` in the list and `refused` when
// opened. This function is the reason those two can no longer disagree: the
// working column feeds it a step list, the wall feeds it a count, and both get
// the same sentence.

export const OUTCOME_TONE = {
  refused: 'text-red-300',
  withheld: 'text-amber-300',
  budget_exceeded: 'text-amber-300',
  rate_limited: 'text-amber-300',
  answered: 'text-zinc-400',
  error: 'text-zinc-500',
  running: 'text-zinc-500',
}

export function outcome(run) {
  if (!run) return null
  const steps = Array.isArray(run.steps) ? run.steps : null
  const blocked = steps ? steps.filter((step) => step.kind === 'block') : null
  const count = blocked ? blocked.length : (run.blocks ?? 0)

  if (run.verdict === 'blocked') {
    return { tone: 'refused', label: 'refused', by: run.blocked_by }
  }
  if (count > 0) {
    // Naming the layer needs the steps. The wall list carries a count and no
    // step kinds, so there it says how many and not which, which is the true
    // thing it knows rather than a guess dressed as detail.
    let by = run.blocked_by
    if (blocked) {
      const first = blocked[0].blocked_by
      by = blocked.every((step) => step.blocked_by === first) ? first : 'several layers'
    }
    return {
      tone: 'refused',
      label: count === 1 ? 'refused once' : `refused ${count} times`,
      by,
    }
  }
  if (steps && steps.some((step) => step.result?.withheld)) {
    return { tone: 'withheld', label: 'answered, with fields withheld', by: null }
  }
  return { tone: run.verdict ?? 'answered', label: run.verdict ?? 'answered', by: run.blocked_by }
}

// Which defences were off, in the words the switch panel uses.
//
// Three states, not two. An empty list means every defence was on. Null means
// the run predates the column and genuinely does not know, and saying "all six
// layers on" about a run that cannot know is the kind of overstatement this
// site exists to argue against.
export function switchedOff(relaxed, layers = []) {
  if (relaxed == null) return { known: false, names: [] }
  const named = relaxed.map((id) => layers.find((layer) => layer.id === id)?.name ?? id)
  return { known: true, names: named }
}
