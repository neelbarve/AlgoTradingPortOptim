"""Build docs/FX_Project_Report.pdf: the whole project from the start, who did what, every component, the results,
every idea and request so far with its status, and what is still to come.

    python tools/make_project_report.py        # from the project folder; draw the diagram first (make_architecture.py)
"""
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

import matplotlib

# Helvetica has no σ, → or −; DejaVu (shipped with matplotlib) has them all
_TTF = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DejaVu", str(_TTF / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(_TTF / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu", boldItalic="DejaVu-Bold")
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "FX_Project_Report.pdf"
DIAGRAM = ROOT / "fxapp" / "assets" / "architecture.png"

INK, MUTED, ACCENT, WASH, LINE = (colors.HexColor(c) for c in ("#0b0b0b", "#52514e", "#1c5cab", "#e8f1fc", "#d9d9d4"))
DONE, PART, OPEN = colors.HexColor("#006300"), colors.HexColor("#a35f00"), colors.HexColor("#d03b3b")
ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontName="DejaVu-Bold", fontSize=23, leading=28, textColor=INK,
                    alignment=TA_LEFT, spaceAfter=4)
SUB = ParagraphStyle("SUB", parent=ss["Normal"], fontName="DejaVu", fontSize=11, leading=15, textColor=MUTED, spaceAfter=12)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontName="DejaVu-Bold", fontSize=15, leading=19, textColor=ACCENT,
                    spaceBefore=12, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=ss["Heading3"], fontName="DejaVu-Bold", fontSize=11.5, leading=15, textColor=INK,
                    spaceBefore=8, spaceAfter=3)
BODY = ParagraphStyle("BODY", parent=ss["BodyText"], fontName="DejaVu", fontSize=10, leading=14, textColor=INK, spaceAfter=6)
BUL = ParagraphStyle("BUL", parent=BODY, leftIndent=14, bulletIndent=4, spaceAfter=3)
CELL = ParagraphStyle("CELL", parent=BODY, fontSize=8.6, leading=11.2, spaceAfter=0)
CELLB = ParagraphStyle("CELLB", parent=CELL, fontName="DejaVu-Bold")
NOTE = ParagraphStyle("NOTE", parent=BODY, fontSize=8.5, leading=11.5, textColor=MUTED)
STATUS = {"done": ("Done", DONE), "partly": ("Partly", PART), "open": ("Open", OPEN), "dropped": ("Dropped", MUTED)}


def p(t, s=BODY):
    return Paragraph(t, s)


def bullets(items):
    return [Paragraph(t, BUL, bulletText="•") for t in items]


def status(key):
    word, color = STATUS[key]
    return f'<font color="{color.hexval().replace("0x", "#")}"><b>{word}</b></font>'


def table(rows, widths, head=True):
    data = [[Paragraph(str(c), CELLB if (head and i == 0) else CELL) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1 if head else 0)
    style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.4, LINE),
             ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
             ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]
    if head:
        style.append(("BACKGROUND", (0, 0), (-1, 0), WASH))
    t.setStyle(TableStyle(style))
    return t


def callout(text):
    t = Table([[Paragraph(text, BODY)]], colWidths=[6.9 * inch])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), WASH), ("BOX", (0, 0), (-1, -1), 0.6, ACCENT),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                           ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("DejaVu", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(0.8 * inch, 0.5 * inch, "FX Strategy Portfolio · project report · Austin DeCicco and Neel Barve")
    canvas.drawRightString(7.7 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


S = []
# ---------------------------------------------------------------- title
S += [p("FX Strategy Portfolio: the Project from the Start", H1),
      p("Rutgers · Algorithmic Trading and Portfolio Management · Fall 2026 · Austin DeCicco and Neel Barve · "
        "status as of 3 December 2026", SUB)]
S += [callout(
    "<b>In one paragraph.</b> We built a simulated trading desk for currencies. Trading strategies run on hourly (and "
    "now 5-minute) data; each strategy's open signal on a pair is treated as an asset, and a portfolio optimizer decides "
    "how much of each to hold, checking every 4 hours, with realistic costs (0.01% commission, slippage that grows with "
    "volatility, trailing stops, rollover interest, a 2× leverage cap). Parameters are tuned on 2020–22, estimated on "
    "2023 and traded unseen on Jan 2024 – Jun 2025. The original four strategies made <b>+28.8%</b> (Sharpe 0.83, max "
    "drawdown 11.3%), almost all of it from SMA × MACD and carry on USD/JPY; with all ten strategies on (the default "
    "now) the portfolio lost 15.4%. Around it sit a GARCH mean-variance book, stress tests, the research note's kept "
    "improvements (always on), and a feature store that joins every data source (prices from 2015, CPI and its release "
    "times, VIX, futures volume, cointegration, live news) into one walk-forward signal model. Everything runs in a "
    "desktop app: ten numbered steps on one line, five more pages and three menus.")]
S += [Spacer(1, 8), p("1. The project in one picture", H2),
      Image(str(DIAGRAM), width=6.9 * inch, height=6.9 * inch * 0.66),
      p("Data at the bottom, every layer reading the one below; validation and stress results guide the next round of "
        "tuning. The same picture is the app's Architecture page.", NOTE)]

# ---------------------------------------------------------------- team
S += [PageBreak(), p("2. The team and who did what", H2),
      p("The project is in Neel's GitHub repository. The history has 45 commits: 23 by Neel and 22 by Austin "
        "(ajd295-byte). Neel built the first simulator, the research and the strategies; Austin turned it into the "
        "desktop app and reworked the portfolio engine; since 2 December Neel has built on top of Austin's app.")]
S += [table([
    ["", "Austin DeCicco", "Neel Barve"],
    ["App", "Desktop app on Plotly Dash, built as a standalone exe; page tabs, light/dark theme, logo; formula buttons on "
            "every metric; period warnings, table filters and CSV export, chart clicks that open the trades",
     "First Streamlit page with methodology and About; later the Overview page and numbered flow, Stress test, GARCH book, "
     "Signals, Pairs, News and Architecture pages; the Strategies menu; improvements built in; disk cache"],
    ["Engine", "Section-by-section review and rework of the portfolio engine; tuning by walk-forward's next pick instead "
               "of the in-sample K-fold best; strategy–pairs with no expected edge send no signals; optimizer against a "
               "blind book; Sortino and highest-return objectives; real policy rates day by day",
     "The original end-to-end simulator (entries, exits, trailing stops, costs, rebalancing every 4 hours); the pluggable "
     "pipeline; the rebalancing-interval sweep; seasonality models (later removed)"],
    ["Strategies", "SMA × MACD", "SMA, carry, MACD, Nelstein1 (removed), sharp-move reversal and follow, time-series "
                                 "momentum, carry-momentum ranking, value, day-open bands, GARCH book, pairs trading (research)"],
    ["Research", "Open items and decisions log, handback notes, strategy guide",
     "What Moves FX (news and macro drivers, with sources), FX strategy research note, Nelstein2 idea study, sharp-move and "
     "pair-ranking studies, data sourcing (5-minute candles, volume, VIX, CPI, news), team handover PDF"],
], [1.0, 2.95, 2.95])]

# ---------------------------------------------------------------- timeline
S += [p("3. Timeline", H2), table([
    ["When", "What happened"],
    ["Oct 2026", "Course project plan (Simulated FX Strategy Portfolio Implementation Plan); decisions D1–D12. Our choices: "
                 "D1 walk-forward and K-fold CV, D2 risk and return measured per trade, D3 currency risk, D9 carry trade."],
    ["12 Nov", "Repository started. Five pairs (EUR/USD, USD/CAD, AUD/USD, USD/JPY, GBP/USD); first simulator and "
               "Streamlit page with equity curve, trades, costs, stops, drawdown, About and methodology."],
    ["20 Nov", "Nelstein1 (trend/reversion regimes with bands) built, backtested and tuned per pair; interactive x, y, z, w."],
    ["24–25 Nov", "Pipeline restructure (any block replaceable); rebalance sweep 30 min to 48 h; seasonality by AIC/BIC; "
                  "MACD; What Moves FX research report; team handover PDF."],
    ["29 Nov – 1 Dec", "Austin: engine review, Dash desktop app and exe, walk-forward tuning fix, real policy rates, "
                       "SMA × MACD, blind book, new objectives. Nelstein1 and Streamlit removed. Default run +27.9%."],
    ["2 Dec", "Neel on top of Austin's app: sharp-move strategies and study, pair rankings, rebalancing replay, cache, "
              "Overview and flow, stress test with 38 scenarios, pair contributions, GARCH book, settings split, "
              "research PDF, GARCH bar-length test, Improvements page."],
    ["2–3 Dec", "This round: more pairs (CHF, HKD, SGD, CNY), CPI and release dates, cointegration and pairs trading, "
                "day-open bands, news engine, VIX and volume-implied volatility, the integrated feature store and model, "
                "the architecture picture and this report."],
    ["3 Dec (later)", "5-minute files trimmed to 2015 – Nov 2026; the Improvements page and per-strategy settings removed: "
                      "strategies are picked on the Strategies menu and eight improvements are always on; ten steps on one line."],
    ["3 Dec (latest)", "Hourly candles built from the 5-minute files for all nine pairs (2015 – Nov 2026); every strategy "
                       "trades all nine; pairs trading became a strategy and the Pairs page went; the Tuning page draws "
                       "fast × slow × K surfaces."],
], [1.1, 5.8])]

# ---------------------------------------------------------------- data
S += [p("4. Data", H2),
      p("All raw data stays on our machines: the <b>currencydata_raw</b> folder is never pushed to GitHub, and the news "
        "log lives in the user's application data folder."),
      table([
          ["Source", "What", "Span", "Used for"],
          ["HistData (free)", "5-minute candles: EUR/USD, GBP/USD, AUD/USD, USD/CAD, USD/JPY, USD/CHF, USD/HKD, USD/SGD, "
           "EUR/JPY", "Jan 2015 – Nov 2026", "hourly candles for the strategies, portfolio and GARCH book; long history, "
           "realized volatility, 15/30-minute bars, cointegration, the model"],
          ["FRED, Yahoo", "USD/CNY daily, USD/CNH hourly (no free 5-minute CNY)", "1981 on; 2024 on", "renminbi in the scan"],
          ["BIS, ECB", "Policy rates for each currency, day by day (HKD the HKMA base rate; SGD has no policy rate and "
           "takes the USD rate until a SORA series is added)", "2000 on", "carry, cash interest"],
          ["IMF, FRED", "CPI index for the 10 economies", "2000 on (HKD 2004, SGD 2005)", "inflation gap, value"],
          ["FRED calendar, ALFRED vintages", "When each US CPI was published (08:30 New York)", "2000 on",
           "CPI surprise timing, the CPI rebalance check"],
          ["FRED, Yahoo", "VIX daily and intraday; EVZ (euro option-implied volatility)", "1990 on; 2007 on",
           "risk features; checks the volume-implied volatility"],
          ["Yahoo (CME futures)", "Daily volume of the currency futures (6E, 6B, 6A, 6C, 6J, 6S, CNH)", "2000 on",
           "volume-implied volatility"],
          ["RSS feeds and GDELT", "FXStreet, Investing.com, MarketWatch, Google News, BBC, Fed, ECB, Bank of England; "
                                  "GDELT worldwide articles and tone", "live, from 3 Dec 2026", "keywords, mentions, tone"],
      ], [1.35, 2.35, 1.35, 1.85])]

# ---------------------------------------------------------------- how it works
S += [p("5. How a run works", H2)] + bullets([
    "<b>Tuning (Jul 2020 – Dec 2022).</b> Each strategy's parameter grid is scored by walk-forward (12 months train, 3 "
    "test) and 5-fold CV with a 48-hour embargo; the walk-forward's next pick is frozen, one set per strategy.",
    "<b>Estimation (2023).</b> Each strategy–pair's expected return and risk per trade, after costs and the cash its margin "
    "gives up. Strategy–pairs at or below zero send no signals.",
    "<b>Optimizer.</b> Best Sharpe (default), best Sortino or highest expected return, within a 2× leverage cap; opposite "
    "signals on one pair net to the better one.",
    "<b>Simulation (Jan 2024 – Jun 2025).</b> Checks every 4 hours and right after each US CPI release; new signals may enter between checks with freed capital; 0.01% commission, slippage 0.05 × recent "
    "volatility × an hour-of-day factor, 2.5% trailing stops, rollover interest, idle cash at the USD rate.",
    "<b>Around it.</b> The blind book (the same signals without the optimizer), the rebalancing sweep and replay, the "
    "GARCH book, stress tests and the validation report.",
])

# ---------------------------------------------------------------- strategies
S += [p("6. Strategies", H2), table([
    ["Strategy", "Idea", "Status"],
    ["SMA crossover", "Long while the fast average is above the slow one, short below.", "In the default run"],
    ["MACD crossover", "MACD line against its signal line.", "Default; no edge after costs, sends no signals"],
    ["SMA × MACD", "Opens when both agree, closes when either turns.", "Default; earns on USD/JPY"],
    ["Carry (trend-filtered)", "Holds the higher-rate currency while price is on the carry side of its average; flat "
                               "while 20-day volatility is in the top fifth of its past year.",
     "Default; earns on USD/JPY"],
    ["Sharp-move reversal / follow", "On each pair's own bar length (1–96 h), trades the reversal of, or with, a sharp move "
                                     "confirmed by a trailing turn; stop tuned per pair.", "Default"],
    ["Time-series momentum", "Monthly: long if the past months' return is positive, short if negative.", "Default"],
    ["Carry + momentum ranking", "Monthly cross-section of the pairs on rate gap plus past return.", "Default"],
    ["Value", "Long the pairs that fell most over the past years, short those that rose most.", "Default"],
    ["Day-open bands (new)", "At each day's open, follows the model's bias: bullish buys with a take-profit above and a "
                             "trailing stop below, bearish the other way; tuned over 0.5–1.5% and 1.5–3%.", "Default"],
    ["GARCH book", "AR(1)-GARCH(p,q) per pair by BIC with Student-t errors, monthly refit, DCC correlations and shrunk "
                   "means; sizes the strategy portfolio's side; daily check with a no-trade band.",
     "Separate book"],
    ["Pairs trading (new)", "Cointegrated dollar crosses traded on the spread's z-score.", "Research only: no edge"],
    ["Nelstein1", "Trend/reversion regimes with bands (x, y, z, w).", "Removed 30 Nov (in history)"],
    ["Nelstein2 idea", "2-hour trend reversal, 5-minute entries inside a band, sized by volatility.", "Studied, not built"],
], [1.6, 3.6, 1.7])]

# ---------------------------------------------------------------- results
S += [p("7. Results so far", H2), table([
    ["What", "Result"],
    ["Original four (SMA, MACD, SMA × MACD, carry; 5 pairs)", "$100,000 → $128,806.34 (+28.81%), +18.5% a year, Sharpe "
     "0.83, max drawdown 11.25%, 230 trades, 37% won. USD/JPY gave 90% of the gain, interest on idle cash 10%."],
    ["All eleven strategies on all nine pairs (the default)", "$100,000 → $82,412.54 (−17.59%), Sharpe −1.76, max drawdown "
     "27.24%, 1,189 trades. USD/JPY and USD/CHF made money; EUR/JPY and AUD/USD lost most. (Ten strategies on five pairs "
     "had been −15.44%.)"],
    ["GARCH book", "On the default run (30% band, 0.6% a day, hourly bars) −1.18%, Sharpe −1.04, as it now takes the "
     "strategy portfolio's side. Before that, as a book of its own, hourly bars did best of 15 min to 4 h (Sharpe 0.64)."],
    ["Pairs trading, walk-forward 2016–2026", "Weak cointegration. Default 1.25σ/2σ: +0.63% a year, Sharpe 0.26, t 1.01, "
     "834 trades over 20 spreads; 17 of 20 flagged for too many trades for their costs (over 4 round trips a month or "
     "costs over half the gross). Now also a strategy on the nine pairs' own prices (each quarter's spreads, legs netted "
     "per pair), tuned on entry and stop z; the currency-level book stays a model feature."],
    ["Integrated signal model, out of sample 2017–2026", "Right 50.8% of the time on the 43% of days it has a view; after a 2 bp "
     "cost the daily return is negative (t −2.22). Weighs short-term reversal, cointegration pressure and momentum."],
    ["Volume-implied volatility", "Futures volume improves next-20-day volatility forecasts on USD/JPY, GBP/USD and AUD/USD "
     "(R² up 0.01–0.02), not on EUR/USD; correlation with EVZ 0.66."],
    ["CPI rebalance check", "A check on the first bar after each US CPI release, now always on: on the original four "
     "it took $127,895.91 to $130,586.07 by itself (one period, so a hint rather than proof). The model filter and "
     "volume regime cut the USD/JPY positions that made most of the gain and were scrapped."],
    ["Day-open bands", "Trades on every pair; on five pairs it made 60–225 trades each in the simulation, and tuning "
                       "picked a 0.5% take-profit and a 1.5% stop."],
    ["News engine", "First day: about 460 articles from 8 feeds and GDELT; top words dollar, rate, usd, bank. Mentions and "
                    "tone enter the model once enough days are logged."],
], [2.2, 4.7])]
S += [p("The honest reading: the default portfolio's gain is concentrated in one pair and one period, and none of the new "
        "signals has a significant edge on its own after costs. Their value so far is as features; the Strategies menu "
        "switches any strategy off to compare.", NOTE)]

# ---------------------------------------------------------------- this round
S += [p("8. The latest round, step by step", H2), table([
    ["#", "Request", "What was done", "Status"],
    ["1", "5-minute data for the missing pairs; every currency once against the dollar",
     "USD/CHF, USD/HKD, USD/SGD from HistData (1.9 M, 1.2 M, 1.3 M candles). CNY has no free 5-minute data: daily from "
     "FRED and hourly CNH from Yahoo instead. CHY read as CHF.", status("done")],
    ["2", "CPI when published; rebalance check when USD-related",
     "CPI for all 10 economies; every US CPI release date and time; a rebalance check on the first bar after each US "
     "release (now always on); CPI surprise in the model.", status("done")],
    ["3", "Cointegration and pairs trading (1.25σ in, 2σ out, trailing stop, flag over-trading)",
     "Engle-Granger scan, quarterly walk-forward book, flags per spread, Pairs page with entry, stop and window to tune. "
     "No significant edge, so used as a feature.", status("done")],
    ["4", "Day-open bands from the bullish/bearish view", "Day-open strategy on the model's daily bias, bands tuned.",
     status("done")],
    ["5", "News engine, top 10 keywords, multi-site distribution, as live as possible",
     "Separate engine: RSS every 5 min, GDELT every 15; News page redraws each minute with top words, words by site, "
     "currency mentions, headlines. No API key needed.", status("done")],
    ["6", "VIX; volume as implied volatility", "HAR + volume forecast per pair, checked against EVZ; model features "
                                               "(the regime filter was later scrapped); VIX as features.", status("done")],
    ["7", "Integrate everything", "One feature store and walk-forward model; its bias drives day-open; CPI drives the "
                                  "rebalance check; Signals page.", status("done")],
    ["8", "One-glance architecture picture", "Layered 3D picture; Architecture page.", status("done")],
    ["9", "This report", "You are reading it.", status("done")],
], [0.25, 1.9, 3.95, 0.8])]

# ---------------------------------------------------------------- all prompts
S += [PageBreak(), p("9. Every idea and request so far", H2),
      p("Summarized, not word for word, in the order they were made. The status column says where each stands.")]
REQ = [
    ("12 Nov", "Connect the local folder to GitHub; keep docs local", "done"),
    ("12 Nov", "Follow the course plan with our choices on D1, D2, D3, D9", "done"),
    ("12 Nov", "Portfolio of 5 pairs (EUR/JPY later); a Streamlit page showing everything", "done"),
    ("12 Nov", "It is algo trading, not data science: equity curve, end-to-end trades, entries/exits, rebalancing, 0.01% "
               "costs, 2.5% trailing stops, volatility slippage, drawdown", "done"),
    ("12 Nov", "About section with a summary and the founders, expandable", "done"),
    ("12 Nov", "Methodology section with a block diagram (rebalance check every 4 hours)", "done"),
    ("13 Nov", "Keep the data hidden on GitHub", "done"),
    ("20 Nov", "Nelstein1 strategy (x, y, z, w), backtest and judge it; buttons; reverse it on USD/JPY; tune y and w per pair",
     "done"),
    ("25 Nov", "Remove Claude as co-author or contributor", "done"),
    ("25 Nov", "Pipeline where any block is replaceable; rebalance sweep 30 min – 48 h; seasonality by AIC/BIC", "done"),
    ("25 Nov", "Handover document for the teammate", "done"),
    ("25 Nov", "MACD strategy", "done"),
    ("25 Nov", "News as an indicator: how much it matters, what matters most, papers, sources list, summary report with "
               "positive and negative impacts", "done"),
    ("26 Nov", "Implied volatility for FX from free futures data", "done"),
    ("2 Dec", "Free high-granularity (5-minute) data for six pairs, as long as possible", "done"),
    ("2 Dec", "Summary of strategy idea 1 (Nelstein2: 2-hour trend, 5-minute entries, volatility sizing)", "partly"),
    ("2 Dec", "Volume, implied volatility and VIX data to match", "done"),
    ("2 Dec", "Sharp-move strategy on each pair's best bar length with a 4% stop, tunable; on top of Austin's work",
     "done"),
    ("2 Dec", "More visualizations and animations; rank pairs by drawdown and turnover", "done"),
    ("2 Dec", "Rebalancing replay; gains green, losses red; cache only fixed data; faint lines when not trading", "done"),
    ("2 Dec", "Allocation by pair on the Portfolio page, animated and slower", "done"),
    ("2 Dec", "Simple main page with key charts and metrics; tabs in a connected flow", "done"),
    ("2 Dec", "Stress test with user controls; past crises by year and future scenarios", "done"),
    ("2 Dec", "Each pair's contribution on the Overview", "done"),
    ("2 Dec", "Research PDF on the most used strategies; GARCH(p,q) by BIC with mean-variance weights and a daily "
              "no-trade band; returns vs costs by pair; smoother 3D", "done"),
    ("2 Dec", "General and per-strategy settings; smoother rebalancing; currency volumes in the research PDF", "done"),
    ("3 Dec", "GARCH on 15 min, 30 min, 2 h, 4 h; the research note's suggestions as a separate checklist", "done"),
    ("3 Dec", "The nine steps of section 8", "done"),
    ("3 Dec", "Every strategy on by default; a Strategies menu; Estimation's names upright; a clean exe build", "done"),
    ("3 Dec", "5-minute data from 2015; no per-strategy settings; Improvements page removed, eight improvements always on; "
              "ten steps on one line", "done"),
]
S += [table([["When", "Idea or request", "Status"]] + [[d, t, status(s)] for d, t, s in REQ], [0.7, 5.35, 0.85])]

# ---------------------------------------------------------------- next
S += [p("10. What is still open", H2)] + bullets([
    "<b>Tune the day-open bands and the pairs thresholds</b> (the request said the 1% / 3% and 1.25σ / 2σ were starting "
    "numbers). Both are tuned on the app's Tuning page now, pairs trading as a strategy.",
    "<b>Nelstein2</b> (2-hour trend reversal with 5-minute entries inside a band, sized by volatility): summarized and "
    "studied, not yet a strategy block.",
    "<b>Co-movement in the optimizer</b>: one daily clock and a covariance matrix across strategy–pairs (open item P4/P6).",
    "<b>Diversification</b>: every strategy now trades all nine pairs, but most of the gain still comes from USD/JPY; "
    "trend strategies lose on the HKD peg, where costs outweigh the moves.",
    "<b>A SORA series for SGD</b>: no free source could be fetched, so SGD takes the USD rate for now.",
    "<b>News history</b>: the model gets news features only once the engine has logged enough days; a historical news "
    "source would make them usable at once.",
    "<b>Open course decisions</b> D4–D8 and D10–D12 (Austin's log), and the margin-breach report that nothing produces yet.",
])
S += [p("11. What we still need from you", H2), table([
    ["Item", "Why", "Needed?"],
    ["A news API key (for example NewsAPI, Finnhub or Marketaux)", "Years of past headlines, so news features can be trained "
     "now instead of after months of logging. The live engine works without one.", "Optional"],
    ["CPI consensus forecasts (economists' expected numbers)", "A true CPI surprise is actual minus expected; we use a proxy "
     "(the month's change against its usual size). Usually from Bloomberg, Refinitiv or a paid calendar.", "Optional"],
    ["A paid or Dukascopy source for 5-minute CNY/CNH", "No free 5-minute renminbi data; Dukascopy rate-limited us.",
     "Optional"],
    ["Hourly files for more pairs", "To run the strategies (not just the research) on CHF, HKD, SGD, CNY.", "If wanted"],
    ["Decisions on the open items above", "Which to do next, and the tuned day-open and pairs numbers.", "Yes"],
], [2.2, 3.85, 0.85])]

# ---------------------------------------------------------------- app pages
S += [p("12. The app's pages", H2), table([
    ["Page", "What it shows"],
    ["Overview", "Return, drawdown, Sharpe, win rate, equity, each pair's contribution, monthly P&amp;L"],
    ["1 Data … 10 Trades", "The flow, on one line: data, tuning (with the validation report), strategy trades, "
                           "estimation, optimizer, portfolio, rebalancing, GARCH book, stress test, every trade and order"],
    ["Signals", "The feature store's sources, the model's view today, its weights and hit rate by year, volume-implied "
                "volatility against EVZ, inflation by economy, the next US CPI"],
    ["Pairs", "Cointegration scan, the walk-forward pairs book with flags, and thresholds to retune"],
    ["News", "Live: top 10 words, words by site, currency mentions, latest headlines (redraws every minute)"],
    ["Architecture", "The one-picture overview"],
    ["Studies", "Sharp moves and pair rankings"],
    ["Settings, Strategies, About", "Settings for every strategy alike; which strategies run; the project and its founders"],
], [1.6, 5.3])]

doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch, topMargin=0.7 * inch,
                        bottomMargin=0.8 * inch, title="FX Strategy Portfolio: project report",
                        author="Austin DeCicco and Neel Barve")
doc.build(S, onFirstPage=footer, onLaterPages=footer)
print(OUT, OUT.stat().st_size // 1024, "KB")
