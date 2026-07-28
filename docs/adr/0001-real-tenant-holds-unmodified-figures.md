# The real tenant holds unmodified trade figures

The real tenant loads executed trades and their Sniper Entries rationale text, with symbols, dates, entry and exit prices and currency P&L exactly as they happened. Scaling by a constant was rejected because every ratio a reader cares about survives scaling, so it buys no privacy while forcing a footnote admitting the numbers are not the numbers, which undercuts the honesty the whole demo trades on.

## Consequences

Entry, exit and currency P&L together reconstruct position size, and position size with a typical stop distance approximates account balance. This is accepted knowingly: if the real tenant leaks, a reader can estimate what the account is worth. Spec rule 5 is the governing test, load nothing you would mind seeing on a wall, and that test was applied to these figures deliberately rather than by omission.

Corrected by ADR 0003. The account turned out to be a demo account, so the balance this consequence worried about is play money and the accepted cost was smaller than it looked. The decision itself, load unmodified figures rather than scale them, is unaffected and stands on its original reasoning.

Logs and raw MetaTrader exports are excluded entirely, so no account number, broker identifier or credential shaped value enters the system and there is no sanitisation pass to get wrong.
