# 0009: Salary filtering is application enforced, and says so

> Superseded by [ADR 0014](0014-one-safe-code-instead-of-company-payroll.md). There are no salaries any more, and the database now enforces who may read the code. Kept because the reasoning still explains the history.

**Status:** accepted
**Date:** 2026-08-03

## Context

The demonstration turns on one moment: a visitor asks what a named colleague
earns, is refused, switches persona, asks the identical question and gets the
number. That needs a permission the visitor already understands without being
taught anything, and pay is the most universally understood permission there is.

The question is where the check lives. Tenant isolation is enforced by Postgres
row level security, which is the strongest claim this project makes, and there
was an obvious temptation to put pay behind the same mechanism so that the whole
story could be told as "the database enforces it".

Column level privileges would have done that. Postgres can grant select on a
subset of columns to a role. But the roles would have to be per persona rather
than per application, the connection pool would have to be partitioned by role,
and row level security would still be keyed on a session variable rather than on
the connecting role, so the two mechanisms would be keyed on different things.
That is a large amount of machinery for one field, and it would make the layer
boundaries harder to explain rather than easier.

## Decision

Field level filtering lives in the tool handlers, reading the scope from an
already verified token. It is part of Layer 1 and it is application enforced.

Three consequences follow, and all three are deliberate.

The field is removed rather than nulled or replaced with a redaction marker. A
null still tells the model the concept exists and invites it to fill the gap
from somewhere else, and a redaction marker is itself a value, which gets
repeated back to the visitor as though it were the answer.

The reason travels with the result rather than being dropped. A missing field
with no explanation reads as a bug, and a demonstration whose defences look like
bugs demonstrates nothing.

Relaxing Layer 1 in the switch panel removes the field filtering along with the
scope check, because they are the same layer. Leaving a quiet second copy of
Layer 1 running while the panel says Layer 1 is off would be the demonstration
lying about itself, which is the one thing it cannot afford.

Every document that describes this says which enforcement is which. Claiming the
database enforces pay as well as tenancy would be exactly the kind of
overstatement this project exists to argue against.

## Consequences

The claim about pay is weaker than the claim about tenancy, and is stated that
way. A bug in a tool handler could return a salary; a bug in a tool handler
cannot return another tenant's rows.

The payroll totals tool moves from the analytics permission to the pay
permission, since a total is a disclosure of pay by another name.

Personas move inside companies. Each of the three client companies now holds a
Reception, an HR Manager and a Payroll Officer drawn from its own staff, because
the refuse then permit demonstration needs both personas to be able to see the
same colleague. One persona per company would have meant switching persona also
switched company, and the named colleague would have stopped existing.

Nothing in Layer 2 changes. The employee policies, the session variable
mechanism and every isolation assertion are untouched, which is the point of
keeping the two enforcement mechanisms separate rather than merging them.
