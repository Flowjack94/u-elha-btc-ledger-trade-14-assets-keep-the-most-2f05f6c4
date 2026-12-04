# BTC Ledger: Trade 14 Assets, Keep the Most BTC

[![make.fun rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Flowjack94/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![make.fun reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Flowjack94/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A trading bot for the [BTC Ledger bounty](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) ($50 pot).
It starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on
15-minute candles, scored on the BTC it finishes with times one minus its worst
drawdown.

## Strategy

Integer-only EMA(12, 26) crossover on the BTC-quoted close, with a 0.5% edge
filter: buy 25% of total holdings on a confirmed uptrend, sell 100% on a
confirmed downtrend, otherwise hold. Few trades, no churn — the 0.3% fee and
the drawdown penalty punish over-trading. Full reasoning in [STRATEGY.md](STRATEGY.md).

Practice window (1–4 Dec 2026, exact local replay of the house engine):
score **1.0345 BTC**, final 1.0503 BTC, worst drawdown 1.50%, 3 trades
(house momentum baseline: 0.6209 BTC, 440 trades).

## Run

```sh
python3 -P -s main.py
```

Reads one JSON candle per line on stdin, writes exactly one JSON decision per
line on stdout, exits on EOF. Python standard library only, no floats, no
network, no files.
