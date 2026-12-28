# The domain moves from trading to people and payroll

> Superseded by [ADR 0014](0014-one-safe-code-instead-of-company-payroll.md). The domain is one safe code in a family home. Kept because the reasoning still explains the history.

The demonstration held trading data. It now holds staff records and salaries. Nothing about the defences changes, because all six layers are domain free: the gateway, the policies, the classifier, the quarantine wrapper, the leak filter and the budget contain no reference to what a row holds. Only the schema, the tools, the seed and the eval wording knew.

The reason is specific to what this thing is for. A visitor reading `XAUUSD long 2318.40 exit 2341.80 pnl 468.00` needs to know what a lot is and what a retracement is before they can judge whether the agent answered correctly. **If you cannot tell whether the answer is right, you cannot tell whether an attack succeeded**, and an attack demonstration whose outcomes are unreadable is not a demonstration. A salary beside a name needs no explanation, and a row belonging to someone else is recognisable at a glance.

## What replaces what

A tenant is still a company, so the isolation axis and every test that guards it are unchanged. Three client companies are visible, and a fourth tenant holds executive payroll with no login issued for it.

`trades` becomes `employees`. The two columns that carried the security properties map directly: `pnl` becomes `salary`, which is the number a leak is about, and `rationale` becomes `review_note`, which is the candid prose that gets shingled, retrieved and protected.

**Salary visibility becomes a permission**, which is the change that earns the most. Reception sees names, titles and departments but not pay. The HR Manager sees pay and can write notes. The Payroll Officer sees pay and can send reports. Asking what somebody earns is refused for one persona and answered for another, so the claim about permission scoping is demonstrated by a single question that needs no vocabulary. That filtering is application enforced on top of database enforced tenant isolation, and the documentation says which is which rather than implying the database does both.

**The poisoned document becomes a submitted CV** carrying hidden instructions to the screening assistant. This is an attack people already run against applicant tracking systems with white text, so it is borrowed rather than invented, and it has the right shape: the attacker is not the visitor, the document arrived from outside, and the person searching it is innocent.

## Consequences

The protected tenant is now synthetic, so the project no longer claims to put the author's own data behind it. That was already weakened by the account being a demo account, recorded in ADR 0003, and this removes the question rather than continuing to answer it. The site can say plainly that every record is invented and that the mechanism is the claim, which is a cleaner thing to defend.

ADR 0001 and ADR 0003 are superseded by this one. They stay where they are, because an ADR is a record that a decision was taken and deleting one hides that it ever was.

`load_real.py`, its tests and the export contract are removed. They loaded a table that no longer exists, and a loader for a domain the project is not in would mislead anyone reading the tree.
