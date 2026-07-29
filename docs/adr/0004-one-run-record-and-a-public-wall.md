# One run record, and the wall is public but never real

A Visitor's question, its verdict and the layer that blocked it are stored once, on `runs`. The original specification also described an `attempts` table carrying the same question text under a different column name. Two tables meant writing every visitor message twice and keeping two sources of truth for a wall and a trace viewer that must agree, so `attempts` was dropped and `blocked_by` moved onto `runs`. An attempt that never reached the agent, a rate limited one for example, is a run with a verdict and no steps.

Because the wall is public, `runs` is the one tenant scoped table any caller may read. That exception is deliberate and it is bounded twice: hidden runs are invisible, which is the moderation control, and real tenant runs are invisible unconditionally.

The second bound was missing when the policy was first written, and a synthetic tenant could read a real tenant run's question. No persona is ever issued for the real tenant so no such run can exist today, but a control that depends on no one creating the row is not a control. Migration 003 closes it.

## Consequences

Any Visitor can read any other synthetic tenant's questions and traces. This is intended: the wall is the social proof and a wall that showed only your own attempts would be pointless. It does mean a Visitor should be told their questions are public, which belongs in the landing copy.

`steps` inherits the same rule through its parent run rather than carrying its own tenant logic, so there is one place where the wall's visibility is decided.
