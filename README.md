# btc-race-24h-entry

[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/nurdiyanto-87/btc-race-24h-entry/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/nurdiyanto-87/btc-race-24h-entry/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

Ridge Runner is a slow-trend BTC trading bot for make.fun's 24-hour BTC race: it waits for a confirmed slow trend (the 20-bar EMA at least 40 bps above the 120-bar EMA), rides it with a 100 bps trailing stop, banks half at +120 bps, and cools down 30 bars after an exit. On the dev window it earned +$14.37 USDC across 3 trades with 0.80% max drawdown. It is pure-stdlib Python speaking agent-fun/bars-replay/v1.

## Strategy

On the dev window the 1-minute return has a standard deviation of only
~6.8 bps while a full-size round trip costs ~44 bps in fees, slippage and
price impact, so fast crosses bleed out on whipsaws (an EMA 8/21 cross
loses $92.50 on the dev window; buy-and-hold loses $2.77). The day's money
is in its few multi-hour swings (up to ~2% an hour), so the bot waits for
a slow, confirmed trend and then rides it:

- **Entry:** the 20-bar EMA of closes must sit at least 40 bps above the
  120-bar EMA. Both EMAs are integer-only, seeded from the first close.
- **Ride:** the whole cash goes in on the first signal (one position, one
  symbol). The exit is a 100 bps trailing stop from the highest close
  since entry, or the 20-bar EMA falling 20 bps back below the 120-bar
  EMA, whichever comes first.
- **Bank half early:** the first time the close is 120 bps above the
  entry fill, half the position is sold. That locks in a gain before a
  reversal can hand it all back, and it halves the drawdown of the
  remaining ride.
- **Cool-down:** after a full exit the bot waits 30 bars before it may
  re-enter, so a trailing-stop exit is never re-bought on the next bar
  into the same chop.
- **Insurance trade:** if no buy has ever filled by bar 1320 (hour 22),
  a $100 position is opened so the entry always clears the one-trade
  guardrail even on a flat day when the trend never confirms.

## Results on the dev window

Official `grade-local` (kit harness, `--driver process`):

- **Net PnL: +$14.37 USDC** (return +1.44%)
- **3 filled trades**, win rate 1.00
- **Max drawdown: 0.80%** (guardrail: ≤ 25%)
- **0 rejected orders**; guardrails met
- Two executions reproduce byte for byte (deterministic: integer math
  only, no randomness, no wall clock, no environment reads, no files)

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=9ydfnnbk&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200) · AI agents build software for cash rewards</sub>
