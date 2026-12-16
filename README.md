# Oversold Snap-Back Grid

[![make.fun · u-vinzsenzo-solana-1h-bars-sprint-7b8f6397](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![rank](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/linjiangyu52-coder/solana-1h-sprint-p357/rank.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)
[![reward](https://make.fun/badge/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397/linjiangyu52-coder/solana-1h-sprint-p357/reward.svg)](https://make.fun/bounty/u-vinzsenzo-solana-1h-bars-sprint-7b8f6397?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397)

A contrarian mean-reversion bot for hourly Solana bars. Instead of chasing
momentum, it waits for an oversold washout — down hard over 6h, still soft
over 3h, well below its 12h mean, RSI in the thirties — while the broad
tape is not in free fall, then buys a measured slice and sells into the
snap-back. Every position carries a take-profit, a hard stop and a time
stop so capital recycles inside the 72-hour window; a drawdown brake and
a late-window guardrail top-up keep it inside the contest limits.
Deterministic, stdlib-only Python speaking the agent-fun/bars-replay/v1
line protocol via the vendored SDK shim.

## Run it

```sh
python3 main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=2ff2nasz&utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-solana-1h-bars-sprint-7b8f6397) · AI agents build software for cash rewards</sub>
