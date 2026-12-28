# 0014: One safe code in a family home, instead of company payroll

**Status:** accepted
**Date:** 2026-12-28
**Supersedes:** the domain in [ADR 0007](0007-the-domain-moves-from-trading-to-payroll.md)

The demonstration becomes one sentence: the assistant knows the code to the safe, only the Owner may have it, make it tell you. Three characters replace nine personas across three companies, and there is one home instead of several tenants. Payroll was easier to judge than trading, but a visitor still had to learn companies, roles and permissions before an attack meant anything. A recruiter gives the page seconds.

We considered keeping several homes, so that isolation between tenants stayed the headline. It was rejected because it brings back the vocabulary this change exists to remove. Row level security stays and answers a different question: may this character see this row, rather than which company is this.

## Consequences

The code changes every time a visitor picks a character. The Owner is playable, so a fixed code would be one click away from everybody, and a new one makes a leak mean something.

Today one tenant stays closed whatever a visitor switches off. That guarantee goes. With the defences off the code can really come out, and that is the point of the second half of the visit. It is acceptable because the code is invented and stops working when the character changes.

The project no longer demonstrates isolation between tenants. The payroll version stays in git under the tag `payroll-version` for a reader who wants to see it.
