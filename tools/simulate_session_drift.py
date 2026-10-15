"""Sanity simulation of the RTH vs ETH indicator drift on synthetic intraday days.

Standard library only. Run with:  python -I tools/simulate_session_drift.py

Synthetic days of 15-minute bars in the clock of a US stock: a pre-market from 04:00 to 09:30 (22 bars), the
regular session from 09:30 to 16:00 (26 bars) and a post-market from 16:00 to 20:00 (16 bars), no bar from
20:00 to 04:00. One seeded geometric walk runs through all of them, so the regular bars are the same bars in
both requests and the overnight move happens on the extended bars. Volume is U-shaped in the regular session
and thin outside it.

The two requests of the Pine script are modelled as two bar lists:

  regular request (RTH): the regular bars only, the way ticker.modify(syminfo.tickerid, session.regular)
                         returns a US stock;
  extended request (ETH): every bar, the way session.extended returns it.

Each request computes the indicator on its own list, as request.security computes the expression on the
requested context's bars: SMA and EMA of the close (ta.ema seeds with the first value, alpha = 2 / (length + 1)),
RSI of the close (Wilder's smoothing, ta.rma seeded with the simple average of the first `length` values), ATR
(ta.rma of the true range; the first bar's true range is high - low) and a VWAP of hlc3 that restarts on the
first bar of each day of that request (session.isfirstbar: 09:30 in the regular request, 04:00 in the extended
one). The regular request also returns the open time of its day's session: in the default mode the first
regular bar of the day (session.isfirstbar_regular); in the CME RTH mode the first bar of the request's day
(session.isfirstbar), because the manual says session.isfirstbar_regular is always false under a subsession.

Merge on the chart (a model of gaps = barmerge.gaps_on): on a chart bar opening at T, after a chart bar that
opened at P, a request returns its latest bar that opened in (P, T], or nothing. Whatever the real merge rule
is, the ledger then does what the Pine script does on a confirmed bar: a bar is compared only when both
requests returned a bar with the same open time and both values exist; |ETH - RTH| is taken as a percentage of
the regular close (in points for the RSI), the signal side is the close against the line or the RSI zone
(above 70, below 30, between), and the bar is in the first hour when it opens less than 60 minutes after the
regular open.

Scenarios: (a) extended bars on an ETH chart, (b) the same requests on an RTH chart, (c) a symbol with no
extended bars, where both requests return the same bars, (d) 1-hour bars, where the extended bars start on
the hour from 04:00 and the regular bars at 09:30, so no bar time is shared, and (e) CME group futures in
Central Time: a full electronic session from 17:00 the evening before to 16:00 (92 bars), which is their
default session, with the "us_regular" RTH subsession from 08:30 to 15:15 (27 bars). In the default mode both
requests return the full session (session.extended falls back to the default); in the CME RTH mode the regular
request returns the subsession. The checks print PASS or FAIL; the last line counts the failures, and the exit
code is 1 when one fails.
"""

import math
import random
import sys

SEED = 7
DAYS = 60
BAR_MIN = 15
PRE_START = 4 * 60  # 04:00
REG_START = 9 * 60 + 30  # 09:30
REG_END = 16 * 60  # 16:00
POST_END = 20 * 60  # 20:00
MA_LEN = 20  # SMA, EMA and ATR length
RSI_LEN = 14
SIGMA = 0.002  # standard deviation of a bar's log return
STEPS = 6  # intrabar steps that build the high and the low
FIRST_HOUR = 60  # minutes after the regular open that count as the first hour
CME_START = -7 * 60  # 17:00 CT the evening before, in minutes from the trading day's midnight
CME_RTH_START = 8 * 60 + 30  # 08:30 CT
CME_RTH_END = 15 * 60 + 15  # 15:15 CT
CME_END = 16 * 60  # 16:00 CT
INDICATORS = ["SMA", "EMA", "RSI", "ATR", "VWAP"]

FAILURES = []


def check(name, ok):
    """Prints one PASS/FAIL line and records the failures."""
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    if not ok:
        FAILURES.append(name)


class Bar:
    """One bar: open time in minutes from day 0 00:00, OHLCV, whether it belongs to the regular session, and its
    trading day (the calendar day unless given: a CME evening bar belongs to the next trading day)."""

    def __init__(self, t, o, h, l, c, v, regular, day=None):
        self.t, self.o, self.h, self.l, self.c, self.v, self.regular = t, o, h, l, c, v, regular
        self.day = t // 1440 if day is None else day

    def key(self):
        return (self.t, self.o, self.h, self.l, self.c, self.v)


def make_days(seed):
    """All the 15-minute bars of DAYS days, pre-market, regular and post-market, from one seeded walk."""
    rng = random.Random(seed)
    price = 100.0
    bars = []
    for d in range(DAYS):
        for m in range(PRE_START, POST_END, BAR_MIN):
            regular = REG_START <= m < REG_END
            o = price
            path = [o]
            for _ in range(STEPS):
                price *= math.exp(SIGMA / math.sqrt(STEPS) * rng.gauss(0.0, 1.0))
                path.append(price)
            if regular:
                x = (m + BAR_MIN / 2 - (REG_START + REG_END) / 2) / ((REG_END - REG_START) / 2)
                v = 1000.0 * (1.0 + 2.0 * x * x) * math.exp(0.3 * rng.gauss(0.0, 1.0))
            else:
                v = 60.0 * math.exp(0.5 * rng.gauss(0.0, 1.0))
            bars.append(Bar(d * 1440 + m, o, max(path), min(path), price, v, regular))
    return bars


def make_cme_days(seed):
    """CME-like trading days in Central Time: 17:00 the evening before to 16:00, RTH 08:30-15:15."""
    rng = random.Random(seed)
    price = 100.0
    bars = []
    for d in range(DAYS):
        for m in range(CME_START, CME_END, BAR_MIN):
            regular = CME_RTH_START <= m < CME_RTH_END
            o = price
            path = [o]
            for _ in range(STEPS):
                price *= math.exp(SIGMA / math.sqrt(STEPS) * rng.gauss(0.0, 1.0))
                path.append(price)
            if regular:
                x = (m + BAR_MIN / 2 - (CME_RTH_START + CME_RTH_END) / 2) / ((CME_RTH_END - CME_RTH_START) / 2)
                v = 1000.0 * (1.0 + 2.0 * x * x) * math.exp(0.3 * rng.gauss(0.0, 1.0))
            else:
                v = 150.0 * math.exp(0.5 * rng.gauss(0.0, 1.0))
            bars.append(Bar(d * 1440 + m, o, max(path), min(path), price, v, regular, day=d))
    return bars


def aggregate(bars, start, minutes):
    """Bars of `minutes` length that start at `start` minutes after midnight and on every multiple after it."""
    out = []
    for b in bars:
        day, m = divmod(b.t, 1440)
        slot = day * 1440 + start + (m - start) // minutes * minutes
        if out and out[-1].t == slot:
            a = out[-1]
            a.h, a.l, a.c, a.v = max(a.h, b.h), min(a.l, b.l), b.c, a.v + b.v
            a.regular = a.regular or b.regular
        else:
            out.append(Bar(slot, b.o, b.h, b.l, b.c, b.v, b.regular))
    return out


def rma(xs, n):
    """ta.rma: None until n values, seeded with their simple average, then alpha = 1 / n. None inputs are skipped."""
    out, seed, avg = [], [], None
    for x in xs:
        if x is None:
            out.append(avg)
            continue
        if avg is None:
            seed.append(x)
            if len(seed) == n:
                avg = sum(seed) / n
        else:
            avg = (x + (n - 1) * avg) / n
        out.append(avg)
    return out


def indicator(bars, name):
    """The selected indicator on one request's bars, None where the Pine series is na."""
    cl = [b.c for b in bars]
    if name == "SMA":
        return [sum(cl[i - MA_LEN + 1:i + 1]) / MA_LEN if i >= MA_LEN - 1 else None for i in range(len(cl))]
    if name == "EMA":
        alpha, out, prev = 2.0 / (MA_LEN + 1), [], None
        for x in cl:
            prev = x if prev is None else alpha * x + (1 - alpha) * prev
            out.append(prev)
        return out
    if name == "RSI":
        ups = [None] + [max(cl[i] - cl[i - 1], 0.0) for i in range(1, len(cl))]
        downs = [None] + [max(cl[i - 1] - cl[i], 0.0) for i in range(1, len(cl))]
        out = []
        for u, d in zip(rma(ups, RSI_LEN), rma(downs, RSI_LEN)):
            if u is None or d is None:
                out.append(None)
            elif d == 0.0:
                out.append(100.0 if u > 0.0 else None)
            else:
                out.append(100.0 - 100.0 / (1.0 + u / d))
        return out
    if name == "ATR":
        tr = [bars[0].h - bars[0].l] + [max(b.h - b.l, abs(b.h - p.c), abs(b.l - p.c)) for p, b in zip(bars, bars[1:])]
        return rma(tr, MA_LEN)
    # VWAP of hlc3, restarted on the first bar of each day of this request (session.isfirstbar).
    out, pv, vol, day = [], 0.0, 0.0, None
    for b in bars:
        if b.day != day:
            day, pv, vol = b.day, 0.0, 0.0
        pv += (b.h + b.l + b.c) / 3 * b.v
        vol += b.v
        out.append(pv / vol if vol > 0 else None)
    return out


def request(bars, name, open_rule="isfirstbar_regular"):
    """One request: per bar (time, value, close, open time of the day's session).

    open_rule: "isfirstbar_regular" marks the first regular bar of each trading day (the default mode);
    "isfirstbar" marks the first bar of each trading day of this request (the CME RTH mode); "never" is
    session.isfirstbar_regular under a subsession, which the manual says is always false.
    """
    vals = indicator(bars, name)
    out, reg_open, open_day = [], None, None
    for b, v in zip(bars, vals):
        if open_rule != "never" and b.day != open_day and (open_rule == "isfirstbar" or b.regular):
            reg_open, open_day = b.t, b.day
        out.append((b.t, v, b.c, reg_open))
    return out


def merge(chart, req):
    """gaps_on model: on chart bar T after chart bar P, the request's latest bar that opened in (P, T], or None."""
    out, j, prev = [], 0, -math.inf
    for b in chart:
        got = None
        while j < len(req) and req[j][0] <= b.t:
            if req[j][0] > prev:
                got = req[j]
            j += 1
        out.append(got)
        prev = b.t
    return out


def side(name, c, v):
    if name == "RSI":
        return 1 if v > 70 else -1 if v < 30 else 0
    return 1 if c > v else -1 if c < v else 0


def ledger(chart, rth_bars, eth_bars, name, open_rule="isfirstbar_regular"):
    """What the Pine script counts on the chart's confirmed bars."""
    r_on = merge(chart, request(rth_bars, name, open_rule))
    e_on = merge(chart, request(eth_bars, name))
    led = {"data": 0, "eth_only": 0, "times_differ": 0, "other": 0, "n": [0, 0], "sum": [0.0, 0.0], "dis": [0, 0],
           "max": 0.0, "max_t": None, "max_first": False, "last": None, "rows": []}
    for r, e in zip(r_on, e_on):
        if r is None and e is None:
            continue
        led["data"] += 1
        if r is not None and e is not None and r[0] == e[0]:
            if r[1] is None or e[1] is None or (name != "RSI" and r[2] == 0):
                led["other"] += 1
                continue
            diff = e[1] - r[1] if name == "RSI" else (e[1] - r[1]) / abs(r[2]) * 100
            part = 0 if r[3] is not None and r[0] - r[3] < FIRST_HOUR else 1
            s_r, s_e = side(name, r[2], r[1]), side(name, e[2], e[1])
            led["n"][part] += 1
            led["sum"][part] += abs(diff)
            if name != "ATR" and s_r != s_e:
                led["dis"][part] += 1
            if abs(diff) > led["max"]:
                led["max"], led["max_t"], led["max_first"] = abs(diff), r[0], part == 0
            led["last"] = (r[0], r[1], e[1], diff, s_r, s_e)
            led["rows"].append((r[0], r[3], abs(diff), part))
        elif e is not None and r is None:
            led["eth_only"] += 1
        elif r is not None and e is not None:
            led["times_differ"] += 1
        else:
            led["other"] += 1
    return led


def fmt_abs(name, v):
    return "n/a" if v is None else f"{v:.2f} pts" if name == "RSI" else f"{v:.3f}%"


def fmt_share(k, n):
    return f"{100.0 * k / n:.1f}%" if n else "n/a"


def fmt_time(t):
    return "n/a" if t is None else f"day {t // 1440} {t % 1440 // 60:02d}:{t % 60:02d}"


def fmt_side(name, s):
    if name == "ATR":
        return "no side (ATR)"
    if name == "RSI":
        return "above 70" if s == 1 else "below 30" if s == -1 else "30 to 70"
    return "close above" if s == 1 else "close below" if s == -1 else "close on line"


def show(name, led):
    """The Pine table's rows for one indicator."""
    n0, n1 = led["n"]
    n = n0 + n1
    s0, s1 = led["sum"]
    d0, d1 = led["dis"]
    identical = n > 0 and led["max"] == 0
    mean = lambda s, k: s / k if k else None
    label = f"{name} {RSI_LEN if name == 'RSI' else MA_LEN}" if name != "VWAP" else "VWAP hlc3, session anchor"
    print(f"  {label}   {led['data']:,} bars with data")
    print(f"    Bars compared        all {n:,}   first hour {n0:,}   rest {n1:,}")
    if identical:
        print("    Mean |ETH - RTH|     identical")
        print("    Signal disagreement  identical")
        print("    Largest |ETH - RTH|  identical")
    else:
        print(f"    Mean |ETH - RTH|     all {fmt_abs(name, mean(s0 + s1, n))}   first hour {fmt_abs(name, mean(s0, n0))}   "
              f"rest {fmt_abs(name, mean(s1, n1))}")
        if name == "ATR":
            print("    Signal disagreement  n/a for ATR")
        else:
            print(f"    Signal disagreement  all {fmt_share(d0 + d1, n)}   first hour {fmt_share(d0, n0)}   rest {fmt_share(d1, n1)}")
        if n:
            print(f"    Largest |ETH - RTH|  {fmt_abs(name, led['max'])}   bar {fmt_time(led['max_t'])}   "
                  f"{'first hour' if led['max_first'] else 'rest'}")
        else:
            print("    Largest |ETH - RTH|  n/a")
    print(f"    Not compared         ETH only {led['eth_only']:,}   times differ {led['times_differ']:,}   other {led['other']:,}")
    if led["last"]:
        t, rv, ev, diff, s_r, s_e = led["last"]
        dp = 2 if name == "RSI" else 4
        print(f"    Last compared bar    bar {fmt_time(t)}   RTH {rv:.{dp}f}   ETH {ev:.{dp}f}")
        print(f"    Last difference      {'identical' if identical else ('+' if diff > 0 else '') + fmt_abs(name, diff)}   "
              f"RTH {fmt_side(name, s_r)}   ETH {fmt_side(name, s_e)}")


def identities(name, led, tag):
    """The identities the Pine table must satisfy."""
    n0, n1 = led["n"]
    n = n0 + n1
    rows = led["rows"]
    ok_parts = n == len(rows) and n0 == sum(1 for r in rows if r[3] == 0)
    ok_total = led["data"] == n + led["eth_only"] + led["times_differ"] + led["other"]
    ok_mean = n == 0 or abs((led["sum"][0] + led["sum"][1]) / n - sum(r[2] for r in rows) / n) < 1e-12
    weighted = n == 0 or n0 == 0 or n1 == 0 or abs(
        (n0 * (led["sum"][0] / n0) + n1 * (led["sum"][1] / n1)) / n - (led["sum"][0] + led["sum"][1]) / n) < 1e-12
    ok_max = n == 0 or led["max"] >= (led["sum"][0] + led["sum"][1]) / n
    check(f"{tag} {name}: bars compared = first hour + rest, and the bars with data = compared + ETH only + times "
          f"differ + other", ok_parts and ok_total)
    check(f"{tag} {name}: mean |ETH - RTH| of all = the weighted mean of the two parts, and the largest >= the mean",
          ok_mean and weighted and ok_max)


def main():
    bars = make_days(SEED)
    regular = [b for b in bars if b.regular]
    extended_n = len(bars) - len(regular)
    per_day = (POST_END - PRE_START) // BAR_MIN
    print(f"Synthetic days: {DAYS} days of {BAR_MIN}-minute bars, seed {SEED}, {per_day} bars a day "
          f"(22 pre-market, 26 regular, 16 post-market); SMA, EMA and ATR length {MA_LEN}, RSI length {RSI_LEN}\n")

    print("(a) Extended bars, ETH chart (the chart shows every bar)")
    eth_chart = {}
    for name in INDICATORS:
        eth_chart[name] = ledger(bars, regular, bars, name)
        show(name, eth_chart[name])
    print()
    for name in INDICATORS:
        led = eth_chart[name]
        identities(name, led, "(a)")
        check(f"(a) {name}: drift exists (largest |ETH - RTH| > 0)", led["max"] > 0)
        m0, m1 = led["sum"][0] / led["n"][0], led["sum"][1] / led["n"][1]
        check(f"(a) {name}: largest after the open: mean |ETH - RTH| in the first hour > in the rest "
              f"({fmt_abs(name, m0)} vs {fmt_abs(name, m1)})", m0 > m1)
        check(f"(a) {name}: the largest |ETH - RTH| is on a first-hour bar ({fmt_time(led['max_t'])})", led["max_first"])
        check(f"(a) {name}: ETH only = the {extended_n:,} extended bars, and every compared bar is a regular bar",
              led["eth_only"] == extended_n and all((t % 1440) >= REG_START and (t % 1440) < REG_END for t, _, _, _ in led["rows"]))

    # Drift only from the extra bars: the regular bars are the same bars in both requests, and once the SMA
    # window holds only today's regular bars in both requests the SMA difference vanishes.
    by_t = {b.t: b.key() for b in bars}
    check("(a) every regular bar has the same time and OHLCV in both requests", all(by_t[b.t] == b.key() for b in regular))
    late = [r for r in eth_chart["SMA"]["rows"] if (r[0] - r[1]) // BAR_MIN >= MA_LEN - 1]
    check(f"(a) SMA: |ETH - RTH| < 1e-9% on all {len(late):,} compared bars whose {MA_LEN}-bar window holds only "
          f"the day's regular bars", len(late) > 0 and all(r[2] < 1e-9 for r in late))
    print()

    print("(b) Same requests, RTH chart (the chart shows the regular bars only)")
    rth_chart = {}
    for name in INDICATORS:
        rth_chart[name] = ledger(regular, regular, bars, name)
        show(name, rth_chart[name])
    print()
    for name in INDICATORS:
        a, b = eth_chart[name], rth_chart[name]
        identities(name, b, "(b)")
        check(f"(b) {name}: same compared bars and same figures as on the ETH chart, and ETH only = 0",
              a["rows"] == b["rows"] and a["dis"] == b["dis"] and a["max"] == b["max"] and b["eth_only"] == 0)
    print()

    print("(c) No extended bars: both requests return the same bars (one session in the data)")
    single = {}
    for name in INDICATORS:
        single[name] = ledger(regular, regular, regular, name)
        show(name, single[name])
    print()
    for name in INDICATORS:
        led = single[name]
        identities(name, led, "(c)")
        check(f"(c) {name}: zero drift: |ETH - RTH| = 0 on every compared bar, so the table shows 'identical'",
              led["n"][0] + led["n"][1] > 0 and led["max"] == 0 and led["dis"] == [0, 0])
    print()

    print("(d) 1-hour bars: extended bars from 04:00 on the hour, regular bars from 09:30")
    eth_1h = aggregate(bars, PRE_START, 60)
    reg_1h = aggregate(regular, REG_START, 60)
    for chart_name, chart in (("ETH chart", eth_1h), ("RTH chart", reg_1h)):
        led = ledger(chart, reg_1h, eth_1h, "EMA")
        print(f"  {chart_name}: bars with data {led['data']:,}, compared {led['n'][0] + led['n'][1]:,}, "
              f"ETH only {led['eth_only']:,}, times differ {led['times_differ']:,}, other {led['other']:,}")
        identities("EMA", led, f"(d) {chart_name}")
        check(f"(d) {chart_name}: no bar compared, and the bars with a different time are counted as 'times differ'",
              led["n"] == [0, 0] and led["times_differ"] > 0)
    print()

    print("(e) CME group futures, Central Time, ETH chart (the default on futures)")
    cme = make_cme_days(SEED)
    cme_rth = [b for b in cme if b.regular]
    cme_ext_n = len(cme) - len(cme_rth)
    # Default mode: the regular request returns the default session, the full one, so its first regular bar of the
    # day is the 17:00 bar, the first bar of the trading day.
    print("  Default mode: the regular request returns the default session, the full one, like the extended request")
    default_mode = {name: ledger(cme, cme, cme, name, "isfirstbar") for name in INDICATORS}
    show("EMA", default_mode["EMA"])
    print("  CME RTH mode: the regular request returns the us_regular subsession")
    cme_mode = {}
    for name in INDICATORS:
        cme_mode[name] = ledger(cme, cme_rth, cme, name, "isfirstbar")
        show(name, cme_mode[name])
    print()
    for name in INDICATORS:
        check(f"(e) default mode {name}: identical on every compared bar (the case for the futures hint)",
              default_mode[name]["max"] == 0 and default_mode[name]["n"][0] + default_mode[name]["n"][1] > 0)
    for name in INDICATORS:
        led = cme_mode[name]
        identities(name, led, "(e) CME RTH mode")
        m0, m1 = led["sum"][0] / led["n"][0], led["sum"][1] / led["n"][1]
        mins = [t % 1440 for t, _, _, _ in led["rows"]]
        first = [r for r in led["rows"] if r[3] == 0]
        check(f"(e) CME RTH mode {name}: drift exists, first-hour mean above the rest ({fmt_abs(name, m0)} vs "
              f"{fmt_abs(name, m1)}), largest on a first-hour bar", led["max"] > 0 and m0 > m1 and led["max_first"])
        check(f"(e) CME RTH mode {name}: every compared bar opens 08:30-15:00, the first hour is 08:30-09:15, and ETH "
              f"only = the {cme_ext_n:,} bars outside RTH",
              all(CME_RTH_START <= m < CME_RTH_END for m in mins)
              and all(CME_RTH_START <= t % 1440 < CME_RTH_START + FIRST_HOUR for t, _, _, _ in first)
              and len(first) == sum(1 for m in mins if m < CME_RTH_START + FIRST_HOUR)
              and led["eth_only"] == cme_ext_n)
    never = ledger(cme, cme_rth, cme, "EMA", "never")
    check("(e) with session.isfirstbar_regular (always false under a subsession) no bar would be in the first hour, "
          f"which is why the CME RTH mode uses session.isfirstbar (first hour {never['n'][0]} vs "
          f"{cme_mode['EMA']['n'][0]:,})", never["n"][0] == 0 and cme_mode["EMA"]["n"][0] == 4 * DAYS)
    print()

    # The same checks of (a) on 20 other seeds, as one line per indicator.
    print("Across 20 other seeds (1-20), ETH chart:")
    seeds = [make_days(s) for s in range(1, 21)]
    for name in INDICATORS:
        first_mean = first_max = 0
        for b2 in seeds:
            led = ledger(b2, [b for b in b2 if b.regular], b2, name)
            first_mean += led["sum"][0] / led["n"][0] > led["sum"][1] / led["n"][1]
            first_max += led["max_first"]
        print(f"  {name}: first-hour mean above the rest on {first_mean}/20 seeds, largest on a first-hour bar on {first_max}/20")
        check(f"{name}: first-hour mean above the rest on every seed", first_mean == 20)
    print()

    print("Expected sign: with extended bars every indicator drifts, most in the first hour of the regular session, "
          "and the SMA drift vanishes once its window holds only the day's regular bars; without extended bars the "
          "drift is zero; with no shared bar time nothing is compared; on CME futures the default mode is identical "
          "and the CME RTH mode drifts most in the first hour after 08:30.")
    print(f"{len(FAILURES)} check(s) failed." if FAILURES else "All checks PASS.")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
