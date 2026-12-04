# RTH vs ETH Indicator Drift

Open-source TradingView indicator (Pine Script v6) that computes the same indicator twice for the chart symbol, once on its regular-session bars (RTH) and once on its extended-session bars (ETH, pre- and post-market included), and measures how far apart the two results are on the bars both sessions share, and how often they give a different signal, in the first hour of the regular session and after it. A CME RTH mode does the same for CME group futures, whose RTH is a subsession.

Published on TradingView (2026-11-29): <https://www.tradingview.com/script/HB0sAfnh-RTH-vs-ETH-How-Far-Your-Indicator-Drifts-GuilleMustafa/>

## What it measures

An EMA, an RSI or a VWAP on a US stock reads differently with extended hours on and off: with them on, the pre- and post-market bars are part of the indicator's history. A level, an alert or a backtest made with one setting is often read with the other. The indicator puts a number on the difference for one symbol, timeframe and indicator:

1. **Two requests.** `request.security(ticker.modify(syminfo.tickerid, session.regular), timeframe.period, ...)` and the same call with `session.extended` (the code passes `baseId`, which is `syminfo.tickerid` on a standard chart; see the last bullet of Counting rules for the others). With Regular session set to CME RTH, the regular request uses the session name `"us_regular"` instead of `session.regular`. Both calls use `gaps = barmerge.gaps_on` and `lookahead = barmerge.lookahead_off`, at global scope. With gaps on, a request returns `na` on the chart bars where its session printed no new bar: on an ETH chart the regular request is `na` on the pre- and post-market bars.
2. **The indicator is computed inside each request.** The expression is a function that computes `ta.sma(close, length)`, `ta.ema(close, length)`, `ta.rsi(close, rsiLength)`, `ta.atr(length)` and `ta.vwap(hlc3, session.isfirstbar)` on every bar of the requested session and returns the selected one, together with the bar's `time` and its `close`. The regular request also returns the open time of its day's session: the `time` of the bar where `session.isfirstbar_regular` is true in the default mode, and where `session.isfirstbar` is true in the CME RTH mode, because the manual says `session.isfirstbar_regular` "is always false when the ticker is configured to use a subsession". On 15 minutes, at 09:30, the 20-bar window of the regular request reaches back into the previous afternoon; the window of the extended request holds the pre-market bars. The VWAP restarts on the first bar of the session in each request: the first regular bar in the regular one, the first pre-market bar in the extended one.
3. **Compared on the shared bars only.** On a confirmed chart bar the two results are compared when both requests returned a bar with the same `time`, both values and both closes exist, and, for a percentage, the regular close is not zero. On a US stock, on a timeframe where the bars of both sessions open at the same times, those are the regular bars, on an RTH chart and on an ETH chart alike. The difference is ETH minus RTH: as a percentage of the regular request's close for SMA, EMA, VWAP and ATR, in RSI points for the RSI.
4. **Signal.** For SMA, EMA and VWAP the side is the close above, below or on the line; for the RSI it is the zone: above 70, below 30, or 30 to 70. Each request's side uses its own close and value. A disagreement is a compared bar where the two sides differ. The ATR has no side and no disagreement count.
5. **Split.** A compared bar is in the first hour when it opens less than 60 minutes after its day's regular open; the other compared bars are the rest.
6. **Reports.** On the last bar: bars compared, mean |ETH - RTH| and signal disagreement for all compared bars, the first hour and the rest; the largest |ETH - RTH| with its bar time and part; the bars not compared, by reason; the last compared bar with both values, the difference and both sides.

Why the bar times must match: a request merges its bars onto the chart's bars, and the bars of two sessions do not always open at the same times. The Pine user manual's Sessions page notes that on an hourly chart the regular and extended closes differ "because the regular session starts at 09:30 and not on the hour". A plain bar-by-bar comparison would then pair a 09:30-10:30 bar with a 09:00-10:00 bar. Bars with different times are counted as "times differ" and never compared.

A symbol with one session: when both requests return the same bars (crypto pairs, which trade around the clock, or any symbol without extended data in TradingView), the two results are the same on every compared bar and the table shows "identical" and a note instead of differences. The note says that the two requests returned the same values; it adds a hint on futures in the default mode, and in the CME RTH mode it says that the symbol may have no `us_regular` session.

CME futures: by the Pine user manual their default session, `session.regular`, is the full electronic session (ETH), and the reduced 08:30-15:15 CT session that the chart calls RTH is a subsession named `"us_regular"`. The manual says most US futures name their sessions `"regular"` and `"us_regular"`, and that a named session the symbol lacks falls back to the default session, so on them `session.extended` is expected to return the full session too. In the default mode both requests are then expected to return the full session, and the table to show the identical note. Set Regular session to CME RTH (us_regular) on futures and continuous futures from COMEX, CME, NYMEX and CBOT, which are the exchanges the help center lists for RTH: the regular request then returns the 08:30-15:15 CT bars, the extended one the full session, and the first hour is 08:30-09:30 CT. RTH on these futures exists on intraday timeframes only.

## Counting rules

The counters update only on confirmed bars (`barstate.isconfirmed`) of an intraday chart of a standard type. Each such bar where at least one request printed is a bar with data, and goes to exactly one class:

1. **Compared.** Both requests printed, with the same bar time, and the values exist (see 3. above). The bar adds |ETH - RTH| to its part (first hour or rest), adds a disagreement when the sides differ (not for the ATR), replaces the largest difference when it is larger (a tie keeps the earlier bar), and becomes the last compared bar.
2. **ETH only.** Only the extended request printed: a pre- or post-market bar on an ETH chart.
3. **Times differ.** Both printed, with different bar times.
4. **Other.** Only the regular request printed, or the times match but a value is still `na`: the indicator's warm-up in one of the sessions, or a VWAP on a symbol without volume.

Consequences:

- On an RTH chart the extended request's pre- and post-market bars have no chart bar, so "ETH only" stays at 0; they are still in the extended indicator's history, because the request computes on its own bars. A given bar gets the same two values on an RTH and on an ETH chart once both requests have enough history behind it (the simulation checks this in block (b)); the totals differ with the dates each chart loads.
- The realtime bar is never in the counts until it confirms. Both requests use the chart timeframe and `lookahead_off`. On realtime bars `request.security` recalculates on each update, so a live pre- or post-market bar may land in "times differ" until the chart reloads; the statistics use compared bars only and are unaffected.
- On daily and higher timeframes, and on Heikin Ashi, Renko, Kagi, Line break, Point & figure and Range charts, the table shows a note and nothing is counted. The requests still run, as Pine requires `request.security` at global scope; off a standard chart the ticker goes through `ticker.standard` first, which strips the chart-type modifier so the requests stay valid. On a standard chart the ticker id is used as is: `ticker.standard` would also strip its other settings.

## Statistics

- Difference on a compared bar: `ETH - RTH` in RSI points for the RSI; `(ETH - RTH) / |regular close| * 100` for SMA, EMA, VWAP and ATR. Shown with three decimals in percent, two in points.
- Mean |ETH - RTH| of a part = sum of |difference| / bars compared in that part; "all" = (sum of both parts) / (bars of both parts), the weighted mean of the two parts.
- Signal disagreement of a part = disagreements / bars compared in that part, in percent with one decimal.
- "identical" when at least one bar was compared and the largest |ETH - RTH| is exactly 0.

## Settings

| Input | Default | Meaning |
| --- | --- | --- |
| Indicator | EMA | SMA, EMA, RSI, ATR or VWAP, computed inside each request. |
| Length (SMA, EMA, ATR) | 20 | Bars in the SMA, EMA and ATR, counted by each request on its own bars; 2 at least, since a length of 1 equals the close in both sessions. |
| RSI length | 14 | Length of `ta.rsi(close, length)`; the zones are fixed at 70 and 30. |
| Regular session | Default (session.regular) | Session of the regular request: the instrument's default session, or CME RTH (`"us_regular"`) for COMEX, CME, NYMEX and CBOT futures. The extended request uses `session.extended` in both modes. |
| Table position | Bottom right | Four corners. |
| Table text size | Small | Tiny, Small or Normal. |

The VWAP has no length: its source is `hlc3` and it restarts on the first bar of each request's session.

Why the default is session.regular rather than an automatic switch on futures: `syminfo.type` tells futures apart, but the manual names other subsessions on other futures (`"xetr_regular"` and `"fwb_regular"` on FDAX1!), and a missing session name falls back silently to the default one. Stocks keep their behavior, and on CME group futures the user picks the mode; the identical note on futures in the default mode says where to find it.

## How to read the table

| Row | Meaning |
| --- | --- |
| Header | Symbol, timeframe, indicator, the regular request's session (`session.regular` or `us_regular`), the chart's own session (`syminfo.session`) and the bars with data. |
| Bars compared | All, first hour, rest. |
| Mean \|ETH - RTH\| | In % of the close, or in RSI points; all, first hour, rest. |
| Signal disagreement | Share of compared bars where the two sides differ; "n/a for ATR" on the ATR. |
| Largest \|ETH - RTH\| | Value, open time of its bar, part of the session. |
| Not compared | ETH only, times differ, other. |
| Last compared bar | Open time, RTH value, ETH value, for a hand check. |
| Last difference | ETH minus RTH with its sign, and the side of each request. |
| Note | Why there is nothing to compare, the identical note, or how to read the sign. |

The footer reminds that the numbers are counts on confirmed bars and names the timezone of the dates (`syminfo.timezone`).

## Files

- `rth_vs_eth_drift.pine`: the indicator.
- `TRADINGVIEW_PUBLICATION.md`: title, description text and checklist for publishing.
- `tools/simulate_session_drift.py`: standard-library Python simulation (`python -I tools/simulate_session_drift.py`). It builds 60 synthetic days of 15-minute bars with a pre-market (04:00-09:30), a regular session (09:30-16:00) and a post-market (16:00-20:00) from one seeded walk, computes the five indicators the way the reference describes the `ta.*` functions on a regular-only bar list and on the full list, applies the script's comparison rules, and prints the table rows and PASS/FAIL checks: drift with extended bars, larger in the first hour; drift only from the extra bars (the regular bars are the same in both lists, and the SMA difference vanishes once its window holds only the day's regular bars); the same figures on an RTH chart; zero drift without extended bars; nothing compared on 1-hour bars, where the bar times differ; CME-like futures days (17:00-16:00 CT with an 08:30-15:15 RTH subsession), identical in the default mode and drifting in the CME RTH mode, with the first hour found by `session.isfirstbar` (the `session.isfirstbar_regular` variant, always false under a subsession, would leave the first hour empty); and the table's identities. The exit code is 1 when a check fails.
- `LICENSE`: MIT.

## Check it yourself

1. Add the indicator to NASDAQ:AAPL on 15 minutes from the Pine Editor and confirm it compiles without errors or warnings.
2. Check the identities: bars with data (header) = bars compared + ETH only + times differ + other; bars compared "all" = first hour + rest; the "all" mean lies between the first-hour and the rest means; the largest |ETH - RTH| is at least every mean.
3. Hand check the last compared bar: add the built-in EMA with length 20 and source close, turn extended hours off and read its value at the bar time of the "Last compared bar" row; it should match "RTH" up to the tick rounding. Turn extended hours on; it should match "ETH". If both differ from the table by the same ratio, check the chart's dividend adjustment: the requests take the instrument's default adjustment (see Limitations).
4. Switch the chart between extended hours on and off: "ETH only" is above 0 with them on and 0 with them off; "chart session" in the header follows the switch.
5. Set the timeframe to 1 hour: no bar compared, "times differ" above 0, and the note about bar times. Set it to 1D: the "Use an intraday chart" note. Set it back to 15 minutes.
6. Open BINANCE:BTCUSDT on 15 minutes: the identical note.
7. Open CME_MINI:ES1! on 15 minutes with extended hours on (the default on futures). In the default mode: the identical note with the hint to set Regular session to CME RTH. With CME RTH (us_regular): the compared bars open from 08:30 to 15:00 CT (09:30 to 16:00 New York; the session ends at 15:15 CT), the dates in the table are in the exchange time the footer names, the first hour holds the 08:30-09:15 bars (4 of the 27 RTH bars a day), "ETH only" counts the bars outside RTH, and the differences are not zero.
8. Compare with `tools/simulate_session_drift.py`. The data are synthetic, so the numbers will differ from a real chart; what should carry over is the shape: every indicator drifts, the first hour drifts most, the SMA difference falls to zero later in the session, and a single session gives "identical". Output on 2026-10-14 (99 checks, all PASS; the RTH-chart block (b), four of the five indicators of block (c), three of the five of block (e) and most PASS lines are cut here):

```
Synthetic days: 60 days of 15-minute bars, seed 7, 64 bars a day (22 pre-market, 26 regular, 16 post-market); SMA, EMA and ATR length 20, RSI length 14

(a) Extended bars, ETH chart (the chart shows every bar)
  SMA 20   3,840 bars with data
    Bars compared        all 1,541   first hour 236   rest 1,305
    Mean |ETH - RTH|     all 0.292%   first hour 0.671%   rest 0.224%
    Signal disagreement  all 18.3%   first hour 29.2%   rest 16.3%
    Largest |ETH - RTH|  2.452%   bar day 40 09:30   first hour
    Not compared         ETH only 2,280   times differ 0   other 19
    Last compared bar    bar day 59 15:45   RTH 102.3902   ETH 102.3902
    Last difference      0.000%   RTH close above   ETH close above
  EMA 20   3,840 bars with data
    Bars compared        all 1,560   first hour 240   rest 1,320
    Mean |ETH - RTH|     all 0.245%   first hour 0.568%   rest 0.187%
    Signal disagreement  all 18.9%   first hour 27.5%   rest 17.3%
    Largest |ETH - RTH|  2.145%   bar day 40 09:30   first hour
    Not compared         ETH only 2,280   times differ 0   other 0
    Last compared bar    bar day 59 15:45   RTH 102.6063   ETH 102.4655
    Last difference      -0.137%   RTH close above   ETH close above
  RSI 14   3,840 bars with data
    Bars compared        all 1,546   first hour 236   rest 1,310
    Mean |ETH - RTH|     all 5.49 pts   first hour 9.04 pts   rest 4.85 pts
    Signal disagreement  all 6.7%   first hour 19.1%   rest 4.5%
    Largest |ETH - RTH|  29.62 pts   bar day 47 09:30   first hour
    Not compared         ETH only 2,280   times differ 0   other 14
    Last compared bar    bar day 59 15:45   RTH 60.87   ETH 71.45
    Last difference      +10.58 pts   RTH 30 to 70   ETH above 70
  ATR 20   3,840 bars with data
    Bars compared        all 1,541   first hour 236   rest 1,305
    Mean |ETH - RTH|     all 0.035%   first hour 0.057%   rest 0.031%
    Signal disagreement  n/a for ATR
    Largest |ETH - RTH|  0.197%   bar day 29 09:30   first hour
    Not compared         ETH only 2,280   times differ 0   other 19
    Last compared bar    bar day 59 15:45   RTH 0.2601   ETH 0.2185
    Last difference      -0.040%   RTH no side (ATR)   ETH no side (ATR)
  VWAP hlc3, session anchor   3,840 bars with data
    Bars compared        all 1,560   first hour 240   rest 1,320
    Mean |ETH - RTH|     all 0.040%   first hour 0.100%   rest 0.029%
    Signal disagreement  all 5.1%   first hour 21.2%   rest 2.2%
    Largest |ETH - RTH|  0.684%   bar day 6 09:30   first hour
    Not compared         ETH only 2,280   times differ 0   other 0
    Last compared bar    bar day 59 15:45   RTH 102.2314   ETH 102.2121
    Last difference      -0.019%   RTH close above   ETH close above

  PASS  (a) SMA: |ETH - RTH| < 1e-9% on all 420 compared bars whose 20-bar window holds only the day's regular bars

(c) No extended bars: both requests return the same bars (one session in the data)
  EMA 20   1,560 bars with data
    Bars compared        all 1,560   first hour 240   rest 1,320
    Mean |ETH - RTH|     identical
    Signal disagreement  identical
    Largest |ETH - RTH|  identical
    Not compared         ETH only 0   times differ 0   other 0
    Last compared bar    bar day 59 15:45   RTH 102.6063   ETH 102.6063
    Last difference      identical   RTH close above   ETH close above

(d) 1-hour bars: extended bars from 04:00 on the hour, regular bars from 09:30
  ETH chart: bars with data 960, compared 0, ETH only 540, times differ 420, other 0
  RTH chart: bars with data 420, compared 0, ETH only 0, times differ 420, other 0

(e) CME group futures, Central Time, ETH chart (the default on futures)
  Default mode: the regular request returns the default session, the full one, like the extended request
  EMA 20   5,520 bars with data
    Bars compared        all 5,520   first hour 240   rest 5,280
    Mean |ETH - RTH|     identical
    Signal disagreement  identical
    Largest |ETH - RTH|  identical
    Not compared         ETH only 0   times differ 0   other 0
    Last compared bar    bar day 59 15:45   RTH 87.2563   ETH 87.2563
    Last difference      identical   RTH close above   ETH close above
  CME RTH mode: the regular request returns the us_regular subsession
  EMA 20   5,520 bars with data
    Bars compared        all 1,620   first hour 240   rest 1,380
    Mean |ETH - RTH|     all 0.317%   first hour 0.758%   rest 0.241%
    Signal disagreement  all 19.6%   first hour 32.5%   rest 17.3%
    Largest |ETH - RTH|  3.722%   bar day 52 08:30   first hour
    Not compared         ETH only 3,900   times differ 0   other 0
    Last compared bar    bar day 59 15:00   RTH 87.1973   ETH 87.0867
    Last difference      -0.126%   RTH close above   ETH close above
  VWAP hlc3, session anchor   5,520 bars with data
    Bars compared        all 1,620   first hour 240   rest 1,380
    Mean |ETH - RTH|     all 0.232%   first hour 0.419%   rest 0.200%
    Signal disagreement  all 16.5%   first hour 38.3%   rest 12.7%
    Largest |ETH - RTH|  1.815%   bar day 52 08:30   first hour
    Not compared         ETH only 3,900   times differ 0   other 0
    Last compared bar    bar day 59 15:00   RTH 86.8257   ETH 87.1170
    Last difference      +0.333%   RTH close above   ETH close above
  PASS  (e) with session.isfirstbar_regular (always false under a subsession) no bar would be in the first hour, which is why the CME RTH mode uses session.isfirstbar (first hour 0 vs 240)

Across 20 other seeds (1-20), ETH chart:
  SMA: first-hour mean above the rest on 20/20 seeds, largest on a first-hour bar on 20/20
  EMA: first-hour mean above the rest on 20/20 seeds, largest on a first-hour bar on 20/20
  RSI: first-hour mean above the rest on 20/20 seeds, largest on a first-hour bar on 20/20
  ATR: first-hour mean above the rest on 20/20 seeds, largest on a first-hour bar on 20/20
  VWAP: first-hour mean above the rest on 20/20 seeds, largest on a first-hour bar on 20/20

Expected sign: with extended bars every indicator drifts, most in the first hour of the regular session, and the SMA drift vanishes once its window holds only the day's regular bars; without extended bars the drift is zero; with no shared bar time nothing is compared; on CME futures the default mode is identical and the CME RTH mode drifts most in the first hour after 08:30.
All checks PASS.
```

Three things to notice in the output. The largest difference sits on a first-hour bar for every indicator on all 21 seeds, and on a 09:30 bar on seed 7: the open is where the two histories differ most, the regular one ending at yesterday's 15:45 close and the extended one at this morning's 09:15 close. The SMA's last difference is exactly 0: by 15:45 its 20-bar window holds only the day's regular bars in both requests, while the EMA, RSI and ATR still carry part of the overnight bars at the close of the session. The signal disagreement of the SMA and the EMA is high on this walk (about one bar in five) because a close near the line changes side with a small shift of the line, and on a random walk many closes are near it.

## Limitations

- Two requests: the regular one (`session.regular`, or `"us_regular"` in the CME RTH mode) and `session.extended`. The overnight session that TradingView shows as "24h" on some US stocks and other subsessions (such as `"xetr_regular"` on FDAX1!) are not requested. On a symbol without `"us_regular"`, the CME RTH mode falls back to the default session and shows the identical note.
- The drift depends on the indicator and its length: the SMA difference vanishes once its window holds only the day's regular bars, the EMA, RSI and ATR carry the extended bars for longer, and the session VWAP of the extended request carries the pre-market volume all day.
- The reference says that an adjustment not given to `ticker.modify` takes the instrument's default, so both requests get the same adjustment, which may differ from a dividend-adjusted chart's; the comparison between the two requests is unaffected.
- Percentages use the regular request's close of the same bar. The RSI zones (70 and 30) and the first hour (60 minutes) are fixed.
- The first hour follows `session.isfirstbar_regular` in the regular request, or `session.isfirstbar` in the CME RTH mode; before the first open in the loaded data, a compared bar counts as the rest.
- Only bars loaded on the chart are counted, so history depth, symbol and timeframe change every number. Each request may load a different number of bars; a warm-up difference at the start of the history ends up in "other" or in the first days' differences.
- It reports counts, not a trading rule. Not financial advice.
- The script has not been compiled outside TradingView; compile it in the Pine Editor before relying on it.

## Pine API notes

What the Pine Script v6 reference, the user manual and the TradingView help center say about what the script relies on, read on 2026-10-14 (reference through the context7 index of the official reference, `/websites/tradingview_pine-script-reference_v6`, and its mirror `/lmerynda/pine-script-doc-v6`; manual and help pages fetched from tradingview.com):

- `ticker.modify(tickerid, session, adjustment, backadjustment, settlement_as_close) → simple string` (also a series overload), reference: `session` takes `session.regular` or `session.extended`; "If session is not given, then syminfo.session value is used"; "If adjustment is not given, then default adjustment value is used (can be different depending on particular instrument)"; `backadjustment` defaults to `backadjustment.inherit`. Returns a ticker id "that can be supplied to request.security() function". The user manual (Other timeframes and data) adds that it "constructs a modified form of a specified tickerid with additional session and adjustment settings".
- `session.regular`, `session.extended`, `syminfo.session`, user manual, Chart information (https://www.tradingview.com/pine-script-docs/concepts/chart-information/): `session.regular` "Stores the string for the instrument's default trading session"; "on the charts for US equities, the string typically corresponds to regular trading hours (RTH). By contrast, on the charts for several futures contracts, it corresponds to electronic trading hours (ETH) because ETH is enabled by default"; `session.extended` "includes data from pre- and post-market hours"; `syminfo.session` holds "us_regular" "on a CME futures chart that uses the RTH session"; "On timeframes higher than or equal to 1D, the values of syminfo.session and session.regular are always equal."
- Sessions, user manual (https://www.tradingview.com/pine-script-docs/concepts/sessions/): the example that requests the regular and the extended close with `barmerge.gaps_on` "returns na for chart bars outside the regular trading session"; on an hourly chart the two closes differ "because the regular session starts at 09:30 and not on the hour"; on ES1! with regular hours selected "the active session is `us_regular`, not `regular`", and for most futures "the longer, electronic session 'ETH' is considered the default".
- `request.security(symbol, timeframe, expression, gaps, lookahead, ...)`, reference: "With barmerge.gaps_on a value only appears on the current chart bar when it first becomes available from the function's context, otherwise na is returned"; the default is `gaps_off`; the reference example "sends the `sma` calculation for execution in the context of the 'AAPL' symbol", returns a user-defined function that keeps a `var` across bars, and returns a tuple from one call. User manual (Requestable data): `request.security(syminfo.tickerid, "1D", ta.sma(ohlc4, 20))` "calculates the value of ta.sma(ohlc4, 20) on the current symbol's data from the daily timeframe", whereas `ta.sma()` applied to a requested series calculates "over 20 chart bars". Historical and realtime behavior: the function "only returns new historical values when it confirms a bar in its specified context"; on realtime bars "it returns recalculated values on each chart bar". `barstate.isconfirmed` remarks: "It is NOT recommended to use barstate.isconfirmed in request.security() expression"; the script uses it only outside the requests.
- Named sessions, user manual, Sessions and Chart information: "A script can create a ticker that uses a specific session by using ticker.new() or ticker.modify()"; the Sessions page builds `ticker.new(syminfo.prefix, syminfo.ticker, "us_regular")`, and the Chart information page says the `syminfo.session` string (such as `"us_regular"` or `"24h"`) can be passed "to the session parameter of the ticker.new() or ticker.modify() functions"; "most US futures symbols use `"regular"` and `"us_regular"` as their session names"; "If a script attempts to retrieve data using a named session that does not exist for that symbol, the default session is used instead." The reference entry of `ticker.modify` lists only `session.regular` and `session.extended` as values of `session`; the CME RTH mode relies on the manual.
- `session.isfirstbar` (series bool), reference: "Returns true if the current bar is the first bar of the day's session ... If extended session information is used, only returns true on the first bar of the pre-market bars." `session.isfirstbar_regular`: "Returns true on the first regular session bar of the day ... The result is the same whether extended session information is used or not." The manual adds that it "is always false when the ticker is configured to use a subsession".
- `ta.vwap(source, anchor) → series float`, reference: the anchor is "The condition that triggers the reset of VWAP calculations"; its default "is equivalent to timeframe.change() with '1D'"; "Calculations only begin the first time the anchor condition becomes true. Until then, the function returns na." The script passes `session.isfirstbar`, evaluated inside each request.
- `ta.sma`: "the sum of last y values of x, divided by y"; `ta.ema`: alpha = 2 / (length + 1), and the reference's equivalent seeds with the first value (`na(sum[1]) ? src : ...`); `ta.rma`: alpha = 1 / length, seeded with `ta.sma(src, length)`; `ta.rsi`: "calculated using the ta.rma() of upward and downward changes of source over the last length bars"; `ta.atr(length)`: "returns the RMA of true range. True range is max(high - low, abs(high - close[1]), abs(low - close[1]))", with `high - low` on the first bar in the reference's equivalent. The simulation implements these.
- `ticker.standard(symbol)` and `chart.is_standard`: `chart.is_standard` "Returns true if the chart type is not one of the following: Renko, Kagi, Line break, Point & figure, Range, Heikin Ashi"; `ticker.standard` creates a ticker "unaffected by modifiers like extended session, dividend adjustment, currency conversion" (as read for heikin-ashi-fill-gap), which is why it is used only off a standard chart and in the table header.
- `timeframe.isintraday` (simple bool): "Returns true if current resolution is an intraday (minutes or seconds) resolution". `str.format_time(time, format, timezone)`: the timezone defaults to `syminfo.timezone`. `str.tostring(value, format.mintick)`: rounds "to the nearest value that can be divided by syminfo.mintick". `chart.fg_color`: "a color providing optimal contrast with chart.bg_color".
- Help center, Regular and Electronic trading hours for CME futures (https://www.tradingview.com/support/solutions/43000670909-regular-and-electronic-trading-hours-for-cme-futures/) and the blog post of 10 Jan 2022 (https://www.tradingview.com/blog/en/regular-trading-hours-for-cme-futures-28648/): ETH "is the main full session for the instrument"; RTH "is a reduced session that displays data between 08:30-15:15 CT"; futures and continuous futures from COMEX, CME, NYMEX and CBOT only; it "affects the data only in intraday timeframes".
- Help center, I want to access Extended Hours data (https://www.tradingview.com/support/solutions/43000502023-i-want-to-access-extended-hours-data/): "You can display the Extended Hours data on intraday charts"; the ETH option is in the bottom right corner or the Symbol tab of the settings; "If no Extended Hours data for the symbol is available, the ETH button will not be shown". Blog, Overnight session (https://www.tradingview.com/blog/en/overnight-session-59441/): "Daily and higher timeframes continue to follow the main exchange session".
- Not stated in the pages read: how `request.security` places a same-timeframe bar of another session on a chart bar with a different open time. The script does not depend on it: it compares only bars with equal times. Also not stated: whether `ticker.modify` keeps or resets an adjustment carried by the ticker id; both requests are built the same way, so the comparison does not depend on it either. Nor whether `session.isfirstbar` inside a `"us_regular"` request marks the first RTH bar; the session definition says it marks "the first bar of the day's session", and the CME control of the checklist shows it on screen.

## License

MIT. See `LICENSE`.
