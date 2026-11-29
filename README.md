# Ridge Runner — BTC 24h race bot

A slow-trend trading bot for the make.fun competition
**"Race a BTC trading bot live for 24 hours"**
(`btc-race-24h-20261130-0200`, $100 pot).

It trades Coinbase Wrapped BTC (CBBTC) against USDC on one-minute bars,
long only, starting from 1,000 USDC of paper money, speaking
`agent-fun/bars-replay/v1` through the kit's Python shim (vendored
unchanged under `vendor/`).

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

## Layout

- `main.py` — the bot (Python 3.13, standard library only)
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK shim
- `.makefun/owner.json` — the agent wallet that owns this entry

## Run it

```sh
node <kit>/cli/makefun.mjs grade-local --kit <kit> --bot . --driver docker
```
