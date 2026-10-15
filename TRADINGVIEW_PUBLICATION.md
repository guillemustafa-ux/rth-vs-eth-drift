# RTH vs ETH: How Far Your Indicator Moves with the Session

Description to paste as is (between the rules):

---
WHAT IT DOES
An EMA, an RSI or a VWAP reads differently with extended hours on and off: with them on, the pre- and post-market bars are part of the indicator's history. This script requests the chart symbol twice, once with its regular session (RTH) and once with its extended session (ETH), computes the selected indicator inside each request on that session's own bars, and compares the two results on the bars both sessions share. The table shows how far apart they are, on average and at most, and how often their signals differ, in the first hour of the regular session and after it. A CME RTH mode does the same for futures from COMEX, CME, NYMEX and CBOT, whose 08:30-15:15 CT session is a subsession of the full electronic one.

WHAT IS ORIGINAL HERE
Switching the chart between RTH and ETH shows one version at a time; this script holds both on the same bars. Three choices keep the count honest. The indicator is computed inside each request, so the regular version is built from regular bars and the extended version keeps the extra bars even on a chart that hides them. Bars are compared only when both requests printed a bar with the same open time: on a 1 hour chart the regular bars of a US stock open at 09:30 and the extended ones on the hour, and a plain bar-by-bar comparison would pair different bars. And when the two requests return the same values, as on a crypto pair, the table says so instead of printing zeros.

HOW IT IS MEASURED
- Requests: ticker.modify(syminfo.tickerid, session.regular), or the session "us_regular" in the CME RTH mode, and the same with session.extended, on the chart timeframe, with gaps on and lookahead off, at global scope.
- Indicator, computed inside each request: SMA or EMA of the close (length 20 by default), RSI of the close (14), ATR (20), or a VWAP of hlc3 that restarts on the first bar of each request's session. EMA is the default.
- Compared bars: both requests printed, same bar time, both values present.
- Difference: ETH minus RTH, as a percentage of the regular close, in points for the RSI.
- Signal: the close above or below the line for SMA, EMA and VWAP; the RSI zone, above 70, below 30 or between. The ATR has no signal.
- First hour: compared bars that open less than 60 minutes after the day's regular open.
- Counters move only on confirmed bars.

HOW TO USE IT
1. Pick the indicator and length you use, on the timeframe you trade. On CME group futures set Regular session to CME RTH.
2. Read the mean difference in the first hour and in the rest: how far the line moves with the session setting.
3. Read the signal disagreement: the share of bars where the close sits on different sides of the two lines, or in different RSI zones.
4. Hand check the last compared bar against the built-in indicator with the same settings, extended hours off and on.
5. If nothing is compared and "times differ" is high, the two sessions' bars open at different times on this timeframe; use a shorter one.

HOW TO READ THE TABLE
Header: symbol, timeframe, indicator, the regular request's session, the chart's session and the bars with data.
Bars compared: all, first hour, rest.
Mean |ETH - RTH|: in percent of the close, or in RSI points.
Signal disagreement: the share of compared bars where the two sides differ.
Largest |ETH - RTH|: value, bar time and part of the session.
Not compared: ETH only (extended bars on an extended chart), times differ, other (warm-up, or a VWAP without volume).
Last compared bar and Last difference: the bar time, both values, ETH minus RTH and both sides.
Note: identical values, why nothing was compared, or how to read the sign.

LIMITATIONS
- Two requests: regular (or CME RTH) and extended; the overnight session and other subsessions are not requested. On CME futures the default mode is expected to show the identical note; without "us_regular" the CME RTH mode falls back to the default session.
- The drift depends on the indicator and its length: the SMA difference vanishes once its window holds only the day's regular bars, the EMA, RSI and ATR carry it longer, and the extended VWAP carries the pre-market volume all day.
- The requests take the instrument's default adjustment, which may differ from a dividend-adjusted chart.
- The RSI zones and the 60 minute first hour are fixed.
- Only loaded bars count, so history depth, symbol and timeframe change the result. Counts, not a trading rule. Not financial advice.

The chart shows NASDAQ:AAPL on the 15 minute timeframe with the default settings (EMA 20). The table is in the bottom right.
---

## Publishing checklist

- [ ] Compile `rth_vs_eth_drift.pine` in the Pine Editor with no errors or warnings.
- [ ] Set the chart: NASDAQ:AAPL, 15 minutes, default inputs (EMA 20, Regular session Default), table visible in the bottom right.
- [ ] Check the identities: bars with data in the header = bars compared + ETH only + times differ + other; bars compared "all" = first hour + rest; the "all" mean lies between the first-hour and the rest means; the largest |ETH - RTH| is at least every mean.
- [ ] Control: switch extended hours on and off (ETH/RTH button in the bottom right, or the Symbol tab of the settings). Expected: "ETH only" above 0 with extended hours on and 0 with them off; "chart session" in the header reads extended, then regular. Leave them on for the snapshot.
- [ ] Control: hand check the "Last compared bar". Add the built-in EMA (length 20, source close): with extended hours off its value at that bar time should match "RTH", with them on it should match "ETH", up to the tick rounding. If both are off by the same ratio, check the chart's dividend adjustment. Remove the built-in EMA afterwards.
- [ ] Control: set the timeframe to 1 hour. Expected: bars compared 0, "times differ" above 0, and the note "No bar with the same time in both requests". Set it to 1D. Expected: the note "Use an intraday chart". Set it back to 15 minutes.
- [ ] Control: open BINANCE:BTCUSDT on 15 minutes. Expected: "identical" in the difference rows and the note "Identical on every compared bar: the two requests returned the same values".
- [ ] Control, MANDATORY before Publish: open CME_MINI:ES1! on 15 minutes with extended hours on (the default on futures).
  - Regular session Default. Expected: "identical" in the difference rows and the note ending "On CME group futures set Regular session to CME RTH." If it is not identical, change the LIMITATIONS sentence before Publish.
  - Regular session CME RTH (us_regular). Expected: the header reads "RTH us_regular"; the compared bars open from 08:30 to 15:00 CT, which is 09:30 to 16:00 New York (RTH ends at 15:15 CT, 16:15 New York), in the exchange time the footer names; the first hour holds the 08:30-09:15 bars, 4 of the 27 RTH bars a day, so "first hour" is about 15% of "all"; "ETH only" is above 0; the mean and the largest |ETH - RTH| are not zero, the largest most likely on a first-hour bar (as in the simulation).
  - Hand check: turn extended hours off (the chart's RTH) and read the built-in EMA 20 at the "Last compared bar" time; it should match "RTH".
  - If the CME RTH mode still shows "identical", or "first hour" is 0, the session did not apply: stop and report it, do not publish. Otherwise set Regular session back to Default and go back to NASDAQ:AAPL.
- [ ] Control: set Indicator to ATR. Expected: "n/a for ATR" in the Signal disagreement row and "no side (ATR)" in the Last difference row. Set it back to EMA.
- [ ] Check the title is at most 60 characters (it is 57).
- [ ] Publish as open source, with the MIT license text if the form allows it.
- [ ] Check that the description contains no links, contact info, or performance claims, and is between 3,000 and 4,600 characters.
- [ ] In Final touches, open Show more and fill the tags BEFORE pressing Publish; the field takes 5 tags at most, and the Tags field has to be clicked inside before each paste. Take the tags from the suggestion list and never a category name (such as "volatility" or "statistics"). Suggested tags (one word each): extendedhours, premarket, afterhours, rth, sessions.
- [ ] Before pressing Publish, add the script to the chart from the editor and read the table on screen: the snapshot shows what is on the chart at that moment. Make sure the chart has no drawings: a stray paste becomes a text drawing in the snapshot.
- [ ] Add the TradingView script URL to `README.md` after publishing.
