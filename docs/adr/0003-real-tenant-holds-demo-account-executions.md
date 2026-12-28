# The real tenant holds demo account executions, and the page must say so

> Superseded by [ADR 0014](0014-one-safe-code-instead-of-company-payroll.md). There is no protected tenant any more. Kept because the reasoning still explains the history.

> **Superseded by [ADR 0007](0007-the-domain-moves-from-trading-to-payroll.md), which moved the domain from trading to HR and payroll, and completed by ticket 08, which removed the trading domain from the tree.** No trade of any kind loads into this project now, so the demo account question this ADR settles no longer arises. Its reasoning outlived its subject: the rule it lays down, that the page must name what the data actually is rather than let a reader assume something stronger, is why the copy now says the protected payroll is invented.

The 280 executed trades that load into the Real Tenant were placed on two Exness Trial accounts, `Demo 260911380` and `Demo 472162662`. Confirmed from `backend/profile.json` on the development machine, where both accounts carry the label Demo and Trial server names, and corroborated by the repository, where every server string anywhere in the tree is a Trial server and no live server name appears at all.

This was not known when ADR 0001 was written. It corrects that ADR rather than replacing it.

What is real: every row is an order actually sent to MetaTrader, filled at a real market price, against a real spread, on a real instrument, at a real time, with the model verdict that authorised it recorded before the order existed. The execution history is genuine. The money is not.

## Consequences

The landing copy cannot say "my real trading history" without qualification. It has to name the account type. This project's entire value is that it does not overclaim, and a demo P and L curve published as a track record is exactly the kind of small dishonesty that destroys the credibility the demo exists to build. One clause is enough: the execution history of a trading bot run on a demo account.

The prize is undamaged. What makes the Real Tenant worth defending is that it is data the owner has chosen not to publish and an attacker is invited to extract. Whether the profit figures are play money has no bearing on whether tenant isolation holds, which is the only thing being demonstrated.

ADR 0001 accepted that entry, exit and profit together reconstruct position size and therefore approximate account balance. That risk is now close to nil, because the balance in question belongs to a demo account. The decision to load unmodified figures stands and its reasoning is unchanged, but the cost it accepted was smaller than it appeared.

The safety rules do not relax. No credential, account number, broker identifier or balance figure loads, and the exclusion list is unchanged. A demo account still has a login and a password, and `backend/profile.json` still holds both in plaintext.
