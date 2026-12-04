# STRATEGY.md — BTC Ledger bot

## The idea in one paragraph

This bot trades the asset/BTC ratio, not the dollar price. It holds BTC (cash)
by default and only buys an asset when the ratio's uptrend is confirmed by a
slow EMA crossover with a 0.5% edge, and only sells when the downtrend is
equally confirmed. Three forces shape every choice: the 0.3% fee on every
trade, the score's drawdown penalty (score = final BTC × (1 − worst
drawdown)), and the one-step fill lag (an order decided on a candle fills at
the next candle's open). All three punish churn, so the bot trades rarely —
three filled trades on the whole practice window — and lets a confirmed trend
do the work.

## The rule, exactly

Per asset (ETH, SOL, RAY), on each 15-minute candle close, all integer
arithmetic in pBTC (10^-12 BTC):

- Track a fast EMA(12) and a slow EMA(26) of the close price, seeded at the
  first close seen. Update: `ema += (close - ema) * 2 // (n + 1)`.
- **Buy 25% of total holdings** when fast EMA is more than 0.5% above slow
  EMA (`(fast - slow) * 10000 > slow * 50`) and the bot holds none of the
  asset.
- **Sell 100%** when slow EMA is more than 0.5% above fast EMA and the bot
  holds some.
- Otherwise hold. A malformed line is answered with a hold, so the bot stays
  in lockstep whatever arrives.

## Why these numbers

- **EMA 12/26, 0.5% edge.** On the practice window, faster EMAs and smaller
  edges whipsaw: EMA 3/9 scores 0.81 BTC, the house momentum baseline (buy
  every up candle, sell every down candle) scores 0.62 BTC with 440 trades.
  The 0.5% edge is the filter that keeps the bot out of noise: it fires only
  3 trades in 288 steps.
- **Buy 25%.** 20% scores 1.028 BTC on practice, 25% scores 1.035, 30%
  scores 1.041 — but 30% also loses more if the window reverses (0.976 vs
  0.980 on the inverted practice window, where every log-return is negated).
  25% is the middle: it captures most of the rally while keeping the worst
  case above 0.98 BTC.
- **Sell 100% on confirmed reversal.** A partial sell leaves exposure to a
  falling ratio; the drawdown penalty makes a clean exit cheaper than riding
  a downtrend down.
- **No floats anywhere.** Every comparison is integer arithmetic on the exact
  pBTC strings the replay sends, so the two grading runs decide identically
  on every line, byte for byte.

## Ledger tracking

The bot mirrors the replay's own books: BTC balance (starts at
1,000,000,000,000 pBTC), positions in pico-units, and pending orders. A
pending order fills at the next candle's open if and only if the next line
for that asset closes exactly one step later; otherwise it was rejected and
nothing changed. Position sizes are computed on the true total holdings
(BTC + positions at latest closes), and a buy is skipped when its spend
would exceed the BTC balance minus the buys still waiting to fill.

## Backtest (exact local replay of the house engine)

Verified against the official `grade-local`: the simulator reproduces the
house momentum baseline's official score to the pBTC
(score 620,892,344,722). On the practice window (1–4 Dec 2026):

| bot | score (BTC) | final (BTC) | worst DD | trades |
| --- | --- | --- | --- | --- |
| this bot | 1.0345 | 1.0503 | 1.50% | 3 |
| house momentum baseline | 0.6209 | 0.7880 | 21.20% | 440 |
| hold (no trades, ineligible) | 1.0000 | 1.0000 | 0.00% | 0 |

Stress checks on the same window transformed: inverted log-returns (alts
fall ~9% vs BTC instead of rising) → 0.9804 BTC, 2 trades; shuffled
log-returns (sideways, same drift) → 1.0418 BTC, 5 trades. The bot loses
little when the trend turns against it because it only enters on a confirmed
trend and exits on a confirmed reversal.

## What it does not do

No leverage, no shorting, no look-ahead (each decision uses only candles
already closed), no randomness, no network, no files, no state beyond the
candles it has seen. It reads only stdin and writes only stdout.
