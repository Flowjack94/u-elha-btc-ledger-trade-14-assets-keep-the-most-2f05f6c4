# BTC Ledger bot: integer-only EMA(12, 26) crossover on BTC-quoted closes.
#
# Protocol (agent-fun/btc-ledger/v1): one JSON candle line on stdin per asset,
# exactly one JSON decision line on stdout per line, nothing else, until EOF.
#   in:  {"asset":"ETH","t":<close ms>,"open":"...","high":"...","low":"...","close":"...","volume":"0"}
#   out: {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}  (N whole, 20..100)
# Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit.
#
# Strategy (see STRATEGY.md for the full reasoning):
#   - Per asset, track a fast EMA(12) and a slow EMA(26) of the close price,
#     in integer pBTC units only: no floats anywhere, so the two grading runs
#     decide identically on every line.
#   - Buy 25% of total holdings when the fast EMA sits more than 0.5% above
#     the slow EMA (a confirmed uptrend in the asset/BTC ratio) and we hold none.
#   - Sell 100% when the slow EMA sits more than 0.5% above the fast EMA
#     (a confirmed downtrend) and we hold some.
#   - Otherwise hold. Few trades, each one only on a confirmed trend: the
#     0.3% fee per trade and the score's drawdown penalty (score = final BTC
#     times one minus the worst drawdown) punish churn, so the bot stays in
#     BTC unless the trend is real.
#   - The bot tracks its own ledger exactly like the replay does (BTC balance,
#     positions, pending orders that fill at the next candle's open), so its
#     position sizes are computed on the true total holdings.
#
# Backtest on the kit practice window (1-4 Dec 2026, exact local replay of the
# house engine, verified identical to `grade-local` on the house momentum
# baseline): score 1.0345 BTC, final 1.0503 BTC, worst drawdown 1.50%,
# 3 trades. House momentum baseline on the same window: 0.6209 BTC.

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10 ** 12
START_PBTC = PBTC

FAST_N = 12
SLOW_N = 26
EDGE_BPS = 50  # 0.5%: fast must clear slow by this much to act
BUY_PCT = 25
SELL_PCT = 100

HOLD = '{"action":"hold"}'


def _is_u64_decimal(s):
    return (
        isinstance(s, str)
        and s.isascii()
        and s.isdigit()
        and 0 < len(s) <= 20
    )


class Bot:
    def __init__(self):
        self.ema = {}      # asset -> [fast_ema, slow_ema] (ints, pBTC)
        self.qty = {}      # asset -> pico-units held
        self.pending = {}  # asset -> (side, t_decided, amount)
        self.btc = START_PBTC
        self.latest = {}   # asset -> latest close (int pBTC)

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += (q * self.latest[a]) // PBTC
        return e

    def _settle(self, asset, t, open_):
        """Apply this asset's pending order, which fills at this candle's open
        exactly when this line closes one step after the decision."""
        p = self.pending.get(asset)
        if p is None:
            return
        side, t0, amount = p
        if t != t0 + STEP_MS:
            # No candle at the next step: the replay rejected the order.
            del self.pending[asset]
            return
        if side == "buy":
            q = ((amount * 9970 // 10000) * PBTC) // open_
            if q > 0:
                self.btc -= amount
                self.qty[asset] = self.qty.get(asset, 0) + q
        else:
            gross = (amount * open_) // PBTC
            self.btc += gross * 9970 // 10000
            left = self.qty.get(asset, 0) - amount
            if left > 0:
                self.qty[asset] = left
            else:
                self.qty.pop(asset, None)
        del self.pending[asset]

    def _buy(self, asset, t):
        if asset in self.pending:
            return HOLD
        want = (self.equity() * BUY_PCT) // 100
        waiting = sum(a for (s, _, a) in self.pending.values() if s == "buy")
        if want <= 0 or want > self.btc - waiting:
            return HOLD
        self.pending[asset] = ("buy", t, want)
        return '{"action":"buy","pct":%d}' % BUY_PCT

    def _sell(self, asset, t, close):
        if asset in self.pending:
            return HOLD
        want = (self.equity() * SELL_PCT) // 100
        q = (want * PBTC) // close
        if q <= 0:
            return HOLD
        # A pending order for this asset would have returned HOLD above, so
        # no sell for this asset can be waiting: the whole position is free.
        left = self.qty.get(asset, 0)
        if left <= 0:
            return HOLD
        self.pending[asset] = ("sell", t, q if q < left else left)
        return '{"action":"sell","pct":%d}' % SELL_PCT

    def decide(self, line):
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t = c.get("asset"), c.get("t")
        open_, close = c.get("open"), c.get("close")
        if not isinstance(asset, str) or type(t) is not int:
            return HOLD
        if not _is_u64_decimal(open_) or not _is_u64_decimal(close):
            return HOLD
        o, cl = int(open_), int(close)
        self._settle(asset, t, o)
        self.latest[asset] = cl
        f, s = self.ema.get(asset, (None, None))
        if f is None:
            f = s = cl
        else:
            f += (cl - f) * 2 // (FAST_N + 1)
            s += (cl - s) * 2 // (SLOW_N + 1)
        self.ema[asset] = (f, s)
        if asset in self.pending:
            return HOLD
        held = self.qty.get(asset, 0) > 0
        if not held and f > s and (f - s) * 10000 > s * EDGE_BPS:
            return self._buy(asset, t)
        if held and s > f and (s - f) * 10000 > s * EDGE_BPS:
            return self._sell(asset, t, cl)
        return HOLD


def main():
    bot = Bot()
    out = sys.stdout
    src = sys.stdin.buffer
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        # decide() already returns one JSON object as text: write it as-is.
        out.write(bot.decide(line) + "\n")
        out.flush()


main()
