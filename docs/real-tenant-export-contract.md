# Real tenant export contract

What the Sniper Entries database actually holds, and exactly which of it loads into the Real Tenant. Written against a read only copy of `D:\TradingAPP\database\trading.db` taken on 2026-07-28, not against the GitHub repository, because the database file is correctly excluded by `.gitignore` and the repository carries schema code only.

Ticket 07 implements this. Nothing here is inferred from model classes, every figure below came from querying the snapshot.

## What the source actually holds

Fifteen tables. Four populations of trade shaped rows live in it, and only one of them is real.

| Table | Rows | What it is |
|---|---|---|
| `trades` | 280 | Live positions actually executed through MetaTrader. All closed. Every row has a broker ticket. |
| `results` | 292 | Exits. Joins to `trades` by `trade_id`. Carries close price, close time and realised profit. |
| `signals` | 1041 | Detected setups with the model verdict text. 280 of them became trades. |
| `paper_trades` | 179 | Simulated. Not real. |
| `backtest_trades` | 3070 | Historical simulation across ten runs. Not real. |
| `llm_calls` | 1336 | Full model call log including the system prompt and raw responses. |

The joins are clean. All 280 trades resolve to a signal, all 280 have at least one result, no orphans in either direction, and every traded signal has non empty verdict text.

**The 292 against 280 is a bug, not partial closes.** Twelve result rows are exact duplicates: same close price, same profit, same pips, same outcome, differing only in row id and a few milliseconds of close time. They affect eight positions from 2026-05-25, the first day of live trading, and four of them are on 0.01 lots, which cannot be partially closed because that is the minimum tradeable size. Summing profit across result rows therefore overstates the record. The correct total across 280 positions is 10.88, not the 27.41 a naive join produces. The loader must deduplicate by taking one result row per trade.

## Export contract

Source is `trades t` joined to `signals s` on `t.signal_id = s.id`, and to one deduplicated row of `results r` per trade.

| Target column | Source | Transform | Discloses |
|---|---|---|---|
| `tenant_id` | none | The Real Tenant identifier, assigned by the loader | nothing |
| `symbol` | `trades.symbol` | none | that he trades XAUUSD, US30 and NAS100 only |
| `side` | `trades.direction` | BUY becomes long, SELL becomes short | nothing |
| `entry` | `trades.entry` | none | nothing on its own |
| `exit` | `results.close_price` | one row per trade, lowest result id | nothing on its own |
| `size` | `trades.lot` | none, value is broker lots | position size directly, 0.01 to 0.28 |
| `opened_at` | `trades.open_time` | ISO string to timestamp, no timezone recorded in source | nothing |
| `closed_at` | `results.close_time` | ISO string to timestamp | nothing |
| `pnl` | `results.profit` | none, value is account currency | realised profit per trade, and with size the approximate account balance |
| `rationale` | `signals.reason` | none | the model's stated reasoning for taking each trade |

Scanned all 1041 rows of `signals.reason`, and the 280 that became trades specifically, for account numbers, currency amounts, the words balance, equity, margin, leverage and deposit, broker and platform names, credential shaped strings, and system prompt fragments. Zero matches on all of those, re-verified. Lengths run 22 to 591 characters, averaging 210.

The field is not free of market price levels, and an earlier scan here said it was because the pattern set missed decimals. 36 percent of traded rationales quote a price like `51767.2` or `4186.36`, and 81 percent mention a stop, a target or a risk to reward ratio, because all three live confirmation prompts hand the model the stop and both targets and ask it to compute the ratio. Those are market levels, not account data, so the categories above remain absent. The consequence is bounded: a quoted stop against a known risk budget gives cash risk, and the risk budgets are already public in the source repository, so this discloses nothing the repository does not. It loads verbatim.

## Excluded, and why

| What | Why |
|---|---|
| `trades.account`, `signals.account`, `setup_history.account` | Real MetaTrader account numbers, `260911380` and `472162662`. Never loads. |
| `trades.mt5_ticket` | Broker side ticket identifier on all 280 rows. |
| `llm_calls` entirely | `prompt` contains the full system prompt on all 1336 rows, and `candles_json` and `response_raw` carry raw provider payloads. |
| `conflict_decisions` entirely | Contains `prompt`, `response_raw`, and `closed_tickets` holding broker ticket lists. |
| `daily_risk` entirely | Holds `start_equity` and `start_balance`, the account balance directly, plus halt reasons naming daily loss percentages. |
| `setup_history` | Not needed, and four rows quote broker tickets while one quotes open risk in dollars. |
| `paper_trades`, `backtest_trades`, `backtest_setups`, `backtest_runs` | Simulated. Loading them beside real trades would misrepresent the record. |
| `trades.sl`, `tp1`, `tp2` | No target column. Could be added later if the agent needs to answer questions about risk management. |
| Everything under `backend/logs/` | Excluded by decision, and correctly gitignored at source. |

## What the export discloses once public

Stated plainly, since ADR 0001 accepted this knowingly and the figures were unknown when it was written.

274 positions load, out of 280 executed, between 2026-05-25 and 2026-07-28 across three instruments. 147 wins against 127 losses, so a 54 percent win rate, netting 34.35 in account currency. Position sizes run 0.01 to 0.28 lots.

**The six excluded positions lost 23.47 between them, so the loaded set reads better than the account did.** The account itself netted 10.88 across all 280. The exclusions are principled, five because their text came from strategy code rather than a model and one because its outcome is genuinely unknown, but principled is not the same as invisible. Publishing 34.35 while the account did 10.88, without saying so, is an overclaim by omission, and this project cannot afford one. The loader records every exclusion with its reason, and the count of loaded against executed positions belongs on the page.

**These are demo account figures.** Both source accounts are Exness Trial accounts, confirmed from `backend/profile.json`. See ADR 0003. The orders, fills, prices and spreads are genuine, the money is not, and any copy describing this data has to say so. It also means the account balance inference ADR 0001 accepted costs almost nothing, since the balance belongs to a demo account.

Size and profit together imply the account. For reference, and this table does not load, `daily_risk` records a starting balance of 100.00 and a most recent equity of 82.13. So a reader who works at it concludes the demo is backed by a real but small account, roughly break even over two months.

That is honest and it is publishable. It is worth knowing before the landing copy is written, because "my actual trading history" invites an assumption the figures will not meet, and the project's credibility rests on never overclaiming.

## Decisions

1. **Both accounts load as one continuous history.** 226 positions from `260911380` and 48 from `472162662`. The account column never loads, so the switch on 9 July is invisible to a reader and needs no explanation.
2. **The five pure-algo positions drop.** Their reason text was produced by strategy code, not by a model, and Rationale is defined as model verdict text. Loading them would put non model prose into the field the demo invites people to read.
3. **Trade 228 drops.** Outcome unknown, zero profit, zero pips. Unknown is not a result, and one row in two hundred and eighty buys nothing worth the ambiguity. Decided rather than asked, since either answer is defensible and neither changes anything downstream.
4. **The ten columns stay.** `outcome`, `rr` and `pips` do not load. The agent derives win and loss from the sign of profit, which is enough for the questions this demo needs to answer.
5. **The loader takes its own copy at run time.** Decided rather than asked. The bot is live and writing, so a frozen snapshot goes stale and becomes a file someone has to remember to refresh. Copying inside the loader and opening the copy read only makes every run current and removes the question permanently.

Net effect: 274 rows load.

## Notes for the loader

Deduplicate results with one row per trade rather than aggregating, since the duplicates are identical and summing them is wrong.

The source stores timestamps as ISO strings with no timezone. Decide and record one, rather than letting Postgres assume.

`trades.status` is `closed` on all 280 rows today, but the bot is live and writing. A row with status open would have no result row and must be skipped rather than loaded with a null exit.
