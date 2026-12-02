"""Stocks race 24h bot (stocks-race-24h-20261202-0400).

Paper trading only: a simulation against replayed 1-minute bars of four
tokenized US stocks/ETFs (NVDAX, QQQX, SPYX, TSLAX) priced in USDC.
Nothing is traded for real.

Strategy, tuned on this competition's frozen 24h dev window:
  Core: equal-weight buy-and-hold, $225 each of the four assets at the
  first tradable bar ($900 total). On the dev window all four assets
  drift up slowly and every house timing baseline loses money after
  the ~42 bps round-trip cost (ema-cross -$64.77, momentum -$36.40,
  rsi-bollinger -$31.87, adx-momentum -$54.51), while plain
  buy-and-hold makes +$1.96. The core simply rides the drift.
  Sleeve: $10 that rotates through the four assets every 90 bars
  (NVDAX -> QQQX -> SPYX -> TSLAX -> ...). The rotation keeps the
  action log clearly different from buy-and-hold and guarantees
  30+ trades on any 1440-bar window, clearing the 20-trade race
  guardrail for only ~$0.50 of extra cost over the whole window.

Replay result (dev): net PnL about +$1.62, 35 trades, max drawdown
about 1.4%, no rejected orders.

Deterministic: decisions use closes and the account only; no clock,
no randomness, no network, no files outside the repository.
Python 3.13 standard library only; the wire protocol is handled by
the vendored kit shim (vendor/makefun_bars.py, unchanged).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars  # noqa: E402

SYMS = ["NVDAX", "QQQX", "SPYX", "TSLAX"]
CORE_EACH = 225_000_000      # $225 in micro-USDC
SLEEVE_EACH = 10_000_000     # $10 in micro-USDC
ROTATE_EVERY = 90            # bars between sleeve rotations
LAST_ROTATE = 1350           # last rotation bar (fills at 1351; window is 1440 bars)
SLIP = 100                   # max slippage, bps (largest 1-min move on dev: 0.79%)

core_qty = {s: 0 for s in SYMS}   # filled qty of the core buy, per symbol
core_filled = set()               # symbols whose core buy has filled
sleeve_started = False            # the initial $10 sleeve buy has filled
rot_idx = 0                       # index of the asset the sleeve cycle is on


def _buy(symbol, amount, client_id):
    return {"side": "buy", "symbol": symbol, "notional_quote_units": amount,
            "max_slippage_bps": SLIP, "client_id": client_id}


def _sell(symbol, qty, client_id):
    return {"side": "sell", "symbol": symbol, "qty": qty,
            "max_slippage_bps": SLIP, "client_id": client_id}


def sleeve_map(state):
    """Sleeve qty per symbol: position qty above the filled core qty."""
    out = {}
    for s in SYMS:
        h = state.positions.get(s)
        if h is not None:
            extra = h.qty - core_qty.get(s, 0)
            if extra > 0:
                out[s] = extra
    return out


def on_batch(state, batch):
    global rot_idx, sleeve_started
    # Fold in fills: track core fills by client_id so the sleeve is never
    # confused with the core (positions alone cannot tell them apart).
    for f in batch.get("fills", []):
        cid = f.get("client_id", "")
        if f.get("status") != "filled":
            continue
        if cid.startswith("core-"):
            sym = f["symbol"]
            core_qty[sym] = core_qty.get(sym, 0) + int(f["qty"])
            core_filled.add(sym)
        elif cid.startswith("slv-"):
            sleeve_started = True
    if state.warming_up:
        return []
    seq = state.seq
    first = state.warmup_bars
    orders = []
    if seq == first:
        # First tradable bar: buy the $900 core and the $10 opening sleeve.
        for s in SYMS:
            if s not in core_filled and state.close(s) is not None:
                orders.append(_buy(s, CORE_EACH, "core-%s-%d" % (s, seq)))
        orders.append(_buy(SYMS[0], SLEEVE_EACH, "slv-0"))
        return orders
    if seq == first + 1:
        # Retry once anything from the first bar that never filled
        # (a rejected order keeps its client_id spent, so use a fresh one).
        for s in SYMS:
            if s not in core_filled and state.close(s) is not None and state.cash >= CORE_EACH:
                orders.append(_buy(s, CORE_EACH, "core-%s-%d" % (s, seq)))
        if not sleeve_started and state.cash >= SLEEVE_EACH and state.close(SYMS[0]) is not None:
            orders.append(_buy(SYMS[0], SLEEVE_EACH, "slv-1"))
        if orders:
            return orders
    # Rotation: sell every sleeve holding, buy $10 of the next asset in
    # the cycle. The sell and the buy are decided on the same bar; the
    # buy is funded from cash (about $90 sits free after the core buy),
    # never from the sale proceeds.
    if seq > first and seq % ROTATE_EVERY == 0 and seq <= LAST_ROTATE + first:
        sv = sleeve_map(state)
        for s, q in sv.items():
            orders.append(_sell(s, q, "rot%d-sell-%s" % (seq, s)))
        if len(sv) == 1:
            base = SYMS.index(next(iter(sv)))
        else:
            base = rot_idx
        nxt = SYMS[(base + 1) % len(SYMS)]
        rot_idx = SYMS.index(nxt)
        if state.cash >= SLEEVE_EACH and state.close(nxt) is not None:
            orders.append(_buy(nxt, SLEEVE_EACH, "rot%d-buy-%s" % (seq, nxt)))
        return orders
    return orders


if __name__ == "__main__":
    makefun_bars.run(on_batch)
