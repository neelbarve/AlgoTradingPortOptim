# What Moves FX

*The project's research note of 25 Nov 2026.*

What the research says about news, macro releases and related markets, checked against our own hourly data for all nine pairs: EUR/USD, GBP/USD, AUD/USD, USD/CAD, USD/JPY, USD/CHF, USD/HKD, USD/SGD and EUR/JPY (July 2020 to June 2025).

## Bottom line

- **News drives how much FX moves, not where it goes next.** Only the surprise against consensus moves the price, within minutes. Over days, fundamentals forecast no better than a coin flip.
- **Most to least:** central bank decisions and statements, US payrolls, then early US activity data (GDP advance, retail sales, durable goods, ISM, consumer confidence), inflation (sign depends on the central bank), trade balance, jobless claims, then foreign data for its own currency.
- **Direction is consistent but not fixed.** Better US data lifts the dollar and worse data sinks it, and bad news moves it more. In crises the sign can flip: the dollar rose on bad US news in 2008–09.
- **In our data the payrolls hour moves each pair 2.6–4.7× a normal hour** (1.5× for the pegged USD/HKD), and the dollar follows US Treasury yields closely in that hour (correlation 0.74). There is no follow-through in the hours after.
- **For hourly-bar strategies, news is a risk filter, not an entry signal.** Use it to avoid entries and price higher costs around releases. Trade related markets instead: yields, risk appetite, oil, commodities.

## 1. What moves FX, ranked

Each row is the market's reaction to the surprise (actual minus consensus). "Better" means a stronger economy or a tighter central bank for that currency.

| Rank | Event | If better than expected | If worse than expected | Speed and persistence | Evidence |
| --- | --- | --- | --- | --- | --- |
| 1 | **Central bank decisions and statements** (Fed for all USD pairs; ECB, BoE, BoJ, BoC, RBA for their own) | Currency up on tighter policy | Currency down on looser policy | Absorbed in 30–40 min. The statement's surprise explains most of the move. | Rosa 2011Andersen et al. 2003Cheung & Chinn 2001 |
| 2 | **US nonfarm payrolls** (plus unemployment rate and prior-month revision) | USD up | USD down by more | Price jumps within minutes; volatility stays high for about an hour. | Andersen et al. 2003Ederington, Guan & Yang 2019Goldberg & Grisse 2015our data |
| 3 | **Early US activity data:** GDP advance, retail sales, durable goods, ISM manufacturing, consumer confidence | USD up | USD down | Minutes. The earliest release in a category matters; later ones (factory orders, final GDP, personal spending) barely move prices. | Andersen et al. 2003CXO summary |
| 4 | **Inflation** (CPI, core inflation) | Depends on the central bank. If it fights inflation, higher CPI means expected hikes and a stronger currency; if it tolerates inflation, the sign can reverse. | | Minutes. CPI mattered more than PPI in the 1990s; core inflation was significant in 2000–11. | Andersen et al. 2003Goldberg & Grisse 2015 |
| 5 | **US trade balance** | USD up on a smaller deficit | USD down | Large in the 1990s (it explained up to half of 5-minute moves after release). Traders still watch it; likely smaller today. | Andersen et al. 2003Cheung & Chinn 2001 |
| 6 | **US weekly jobless claims** | USD up on fewer claims | USD down on more claims | Small but significant on every pair. | Andersen et al. 2003 |
| 7 | **Foreign data** for its own currency | That currency up | That currency down | Smaller than US data. German data rarely moved the mark, partly because its release times were not known in advance. | Andersen et al. 2003 |
| 8 | **Media sentiment** (unscheduled news) | Contrarian: very positive coverage of a currency predicts lower returns later; very negative predicts higher. | | Builds and reverses over weeks. | Filippou, Taylor & Wang 2023 |

### How far the dollar moves on a typical surprise

Percent move in DM/$ in the 5 minutes after a one-standard-deviation higher-than-expected print, 1992–98. Positive = dollar up. All five currencies are in the table below. Source: Andersen et al. (2003), Table 3.

| Announcement (1-s.d. higher print) | Pound/$ | Yen/$ | DM/$ | CHF/$ | Euro/$ |
| --- | --- | --- | --- | --- | --- |
| US nonfarm payrolls | +0.098* | +0.084* | +0.161* | +0.144* | +0.080* |
| US trade balance | +0.092* | +0.112* | +0.138* | +0.124* | +0.084* |
| US durable goods orders | +0.055* | +0.027* | +0.088* | +0.085* | +0.043* |
| US GDP (advance) | +0.029 | +0.036 | +0.080* | +0.079* | +0.061* |
| Fed funds target | +0.048* | +0.050* | +0.072* | +0.072* | +0.032 |
| US retail sales | +0.048* | +0.019 | +0.067* | +0.059* | +0.041* |
| US consumer confidence | +0.037* | +0.022* | +0.058* | +0.054* | +0.035* |
| US ISM (NAPM) manufacturing | +0.028* | +0.012* | +0.039* | +0.036* | +0.025* |
| US CPI | +0.016 | +0.012 | +0.031* | +0.035* | +0.015 |
| US industrial production | +0.020* | +0.019* | +0.029* | +0.034* | +0.018* |
| US personal consumption | -0.003 | +0.005 | -0.007 | -0.011 | +0.007 |
| US initial jobless claims | -0.014* | -0.012* | -0.022* | -0.026* | -0.019* |
| German industrial production | -0.011* | -0.009 | -0.017* | -0.015* | -0.005 |
| German money supply (M3) | -0.020* | 0.000 | -0.033* | -0.020* | -0.023* |

% move in 5 minutes; positive = dollar up; * = significant at 5%.

For scale: in that sample only 0.7% of 5-minute moves exceeded 0.10%, and the typical DM/$ spread was about 0.06%. A payrolls surprise moved the rate by 0.16%. German data enters with the opposite sign because stronger German data lifts the mark against the dollar.

## 2. Which way to trade: positive and negative impact

**On trading the negatives "in reverse".** A worse-than-expected release is not a reason to flip a strategy. It is a signal to **sell** that currency, in the same direction as the news, and in practice it moves the price more than good news does. Only the contrarian rows below (marked pink) are trades against the move, and the crisis rule can turn bad US news into a stronger dollar.

| Signal | Positive case → trade | Negative case → trade | Type | Evidence |
| --- | --- | --- | --- | --- |
| US data beats or misses (payrolls, GDP, retail sales, ISM, durable goods, confidence) | Beat: buy USD sell EUR/USD, GBP/USD, AUD/USD; buy USD/CAD, USD/JPY, USD/CHF, USD/SGD | Miss: sell USD the opposite; misses move more (our data, leaving out the pegged USD/HKD: −9 to −32 bp vs +7 to +24 bp on average) | Follow | Andersen et al.our data |
| US jobless claims | Fewer claims: buy USD | More claims: sell USD | Follow | Andersen et al. |
| Fed decision or statement | Hawkish surprise: buy USD | Dovish surprise: sell USD | Follow | Rosa 2011 |
| US CPI | Hot CPI: usually buy USD while the Fed is fighting inflation | Soft CPI: sell USD | Conditional | Andersen et al. (conclusion) |
| Euro-area, UK, Australian, Canadian data | Beat: buy that currency | Miss: sell it | Follow | Andersen et al. |
| Risk appetite (stocks, volatility) | Risk-on: buy AUD, NZD, CAD; sell JPY, CHF | Risk-off: buy JPY, CHF (and USD in a crisis); sell AUD, NZD, CAD | Follow | Ranaldo & Söderlind 2010Fratzscher 2009our data |
| Oil price | Oil up: buy CAD (sell USD/CAD) | Oil down: sell CAD | Follow, daily, short-lived | Ferraro, Rogoff & Rossi 2015 |
| Commodity export prices | Up: buy AUD, NZD | Down: sell AUD, NZD | Follow | Chen & Rogoff |
| Media sentiment on a currency | Very positive: sell it | Very negative: buy it | Contrarian | Filippou, Taylor & Wang 2023 |
| Move into the 4 pm London fix, month-end | Up into the fix: fade after | Down into the fix: fade after | Contrarian | Evans 2018 |
| Crisis regime (high volatility) | Sign can flip: in 2008–09 the dollar rose on bad US data; when the VIX is high, good payrolls lift the dollar less. | | Conditional | Fratzscher 2009Goldberg & Grisse 2015 |

## 3. When it matters

| Condition | What happens | Evidence |
| --- | --- | --- |
| Release in line with forecasts | Price barely moves, but trading volume still spikes. | Andersen et al.Chaboud, Chernenko & Wright 2008 |
| Bad news, especially in good times | Larger move than equal-sized good news. Strongest in yen, mark and franc reactions to payrolls and the trade balance; largely absent in pound and euro. | Andersen et al.our data |
| Earlier release in a category | Moves the price; later releases that repeat the information do not. | Andersen et al. |
| Exact release time known in advance | Sharp reaction. Unknown timing spreads the adjustment over hours or days. | Andersen et al. |
| High risk aversion (VIX up) | Good US news lifts the dollar less; in a crisis bad US news can lift it. | Goldberg & GrisseFratzscher 2009 |
| Over the years | Which releases matter shifts; interest rates are the constant. A thesis finds the payrolls effect fading in 2017–20 (weak evidence). | Cheung & ChinnGoldberg & Grisse |
| Within the release | Price adjusts in the first minute; volatility stays high about 15 minutes to an hour; Fed surprises are absorbed in 30–40 minutes. | Ederington & Lee 1993Andersen et al.Rosa 2011 |
| Share of all movement | Scheduled news directly explains under 10% of daily variance, over 30% including its effect through order flow. Order flow alone explains over 60% of daily DM/$ moves. | Evans & Lyons 2008Evans & Lyons 2002 |

### When in the day our pairs move

Median size of an hourly move by hour of day (UTC), July 2020 – June 2025. Shaded: London open (07–09) and US data plus the London–New York overlap (12–16). US releases at 8:30 New York time land at 12:30 or 13:30 UTC; Fed decisions at 18:00 or 19:00 UTC.

Median hourly move, basis points.

| Hour (UTC) | EUR/USD | GBP/USD | AUD/USD | USD/CAD | USD/JPY | USD/CHF | USD/HKD | USD/SGD | EUR/JPY |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 00 | 4.6 | 4.8 | 8.3 | 4.4 | 7.9 | 4.8 | 0.6 | 4.0 | 6.9 |
| 01 | 4.0 | 4.2 | 9.0 | 3.9 | 5.3 | 3.7 | 0.6 | 4.1 | 5.6 |
| 02 | 3.2 | 3.6 | 7.0 | 3.3 | 4.2 | 3.2 | 0.4 | 3.4 | 4.3 |
| 03 | 2.5 | 3.0 | 6.1 | 2.7 | 3.7 | 2.7 | 0.3 | 2.9 | 3.6 |
| 04 | 2.7 | 3.1 | 5.4 | 2.5 | 3.7 | 2.6 | 0.3 | 2.4 | 4.0 |
| 05 | 3.2 | 3.5 | 6.3 | 3.2 | 4.1 | 3.0 | 0.3 | 2.7 | 4.1 |
| 06 | 4.7 | 6.0 | 7.8 | 3.9 | 5.5 | 5.0 | 0.4 | 3.5 | 6.1 |
| 07 | 7.1 | 8.1 | 9.1 | 5.2 | 6.6 | 7.1 | 0.4 | 4.1 | 7.7 |
| 08 | 6.9 | 8.0 | 8.4 | 4.9 | 5.9 | 7.4 | 0.4 | 4.0 | 7.5 |
| 09 | 5.6 | 6.9 | 7.3 | 4.5 | 4.8 | 6.7 | 0.4 | 3.3 | 6.4 |
| 10 | 5.1 | 6.7 | 6.6 | 4.0 | 4.8 | 5.7 | 0.3 | 3.0 | 5.8 |
| 11 | 5.5 | 6.7 | 6.8 | 4.7 | 4.7 | 5.9 | 0.3 | 2.9 | 5.9 |
| 12 | 6.9 | 7.7 | 8.4 | 6.3 | 7.0 | 8.1 | 0.3 | 3.8 | 7.0 |
| 13 | 7.9 | 8.9 | 10.5 | 7.6 | 7.7 | 8.5 | 0.3 | 4.5 | 8.1 |
| 14 | 8.3 | 10.3 | 11.3 | 8.6 | 8.1 | 9.0 | 0.4 | 4.9 | 8.8 |
| 15 | 7.3 | 7.9 | 9.9 | 7.2 | 6.5 | 7.2 | 0.4 | 4.1 | 6.9 |
| 16 | 5.4 | 6.1 | 6.8 | 5.4 | 4.4 | 5.3 | 0.3 | 2.7 | 4.8 |
| 17 | 4.4 | 5.0 | 6.0 | 4.7 | 3.9 | 4.7 | 0.2 | 2.7 | 4.0 |
| 18 | 4.2 | 4.9 | 6.1 | 4.8 | 3.8 | 4.2 | 0.2 | 2.5 | 3.7 |
| 19 | 3.5 | 3.9 | 5.2 | 4.2 | 3.1 | 3.7 | 0.3 | 2.3 | 3.2 |
| 20 | 2.8 | 3.1 | 4.2 | 3.3 | 2.9 | 3.7 | 0.4 | 2.4 | 3.1 |
| 21 | 1.9 | 2.0 | 2.9 | 2.2 | 2.6 | 3.0 | 0.4 | 2.5 | 2.8 |
| 22 | 1.9 | 2.3 | 3.6 | 2.4 | 3.1 | 3.1 | 0.4 | 2.7 | 3.3 |
| 23 | 2.5 | 3.0 | 5.3 | 2.6 | 4.4 | 3.1 | 0.5 | 2.8 | 4.0 |

## 4. What our own data shows

54 US payrolls releases, July 2020 – June 2025. Release dates come from the BLS scheduling rule; a few may differ from the official calendar. Six of the 60 months drop out: the rule puts January 2021's release on New Year's Day, and five of the release hours in spring 2023 are missing from the source data. EUR/JPY has no dollar side, so it is left out of the two dollar tables.

### Payrolls hour vs a normal hour

Median size of the hourly move, basis points.

| Pair | Payrolls hour | Same hour, other Fridays | Any hour | Share of all variance in payrolls hours |
| --- | --- | --- | --- | --- |
| EUR/USD | 19.3 bp | 7.7 bp | 4.2 bp | 2.0% |
| GBP/USD | 17.1 bp | 7.1 bp | 4.8 bp | 1.7% |
| AUD/USD | 19.3 bp | 9.4 bp | 6.6 bp | 1.6% |
| USD/CAD | 12.3 bp | 7.1 bp | 4.0 bp | 1.4% |
| USD/JPY | 18.5 bp | 7.6 bp | 4.7 bp | 2.6% |
| USD/CHF | 21.5 bp | 8.4 bp | 4.6 bp | 2.5% |
| USD/HKD | 0.6 bp | 0.3 bp | 0.4 bp | 0.3% |
| USD/SGD | 8.4 bp | 4.5 bp | 3.2 bp | 2.0% |
| EUR/JPY | 14.8 bp | 7.3 bp | 5.0 bp | 0.7% |

### The dollar follows Treasury yields on payrolls day

Correlation of the dollar's move with the move in US yields (from Treasury bond prices).

| Pair | Payrolls hour | All other hours |
| --- | --- | --- |
| EUR/USD | 0.74 | 0.15 |
| GBP/USD | 0.74 | 0.14 |
| AUD/USD | 0.74 | 0.15 |
| USD/CAD | 0.49 | 0.09 |
| USD/JPY | 0.73 | 0.35 |
| USD/CHF | 0.74 | 0.25 |
| USD/HKD | 0.45 | 0.03 |
| USD/SGD | 0.74 | 0.21 |

### Bad payrolls move the dollar more than good ones

Average dollar move in the payrolls hour, basis points (positive = dollar up). "Good" = yields rose in that hour (39 releases); "bad" = yields fell (15 releases). The yield move stands in for the surprise, since consensus forecasts are paid data.

| Pair | Good report (yields up) | Bad report (yields down) | Average size, good | Average size, bad |
| --- | --- | --- | --- | --- |
| EUR/USD | +15.5 bp | -18.3 bp | 25.7 bp | 26.7 bp |
| GBP/USD | +16.9 bp | -19.8 bp | 26.6 bp | 25.4 bp |
| AUD/USD | +16.4 bp | -27.8 bp | 28.4 bp | 32.1 bp |
| USD/CAD | +7.2 bp | -8.9 bp | 18.0 bp | 19.4 bp |
| USD/JPY | +23.5 bp | -32.1 bp | 29.2 bp | 36.8 bp |
| USD/CHF | +21.6 bp | -23.0 bp | 28.9 bp | 31.0 bp |
| USD/HKD | +0.3 bp | -0.3 bp | 0.8 bp | 1.0 bp |
| USD/SGD | +9.1 bp | -14.5 bp | 14.5 bp | 17.7 bp |

### No follow-through after the release hour

| Pair | Next 1 h corr. | Same direction, next 1 h | Next 3 h corr. | Next 6 h corr. |
| --- | --- | --- | --- | --- |
| EUR/USD | -0.17 | 41% | -0.03 | +0.01 |
| GBP/USD | -0.25 | 44% | -0.11 | -0.06 |
| AUD/USD | -0.21 | 46% | +0.01 | +0.01 |
| USD/CAD | -0.05 | 54% | +0.09 | +0.15 |
| USD/JPY | -0.02 | 54% | +0.24 | +0.19 |
| USD/CHF | -0.15 | 39% | +0.12 | +0.16 |
| USD/HKD | -0.12 | 35% | -0.13 | -0.03 |
| USD/SGD | -0.19 | 46% | -0.02 | -0.01 |
| EUR/JPY | +0.02 | 46% | -0.00 | -0.10 |

Correlation between the payrolls-hour move and the move over the following hours. Values near zero and hit rates near 50% mean chasing the move with hourly bars has no edge. The slight next-hour reversal on most pairs (−0.12 to −0.25) is not significant at 5% with 54 events, which needs about ±0.27.

## 5. Related and proxy signals

| Proxy | Pairs | Relationship | Evidence |
| --- | --- | --- | --- |
| **US Treasury yields** (2-year, 10-year, bond futures) | All USD pairs, USD/JPY most | The dollar rises with yields. In the payrolls hour the correlation is 0.74 (0.49 for USD/CAD, 0.45 for the pegged USD/HKD), so yields are a free real-time read of the surprise. Daily correlation with USD/JPY is 0.39. | our data |
| **Dollar index** | All | One common dollar factor. Daily correlation with our dollar pairs is 0.58–0.89 (0.21 for the pegged USD/HKD), and their dollar legs correlate 0.26–0.79 with each other, so the pairs are partly one bet. | Lustig, Roussanov & Verdelhan 2011our data |
| **Interest-rate gap (carry)** | High- vs low-yield currencies | High-yielders pay carry but crash when risk appetite and funding dry up (negatively skewed returns). | Brunnermeier, Nagel & Pedersen 2008 |
| **Stocks and volatility** (S&P 500, VIX) | JPY, CHF vs AUD, NZD, CAD | Yen and franc rise when stocks fall and volatility rises. Our data has no VIX; bitcoin as a crude risk proxy: the dollar weakens on risk-on days (−0.18 to −0.27) and AUD strengthens (+0.27). | Ranaldo & Söderlind 2010our data |
| **Oil** | USD/CAD | Oil predicts CAD at daily frequency; the effect is short-lived and washes out monthly. | Ferraro, Rogoff & Rossi 2015 |
| **Commodity export prices** | AUD, NZD | Strong, stable link with the exchange rate. AUD and NZD move together (daily correlation 0.89 in our data). | Chen & Rogoffour data |
| **Futures positioning** (CFTC weekly) | All | Explains same-week moves (75% direction hit rate) but does not predict the next week. | Klitgaard & Weir 2004 |
| **Early labour indicators** (ADP, claims, ISM employment) | USD | Watched by traders as previews of payrolls. Not tested here and not covered by the papers above. | not verified |

## 6. What is uncertain or unsolved

| Question | State of the evidence |
| --- | --- |
| Why fundamentals do not forecast exchange rates | Open since Meese and Rogoff (1983): models beat a random walk only rarely out of sample. |
| How news reaches prices | Partly answered: about two-thirds of the effect runs through order flow (Evans & Lyons 2008). |
| Whether the sign is stable | No. Inflation news depends on the central bank's stance; the dollar's response flipped in 2008–09; risk conditions change the size. |
| Measuring the surprise | Needs consensus forecasts, which are paid data. Yield moves are a usable proxy but mix in other news. |
| Unscheduled and qualitative news | Flagged as an open problem by Andersen et al.; sentiment scores now help (Filippou et al.) but methods are not standard. |
| Today's ranking | The best-identified rankings use 1990s–2000s data. Trade balance has likely faded; CPI likely rose after 2021 (our judgement, not a sourced finding). |
| Non-US news | Smaller effects and far less studied. |
| Trading it with hourly bars | The reaction is over within minutes; our data shows no follow-through in the next 1–6 hours. |

## 7. What you may not have considered

| Risk | Item | Why it matters for us | What to do |
| --- | --- | --- | --- |
| High | **Intervention in USD/JPY** | Japan sold dollars for yen on 22 Sep 2022 (¥2.8tn), 21–24 Oct 2022 (¥6.35tn), 29 Apr and 1 May 2024 (¥9.79tn) and 11–12 Jul 2024 (about ¥5.5tn). The 2024 episodes fall inside our holdout. | Flag these days in backtests; check the USD/JPY trades around them. |
| High | **Costs jump at releases** | Volume spikes even on in-line releases and stops slip. Our slippage scales with the past 24 hours, so it reacts after the event. | Add an event-hour cost bump. |
| High | **Hourly bars miss the jump** | The move is over before our next-open fill. | Use news as an entry filter, not a signal. |
| Medium | **One dollar factor** | Our eight dollar pairs are partly one USD bet, so diversification is weaker than it looks. | Keep the per-currency cap; consider a dollar-neutral overlay. |
| Medium | **Carry crash risk** | High-yielders fall fast in risk-off. | Give the carry strategy a risk-off switch. |
| Medium | **Month-end fix flows** | Large, reversing moves around 4 pm London on the last trading day. | Avoid entries then, or test a fade. |
| Medium | **Release clustering** | Canada's jobs report often comes out at the same time as US payrolls (our understanding; to verify), which fits USD/CAD's weaker link to US yields. | Map both countries' calendars for USD/CAD. |
| Medium | **Revised data** | Macro series get revised; using revised values is look-ahead. | Use first-release vintages (ALFRED) for any macro feature. |
| Low | **Positioning data is late** | Weekly and released days after; explains, does not predict. | Use for context only. |

## 8. What this means for the project

| Step | What | Data |
| --- | --- | --- |
| News calendar block | Flag high-impact release windows; block new entries and raise costs around them; test on SMA, MACD and carry. | Payrolls from the BLS rule, Fed dates, BLS CPI dates, ECB/BoE/BoJ/BoC/RBA decision dates |
| Surprise proxy | Label each release beat or miss from the yield move, for research without paid consensus data. | US Treasury bond data already in the dataset |
| Risk regime | Risk-off switch for carry and AUD; safe-haven tilt toward JPY. | VIX and S&P 500 (FRED) |
| Commodity features | Oil for CAD; commodity prices for AUD and NZD. | WTI and commodity indices (FRED) |
| Intervention flags | Mark Japanese intervention days for USD/JPY. | Japan Ministry of Finance reports |

## Sources

Andersen et al. (2003) and Goldberg & Grisse (2015) were read in full; the rest from abstracts, publisher pages and summaries. Check exact figures against the originals before citing.

1. Andersen, Bollerslev, Diebold & Vega (2003). Micro Effects of Macro Announcements. *AER* 93(1). [nber.org/papers/w8959](https://www.nber.org/papers/w8959)
2. Goldberg & Grisse (2013/2015). Time Variation in Asset Price Responses to Macro Announcements. NY Fed SR 626. [newyorkfed.org](https://www.newyorkfed.org/research/staff_reports/sr626.pdf)
3. Ederington & Lee (1993). How Markets Process Information. *Journal of Finance* 48(4). [ideas.repec.org](https://ideas.repec.org/a/bla/jfinan/v48y1993i4p1161-91.html)
4. Evans & Lyons (2008). How Is Macro News Transmitted to Exchange Rates? *JFE* 88(1). [econpapers.repec.org](https://econpapers.repec.org/RePEc:eee:jfinec:v:88:y:2008:i:1:p:26-50)
5. Evans & Lyons (2002). Order Flow and Exchange Rate Dynamics. *JPE* 110(1). [nber.org/papers/w7317](https://nber.org/papers/w7317)
6. Meese & Rogoff (1983). Empirical Exchange Rate Models of the Seventies. [ssc.wisc.edu](https://users.ssc.wisc.edu/~behansen/390/MeeseRogoff.pdf)
7. Rosa (2011). The High-Frequency Response of Exchange Rates to Monetary Policy Actions and Statements. *JBF* 35(2). [econpapers.repec.org](https://econpapers.repec.org/RePEc:eee:jbfina:v:35:y:2011:i:2:p:478-489)
8. Cheung & Chinn (2001). Currency Traders and Exchange Rate Dynamics. *JIMF* 20(4). [econpapers.repec.org](https://econpapers.repec.org/RePEc:eee:jimfin:v:20:y:2001:i:4:p:439-471)
9. Ederington, Guan & Yang (2019). The Impact of the U.S. Employment Report on Exchange Rates. *JIMF* 90. [ideas.repec.org](https://ideas.repec.org/a/eee/jimfin/v90y2019icp257-267.html)
10. CXO Advisory. Which Economic Data Announcements Matter? [cxoadvisory.com](https://cxoadvisory.com/economic-indicators/which-economic-data-announcements-matter)
11. Filippou, Taylor & Wang (2023). Media Sentiment and Currency Reversals. *JFQA*. [cambridge.org](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/media-sentiment-and-currency-reversals/84CEB4F2EEE1521C3C694F547AC35A0B)
12. Neely & Dey (2010). A Survey of Announcement Effects on Foreign Exchange Returns. St. Louis Fed *Review* 92(5). [ideas.repec.org](https://ideas.repec.org/a/fip/fedlrv/y2010isepp417-464nv.92no.5.html)
13. Fratzscher (2009). What Explains Global Exchange Rate Movements During the Financial Crisis? *JIMF* 28(8). [ideas.repec.org](https://ideas.repec.org/a/eee/jimfin/v28y2009i8p1390-1407.html)
14. Chaboud, Chernenko & Wright (2008). Trading Activity and Macroeconomic Announcements in High-Frequency Exchange Rate Data. *JEEA* 6(2–3). [econpapers.repec.org](https://econpapers.repec.org/RePEc:tpr:jeurec:v:6:y:2008:i:2-3:p:589-596)
15. Ranaldo & Söderlind (2010). Safe Haven Currencies. *Review of Finance* 14(3). [econpapers.repec.org](https://econpapers.repec.org/RePEc:oup:revfin:v:14:y:2010:i:3:p:385-407)
16. Ferraro, Rogoff & Rossi (2015). Can Oil Prices Forecast Exchange Rates? *JIMF* 54. [nber.org/papers/w17998](https://www.nber.org/papers/W17998)
17. Chen & Rogoff. Commodity Currencies and Empirical Exchange Rate Puzzles (IMF working paper, 2002). [imf.org](https://www.imf.org/en/publications/wp/issues/2016/12/30/commodity-currencies-and-empirical-exchange-rate-puzzles-15638)
18. Brunnermeier, Nagel & Pedersen (2008). Carry Trades and Currency Crashes. NBER Macroeconomics Annual. [nber.org/papers/w14473](https://www.nber.org/papers/w14473)
19. Lustig, Roussanov & Verdelhan (2011). Common Risk Factors in Currency Markets. *RFS* 24(11). [ssrn.com](https://papers.ssrn.com/abstract=1159046)
20. Evans (2018). Forex Trading and the WMR Fix. *JBF* 87. [ideas.repec.org](https://ideas.repec.org/a/eee/jbfina/v87y2018icp233-247.html)
21. Klitgaard & Weir (2004). Exchange Rate Changes and Net Positions of Speculators in the Futures Market. NY Fed *EPR* 10(1). [newyorkfed.org](https://www.newyorkfed.org/research/epr/04v10n1/0405klit.html)
22. Japan Ministry of Finance, foreign exchange intervention reports: [Q4 2022](https://www.mof.go.jp/english/policy/international_policy/reference/feio/quarter/2022_4Qe.html), [Q2 2024](https://www.mof.go.jp/english/policy/international_policy/reference/feio/quarter/2024_2Qe.html); July 2024 amounts as reported by [BNN Bloomberg](https://bnnbloomberg.ca/business/international/2024/11/07/japan-intervened-twice-last-quarter-to-bring-yen-below-160).
23. Our data: course hourly candles, July 2020 – June 2025 (the nine pairs, US Treasury bond, dollar index, bitcoin, NZD/USD).
