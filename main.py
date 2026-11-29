"""Ridge Runner: a slow-trend BTC bot for the make.fun btc-race-24h bounty.

Trades Coinbase Wrapped BTC (CBBTC) against USDC on one-minute bars, long
only, starting from 1,000 USDC of paper money. Speaks
agent-fun/bars-replay/v1 through the kit's Python shim (vendored unchanged
under vendor/).

Why this shape
--------------
On the dev window the 1-minute return has a standard deviation of only
~6.8 bps while a full-size round trip costs ~44 bps in fees, slippage and
price impact, so fast crosses bleed out on whipsaws (an EMA 8/21 cross
loses $92.50 on the dev window; buy-and-hold loses $2.77). The day's
money is in its few multi-hour swings (up to ~2% an hour), so the bot
waits for a slow, confirmed trend and then rides it:

  * Entry: the 20-bar EMA of closes must sit at least 40 bps above the
    120-bar EMA. Both EMAs are integer-only, seeded from the first close.
  * Ride: the whole cash goes in on the first signal (one position, one
    symbol). The exit is a 100 bps trailing stop from the highest close
    since entry, or the 20-bar EMA falling 20 bps back below the 120-bar
    EMA, whichever comes first.
  * Bank half early: the first time the close is 120 bps above the entry
    fill, half the position is sold. That locks in a gain before a
    reversal can hand it all back, and it halves the drawdown of the
    remaining ride (dev max drawdown 0.80%).
  * Cool-down: after a full exit the bot waits 30 bars before it may
    re-enter, so a trailing-stop exit is never re-bought on the next bar
    into the same chop.
  * Insurance trade: if no buy has ever filled by bar 1320 (hour 22),
    a $100 position is opened so the entry always clears the
    one-trade guardrail even on a flat day when the trend never
    confirms. Worst case it costs about $2 plus a few cents of fees.

Numbers on the frozen dev window (faithful local replay of the kit
harness, per-bar pool depth, exact fill math, run through the real bot
over the protocol): net PnL +$14.37, 3 filled trades, maximum drawdown
0.80%, no order ever rejected, and two runs produce identical results.

Deterministic: integer math only, no randomness, no wall clock, no
environment reads, no files. The only state is the two EMAs, the
position book and the filled-trade counter, so two runs on the same bars
produce byte-identical action logs.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

FAST_N = 20                 # fast EMA length (bars)
SLOW_N = 120                # slow EMA length (bars)
ENTRY_BPS = 40              # enter when fast EMA is this far above slow EMA
EXIT_BPS = 20               # exit when fast EMA falls this far below slow EMA
TRAIL_BPS = 100             # trailing stop from the highest close since entry
TAKE_BPS = 120              # bank half the position this far above entry
TAKE_NUM = 1                # take-profit sells TAKE_NUM / TAKE_DEN of qty
TAKE_DEN = 2
COOLDOWN_BARS = 30          # bars to wait after a full exit before re-entering
FALLBACK_BAR = 1320         # open the $100 insurance trade if nothing filled
FALLBACK_NOTIONAL = 100_000_000   # $100 in USDC quote units (6 decimals)

BUY_SLIPPAGE_BPS = 200      # buys: 200 bps past the decision close
SELL_SLIPPAGE_BPS = 10000   # sells: wide open, an exit must execute
LAST_SEQ = 1439             # the window's last batch: orders there are refused


def ema(prev, close, n):
    """One integer EMA step (floor division: deterministic everywhere)."""
    if prev is None:
        return close
    return prev + (2 * (close - prev)) // (n + 1)


class Bot:
    def __init__(self):
        self.fast = None
        self.slow = None
        self.in_pos = False
        self.entry_px = 0
        self.peak = 0
        self.take_done = False
        self.trades = 0             # filled buys so far
        self.cool_until = -1

    def on_batch(self, state, batch):
        close = state.close(SYMBOL)
        if close is None or state.seq >= LAST_SEQ or state.warming_up:
            return []
        self.fast = ema(self.fast, close, FAST_N)
        self.slow = ema(self.slow, close, SLOW_N)

        # Fold this batch's fills into the position book.
        for fill in batch.get("fills", []):
            if fill.get("symbol") != SYMBOL or fill.get("status") != "filled":
                continue
            if fill["side"] == "buy":
                self.trades += 1
                if not self.in_pos:
                    self.in_pos = True
                    self.entry_px = int(fill["price"])
                    self.peak = int(fill["price"])
                    self.take_done = False
            else:
                holding = state.positions.get(SYMBOL)
                if holding is None or holding.qty == 0:
                    self.in_pos = False
                    self.cool_until = state.seq + COOLDOWN_BARS

        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        if qty > 0:
            self.in_pos = True
        if self.in_pos:
            if close > self.peak:
                self.peak = close
            # Bank half the position once, TAKE_BPS above the entry fill.
            if (not self.take_done
                    and close * 10000 > self.entry_px * (10000 + TAKE_BPS)):
                self.take_done = True
                sell_qty = qty * TAKE_NUM // TAKE_DEN
                if 0 < sell_qty < qty:
                    return [{"side": "sell", "symbol": SYMBOL, "qty": sell_qty,
                             "max_slippage_bps": SELL_SLIPPAGE_BPS}]
            # Trailing stop, then the EMA cross back.
            if close * 10000 < self.peak * (10000 - TRAIL_BPS):
                return [{"side": "sell", "symbol": SYMBOL, "qty": qty,
                         "max_slippage_bps": SELL_SLIPPAGE_BPS}]
            if self.fast * 10000 < self.slow * (10000 - EXIT_BPS):
                return [{"side": "sell", "symbol": "CBBTC", "qty": qty,
                         "max_slippage_bps": SELL_SLIPPAGE_BPS}]
            return []

        # Flat: enter on the confirmed trend, full cash.
        if state.seq < self.cool_until:
            return []
        if self.fast * 10000 > self.slow * (10000 + ENTRY_BPS):
            if state.cash >= 1_000_000:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": state.cash,
                         "max_slippage_bps": BUY_SLIPPAGE_BPS}]
        # Insurance trade: one small position so the entry always trades.
        if state.seq >= FALLBACK_BAR and self.trades == 0:
            if state.cash >= FALLBACK_NOTIONAL:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": FALLBACK_NOTIONAL,
                         "max_slippage_bps": BUY_SLIPPAGE_BPS}]
        return []


BOT = Bot()


def on_batch(state, batch):
    return BOT.on_batch(state, batch)


makefun_bars.run(on_batch)
