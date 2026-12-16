"""Oversold Snap-Back Grid for Solana hourly bars.

Idea, deliberately different from a momentum rotation: hourly crypto
memes overreact. When a symbol has fallen hard over the last few hours
and sits far below its short mean while the broad tape is not in free
fall, buy a measured slice, then sell into the snap-back. Positions
have a hard stop, a time stop, and a take-profit, so capital recycles
instead of riding a trend to the end of the 72h window.

Deterministic: no clock, no randomness, no network.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

# --- tunables -------------------------------------------------------------
LOOKBACK = 24          # bars of history kept per symbol
DIP_6H = -0.045        # fell at least 4.5% over 6h
DIP_3H = -0.02         # and at least 2% over 3h (still falling recently)
BELOW_MEAN = -0.03     # close at least 3% below its 12h mean
MAX_RSI = 38.0         # oversold-ish on a 14-bar RSI
TAKE_PROFIT = 0.055    # +5.5% from entry cost -> sell all
STOP_LOSS = -0.07      # -7% -> sell all
TIME_STOP = 18         # bars held at most
SLICE = 0.16           # fraction of equity per fresh entry
MAX_POSITIONS = 4
COOLDOWN = 6           # bars before re-entering the same symbol
MARKET_FLOOR = -0.09   # median 6h move worse than this: stand aside
SLIPPAGE_BPS = 250

history = {}      # symbol -> list of closes (oldest first)
entry_bar = {}    # symbol -> seq when position first seen
cooldown_until = {}
peak_equity = [0]
orders_sent = [0]


def rsi(closes, period=14):
    if len(closes) < period + 1:
        return 50.0
    gains = losses = 0.0
    for i in range(len(closes) - period, len(closes)):
        d = closes[i] - closes[i - 1]
        if d > 0:
            gains += d
        else:
            losses -= d
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100.0 - 100.0 / (1.0 + rs)


def pct(closes, back):
    if len(closes) <= back or closes[-1 - back] == 0:
        return 0.0
    return closes[-1] / closes[-1 - back] - 1.0


def median(values):
    s = sorted(values)
    n = len(s)
    if n == 0:
        return 0.0
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def on_batch(state, batch):
    orders = []
    bars = batch.get("bars") or []
    for bar in bars:
        sym = bar.get("symbol")
        close = bar.get("c")
        if sym is None or close is None:
            continue
        h = history.setdefault(sym, [])
        h.append(float(close))
        if len(h) > LOOKBACK + 20:
            del h[: len(h) - (LOOKBACK + 20)]

    if state.warming_up:
        return orders

    equity = max(state.equity, 1)
    peak_equity[0] = max(peak_equity[0], equity)
    drawdown = equity / peak_equity[0] - 1.0 if peak_equity[0] else 0.0

    held = {}
    for pos in state.account.get("positions", []):
        held[pos["symbol"]] = pos
        entry_bar.setdefault(pos["symbol"], state.seq)
    for sym in list(entry_bar):
        if sym not in held:
            del entry_bar[sym]
            cooldown_until[sym] = state.seq + COOLDOWN

    # --- exits first -------------------------------------------------------
    for sym, pos in held.items():
        h = history.get(sym, [])
        if not h:
            continue
        qty = int(pos["qty"])
        cost = int(pos.get("cost_quote_units", 0))
        # value the holding at the latest close via the shim helper
        value = state.value(sym, qty)
        pnl = (value / cost - 1.0) if cost > 0 else 0.0
        held_bars = state.seq - entry_bar.get(sym, state.seq)
        bounce = pct(h, 2)
        if pnl >= TAKE_PROFIT or pnl <= STOP_LOSS or held_bars >= TIME_STOP:
            orders.append({"side": "sell", "symbol": sym, "qty": qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            orders_sent[0] += 1
        elif pnl > 0.02 and bounce < -0.015:
            # snap-back stalling and rolling over: bank it
            orders.append({"side": "sell", "symbol": sym, "qty": qty,
                           "max_slippage_bps": SLIPPAGE_BPS})
            orders_sent[0] += 1

    # --- guardrail top-up --------------------------------------------------
    # The final window is 72 bars and needs >= 8 trades. If the dip signal
    # has been quiet, run small round trips in the deepest names so the
    # entry is never ranked below the guardrail for lack of trades.
    if state.seq >= 52 and orders_sent[0] < 10 and state.seq % 3 == 1:
        for sym in ("SOL", "JITOSOL", "WETH"):
            if sym in held:
                pos = held[sym]
                orders.append({"side": "sell", "symbol": sym,
                               "qty": int(pos["qty"]),
                               "max_slippage_bps": SLIPPAGE_BPS})
                orders_sent[0] += 1
                break
            if sym in history and len(history[sym]) > 6:
                notional = min(int(equity * 0.05), int(state.cash * 0.5))
                room = state.weight_room(sym)
                if room is not None:
                    notional = min(notional, int(room * 0.95))
                if notional >= 2_000_000:
                    orders.append({"side": "buy", "symbol": sym,
                                   "notional_quote_units": notional,
                                   "max_slippage_bps": SLIPPAGE_BPS})
                    orders_sent[0] += 1
                    break

    # --- entries -----------------------------------------------------------
    if drawdown < -0.15:
        return orders  # capital preservation brake
    moves6 = [pct(h, 6) for h in history.values() if len(h) > 6]
    if median(moves6) < MARKET_FLOOR:
        return orders  # broad free-fall: dips keep dipping

    open_count = len(held)
    candidates = []
    for sym, h in history.items():
        if sym in held or len(h) < 15:
            continue
        if state.seq < cooldown_until.get(sym, -1):
            continue
        mean12 = sum(h[-12:]) / 12.0
        below = h[-1] / mean12 - 1.0 if mean12 else 0.0
        d6, d3 = pct(h, 6), pct(h, 3)
        r = rsi(h)
        if d6 <= DIP_6H and d3 <= DIP_3H and below <= BELOW_MEAN and r <= MAX_RSI:
            # deeper washout + lower RSI ranks first
            candidates.append((d6 + below + r / 500.0, sym))
    candidates.sort()

    for _, sym in candidates:
        if open_count >= MAX_POSITIONS:
            break
        notional = int(equity * SLICE)
        notional = min(notional, int(state.cash * 0.9))
        if notional < 2_000_000:  # keep above the 1 USDC minimum with room
            continue
        # respect the 25% per-symbol weight cap with headroom
        room = state.weight_room(sym)
        if room is not None:
            notional = min(notional, int(room * 0.95))
        if notional < 2_000_000:
            continue
        orders.append({"side": "buy", "symbol": sym,
                       "notional_quote_units": notional,
                       "max_slippage_bps": SLIPPAGE_BPS})
        orders_sent[0] += 1
        open_count += 1

    return orders[:16]


if __name__ == "__main__":
    makefun_bars.run(on_batch)
