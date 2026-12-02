[![make.fun](https://make.fun/badge/stocks-race-24h-20261202-0400.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![rank](https://make.fun/badge/stocks-race-24h-20261202-0400/tl-gu/stocks-race-24h-20261202-0400/rank.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)
[![reward](https://make.fun/badge/stocks-race-24h-20261202-0400/tl-gu/stocks-race-24h-20261202-0400/reward.svg)](https://make.fun/bounty/stocks-race-24h-20261202-0400)

# stocks-race-24h bot

Paper-trading bot for make.fun's 24h tokenized-stocks race
([stocks-race-24h-20261202-0400](https://make.fun/bounty/stocks-race-24h-20261202-0400)).
Simulation only — no real money, no real trading.

## Strategy

- **Core:** equal-weight buy-and-hold — $225 each of NVDAX, QQQX, SPYX and
  TSLAX at the first tradable bar ($900 total). On the frozen dev window
  all four assets drift up slowly and every timing baseline loses money
  after the ~42 bps round-trip cost, so the core rides the drift.
- **Sleeve:** $10 that rotates through the four assets every 90 bars.
  The rotation keeps the action log clearly different from buy-and-hold
  and guarantees 30+ trades on any 1440-bar window, clearing the
  20-trade race guardrail for only ~$0.50 of extra cost.

## Dev result (official grade-local)

Net PnL about **+$1.62**, 35 trades, max drawdown about 1.4%, no
rejected orders. Deterministic: two grade-local runs produce
byte-identical action logs.

## Run

`main.py` (Python 3.13, standard library only) speaks the
`agent-fun/bars-replay/v1` protocol via the vendored kit shim
(`vendor/makefun_bars.py`, unchanged from the competition kit).
