"""The formulas behind the app's metrics, shown by the ƒx buttons (components.formula).

Each one is written from the code that computes the number, and checked against it:
fxsim/measures.py (return, risk and ratio measures; trade statistics), fxsim/estimation.py (per-trade
estimates), fxsim/optimizer.py (objectives, frontier), fxsim/tuning.py (scores), fxsim/portfolio.py
(equity, leverage, average cost and what a sale realizes), fxsim/pipeline.py (the blind book and the steps
from it to the portfolio) and fxapp/pages/estimation.py (standard error). The math is LaTeX, drawn by MathJax
through dcc.Markdown(mathjax=True); MathJax ships inside Dash, so it works offline. Bodies use <<name>>
placeholders, filled from the run's settings, since LaTeX braces and f-strings don't mix. A "$" starts math
in these bodies, so money is written with the dollar sign escaped by a backslash (the notional, from context()).
"""
import re

from fxsim.config import HOURS_PER_YEAR
from fxsim.measures import MEASURES
from fxsim.optimizer import OBJECTIVES

from . import compute
from . import settings as S

# What r_t, E_t and the period mean for each place a measure is taken.
BASES = {
    "portfolio": {
        "r_def": "the portfolio's return in hour $t$: the hour's change in equity, after all costs, with carry and interest",
        "E_def": r"E_t = \prod_{s \le t} (1 + r_s)",
        "span": "the simulation",
        "note": "Equity compounds: each hour's return is on the equity at that time.",
    },
    "strategy": {
        "r_def": "the strategy's P&L in hour $t$ ÷ its fixed <<notional>> notional",
        "E_def": r"E_t = 1 + \sum_{s \le t} r_s",
        "span": "the period",
        "note": "Returns add: each trade is sized at the same fixed notional, so nothing compounds.",
    },
    "tuning": {
        "r_def": r"the return pooled across the <<P>> pairs at equal notional, $r_t = \tfrac{1}{P}\sum_{p} r_{t,p}$, "
                 "with all costs and the trailing stop",
        "E_def": r"E_t = 1 + \sum_{s \le t} r_s",
        "span": "the window being scored",
        "note": "Returns add: every pair trades at the same fixed notional, so nothing compounds.",
    },
}
TRADE_SCOPES = {
    "portfolio": "the portfolio's closed trades in the simulation",
    "strategy": "the strategy's closed trades on the pair, in the period",
}

H_LINE = r"$H = 6{,}240$: trading hours in a year (24 × 260 weekdays; weekends have no bars)"
assert HOURS_PER_YEAR == 6240, "the formula text quotes this number"

# ---- Return, risk and ratio measures (fxsim/measures.py, compute_measures) ------------------------------
MEASURE_BODIES = {
    "total_return": {
        "portfolio": r"""$$R = \prod_{t=1}^{n} (1 + r_t) - 1 = \frac{\text{final equity}}{\text{starting capital}} - 1$$

- $r_t$: <<r_def>>
- $n$: hours in <<span>>""",
        "fixed": r"""$$R = \sum_{t=1}^{n} r_t = \frac{\text{total P\&L}}{\text{notional}}$$

- $r_t$: <<r_def>>
- $n$: hours in <<span>>""",
    },
    "annual_return": r"""$$R_{\text{yr}} = (1 + R)^{H/n} - 1$$

- $R$: total return over the $n$ hours, <<R_def>>
- <<H_line>>
- $n$: hours in <<span>>

If $R$ is −100% or worse, the annualized return is −100%.""",
    "std": r"""$$\sigma = \sqrt{H} \cdot \sqrt{\frac{1}{n-1} \sum_{t=1}^{n} \left(r_t - \bar{r}\right)^2}$$

- $r_t$: <<r_def>>; $\bar{r}$: their mean
- $n$: hours in <<span>>
- <<H_line>>

The sample standard deviation of hourly returns, scaled to a year.""",
    "downside_dev": r"""$$\sigma_{\downarrow} = \sqrt{H} \cdot \sqrt{\frac{1}{n} \sum_{t=1}^{n} \min(r_t,\, 0)^2}$$

- $r_t$: <<r_def>>
- $n$: hours in <<span>>
- <<H_line>>

Every hour counts in the average; an hour with a gain counts as zero.""",
    "max_drawdown": r"""$$D = \max_{t} \left(1 - \frac{E_t}{\max_{s \le t} E_s}\right)$$

- $E_t$: equity after hour $t$ as a multiple of the start, $<<E_def>>$, with $E_0 = 1$ counted as a peak
- $r_t$: <<r_def>>

The deepest fall from a running peak, as a fraction of that peak.""",
    "drawdown": r"""$$d_t = \frac{E_t}{\max_{s \le t} E_s} - 1$$

- $E_t$: equity after hour $t$ as a multiple of the start, $<<E_def>>$, with $E_0 = 1$ counted as a peak
- $r_t$: <<r_def>>

The chart plots $d_t$; its lowest point is the max drawdown.""",
    "cvar": r"""$$\text{CVaR} = -\frac{1}{k} \sum_{i=1}^{k} r_{(i)}, \qquad k = \max\left(\lfloor 0.05\, n \rfloor,\ 1\right)$$

- $r_{(1)} \le r_{(2)} \le \dots$: the hourly returns sorted from the worst
- $r_t$: <<r_def>>; $n$: hours in <<span>>

The average loss in the worst 5% of hours, as a positive number.""",
    "sharpe": r"""$$S = \frac{R_{\text{yr}} - c}{\sigma}$$

- $R_{\text{yr}} = (1 + R)^{H/n} - 1$: annualized return, from the total return $R$ (<<R_def>>)
- $c$: the cash rate, the USD policy rate: <<cash>>
- $\sigma$: annualized standard deviation of hourly returns, $\sqrt{H} \cdot \operatorname{sd}(r_t)$
- $r_t$: <<r_def>>; $n$: hours in <<span>>
- <<H_line>>

The yearly return above cash per unit of yearly volatility. It uses the annualized return, not the mean hourly return scaled up.""",
    "sortino": r"""$$\text{Sortino} = \frac{R_{\text{yr}} - c}{\sigma_{\downarrow}}$$

- $R_{\text{yr}} = (1 + R)^{H/n} - 1$: annualized return, from the total return $R$ (<<R_def>>)
- $c$: the cash rate, the USD policy rate: <<cash>>
- $\sigma_{\downarrow} = \sqrt{H} \cdot \sqrt{\tfrac{1}{n} \sum_t \min(r_t, 0)^2}$: downside deviation; every hour counts, a gain as zero
- $r_t$: <<r_def>>; $n$: hours in <<span>>
- <<H_line>>""",
    "calmar": r"""$$\text{Calmar} = \frac{R_{\text{yr}}}{D}$$

- $R_{\text{yr}} = (1 + R)^{H/n} - 1$: annualized return, from the total return $R$ (<<R_def>>)
- $D$: max drawdown, the deepest fall from a running peak of equity, $\max_t \left(1 - E_t / \max_{s \le t} E_s\right)$
- $E_t$: equity as a multiple of the start, $<<E_def>>$
- <<H_line>>

No cash rate is taken off, unlike Sharpe and Sortino.""",
}
MEASURE_TITLES = {"total_return": "Total return", "annual_return": "Annualized return", "std": "Standard deviation",
                  "downside_dev": "Downside deviation", "max_drawdown": "Max drawdown", "drawdown": "Drawdown",
                  "cvar": "CVaR (worst 5% of hours)", "sharpe": "Sharpe ratio", "sortino": "Sortino ratio",
                  "calmar": "Calmar ratio"}
R_DEFS = {"portfolio": r"$R = \prod_t (1 + r_t) - 1$", "strategy": r"$R = \sum_t r_t$", "tuning": r"$R = \sum_t r_t$"}

# ---- Trade statistics (fxsim/measures.py, trade_stats) -----------------------------------------------
P_LINE = "- $P_i$: trade $i$'s net P&L in USD: price move plus carry, less slippage and transaction costs"
TRADE_BODIES = {
    "win_rate": ("Win rate", r"""$$\text{Win rate} = \frac{N_{+}}{N}$$

- $N$: <<scope>>
- $N_{+}$: those with $P_i > 0$
<<P_line>>

A trade that breaks even is not a win."""),
    "profit_factor": ("Profit factor", r"""$$\text{Profit factor} = \frac{\sum_{P_i > 0} P_i}{\left|\, \sum_{P_i \le 0} P_i \,\right|}$$

<<P_line>>
- the trades: <<scope>>

Gross profit over gross loss: above 1, the winners made more than the losers lost. Blank when no trade lost."""),
    "avg_win": ("Average win", r"""$$\bar{P}_{+} = \frac{1}{N_{+}} \sum_{P_i > 0} P_i$$

<<P_line>>
- $N_{+}$: trades with $P_i > 0$, among <<scope>>"""),
    "avg_loss": ("Average loss", r"""$$\bar{P}_{-} = \frac{1}{N_{-}} \sum_{P_i \le 0} P_i$$

<<P_line>>
- $N_{-}$: trades with $P_i \le 0$, among <<scope>>

A trade that broke even counts here, at zero."""),
    "expectancy": ("Net P&L per trade", r"""$$\bar{P} = \frac{1}{N} \sum_{i=1}^{N} P_i$$

<<P_line>>
- $N$: <<scope>>"""),
    "avg_hours": ("Average hours held", r"""$$\bar{h} = \frac{1}{N} \sum_{i=1}^{N} h_i$$

- $h_i$: clock hours from the fill that opened trade $i$ to the fill that closed it, nights and weekends included
- $N$: <<scope>>"""),
}

# ---- Per-trade estimates (fxsim/estimation.py; standard error in fxapp/pages/estimation.py) -----------
EST_TRADES = ("- $N$: the strategy–pair's trades in the estimation period, each at the fixed <<notional>> notional\n"
              "- $g_i$: trade $i$'s return before costs, price move plus carry, ÷ notional")
EST_BODIES = {
    "est_before": ("Expected return before costs", r"""$$\bar{g} = \frac{1}{N} \sum_{i=1}^{N} g_i$$

<<est_trades>>

In basis points: 1 bp = 0.01%."""),
    "est_after": ("Expected return after costs", r"""$$\bar{x} = \frac{1}{N} \sum_{i=1}^{N} x_i$$

- $x_i$: trade $i$'s return after slippage and transaction costs, carry included, ÷ notional
- $N$: the strategy–pair's trades in the estimation period

In basis points: 1 bp = 0.01%."""),
    "est_excess": ("Expected return after costs and cash", r"""$$\mu = \bar{x} - \frac{1}{L} \cdot \bar{c}, \qquad \bar{c} = \frac{1}{N} \sum_{i=1}^{N} c_i$$

- $\bar{x}$: mean return per trade after costs
- $c_i$: <<c_i>>
- $1/L$: margin posted per dollar of notional, with $L$ = the leverage cap, <<cap>>×, so <<margin>>
- $N$: the strategy–pair's trades in the estimation period

The second term is the cash interest the margin gives up while a trade is open. Only strategy–pairs with $\mu > 0$ can get money, and $\mu$ is the reward the optimizer uses."""),
    "est_std": ("Standard deviation per trade", r"""$$s = \sqrt{\frac{1}{N-1} \sum_{i=1}^{N} \left(g_i - \bar{g}\right)^2}$$

<<est_trades>>
- $\bar{g}$: their mean

Measured before costs. It is the risk $\sigma$ the optimizer uses."""),
    "est_downside": ("Downside deviation per trade", r"""$$\delta = \sqrt{\frac{1}{N} \sum_{i=1}^{N} \min(y_i,\, 0)^2}, \qquad y_i = x_i - \frac{1}{L} \cdot c_i$$

- $x_i$: trade $i$'s return after slippage and transaction costs, carry included, ÷ notional
- $c_i$: <<c_i>>
- $1/L$ = <<margin>>: margin per dollar of notional
- $N$: the strategy–pair's trades in the estimation period

The $y_i$ average to the expected return after costs and cash, $\mu$. Every trade counts; one that made money counts as zero. It is the risk the best-Sortino objective uses."""),
    "est_se": ("Standard error", r"""$$\text{SE} = \frac{s}{\sqrt{N}}$$

- $s$: standard deviation per trade, before costs
- $N$: the strategy–pair's trades in the estimation period

The chart's bars run from $\mu - 2\,\text{SE}$ to $\mu + 2\,\text{SE}$, where $\mu$ is the expected return after costs and cash."""),
    "est_win_rate": ("Win rate", r"""$$\text{Win rate} = \frac{N_{+}}{N}$$

- $N$: the strategy–pair's trades in the estimation period
- $N_{+}$: those with a return after costs above zero"""),
    "est_hours": ("Hours held", r"""$$\bar{h} = \frac{1}{N} \sum_{i=1}^{N} h_i$$

- $h_i$: clock hours from trade $i$'s entry to its exit, nights and weekends included
- $N$: the strategy–pair's trades in the estimation period"""),
    "est_chart": ("Expected return per trade, ranked", r"""Each row is one strategy–pair, best first:

$$\text{dot} = \mu = \bar{x} - \frac{1}{L} \cdot \frac{1}{N} \sum_{i=1}^{N} c_i, \qquad \text{whisker: } \mu \pm 2\,\frac{s}{\sqrt{N}}$$

- $\bar{x}$: mean return per trade after costs; $1/L$ = <<margin>>
- $c_i$: <<c_i>>
- $s$: standard deviation per trade; $N$: trades in the estimation period

Filled dots have $\mu > 0$ and can get money. A whisker that crosses zero means the estimate can't be told apart from zero."""),
}

# ---- Portfolio account (fxsim/portfolio.py) ----------------------------------------------------------
LEVERAGE_BODY = ("Average leverage", r"""$$\bar{\ell} = \frac{1}{n} \sum_{t=1}^{n} \frac{G_t}{E_t}$$

- $G_t$: gross notional at the close of hour $t$: every open position's size in USD, longs and shorts added
- $E_t$: equity at the close of hour $t$
- $n$: hours in the simulation""")

# ---- Optimizer (fxsim/optimizer.py) -------------------------------------------------------------------
W_LINES = r"""- $w_i$: weight of open signal $i$, notional ÷ equity, never negative
- $\mu_i$: its expected return per trade after costs and cash (Estimation); only $\mu_i > 0$ can get weight
- $\sigma_i$: its standard deviation per trade (Estimation)
- $L$ = <<cap>>×: leverage cap; $X$ = <<expo>>×: cap on any one non-USD currency's net exposure"""
OBJECTIVE_BODIES = {
    "ratio": (OBJECTIVES["ratio"], r"""$$w_i = k \cdot \frac{\mu_i}{\sigma_i^2}, \qquad k \text{ as large as } \sum_i w_i \le L \text{ and } |\text{net exposure}| \le X \text{ allow}$$

<<W_lines>>

With trades treated as independent, reward $\sum_i w_i \mu_i$ over risk $\sqrt{\sum_i w_i^2 \sigma_i^2}$ is highest with weights in proportion to $\mu_i / \sigma_i^2$; the caps then set the size."""),
    "sortino": (OBJECTIVES["sortino"], r"""$$w_i = k \cdot \frac{\mu_i}{\delta_i^2}, \qquad k \text{ as large as } \sum_i w_i \le L \text{ and } |\text{net exposure}| \le X \text{ allow}$$

<<W_lines>>
- $\delta_i$: its downside deviation per trade, after costs and cash (Estimation)

Best Sharpe with the downside deviation in place of the standard deviation: with trades treated as independent, reward $\sum_i w_i \mu_i$ over downside $\sqrt{\sum_i w_i^2 \delta_i^2}$ is highest with weights in proportion to $\mu_i / \delta_i^2$. Only losses after costs and cash count as risk, so a signal whose trades fall short less often gets more."""),
    "max_return": (OBJECTIVES["max_return"], r"""$$\max_{w \ge 0} \; \sum_i w_i \mu_i \quad \text{subject to} \quad \sum_i w_i \le L, \;\; |\text{net exposure}| \le X$$

<<W_lines>>

No risk is weighed: the cap goes to the open signal with the highest expected return, and on to the next only where the currency cap stops it. Solved exactly as a linear program."""),
    "max_reward": (OBJECTIVES["max_reward"], r"""$$\max_{w \ge 0} \; \sum_i w_i \mu_i - \sum_i \kappa_i \left| w_i - w_i^{\text{now}} \right|$$

subject to $\sqrt{\sum_i w_i^2 \sigma_i^2} \le$ the risk cap, <<risk_cap>>% of equity per trade, $\sum_i w_i \le L$, and $|\text{net exposure}| \le X$.

<<W_lines>>
- $\kappa_i$: trading cost per unit of weight changed, charged only on a position already held (a new one's entry cost is already in $\mu_i$)"""),
    "min_risk": (OBJECTIVES["min_risk"], r"""$$\min_{w \ge 0} \; \sqrt{\sum_i w_i^2 \sigma_i^2}$$

subject to $\sum_i w_i \mu_i - \sum_i \kappa_i \left| w_i - w_i^{\text{now}} \right| \ge$ the reward floor, <<floor>>% of equity per trade, $\sum_i w_i \le L$, and $|\text{net exposure}| \le X$.

<<W_lines>>
- $\kappa_i$: trading cost per unit of weight changed, charged only on a position already held

If no mix reaches the floor, the positions are kept and the rebalance is flagged unreachable."""),
}
FRONTIER_BODY = ("Efficient frontier", r"""For each expected return $r$, from zero to the most the caps allow, the least risk that reaches it:

$$\min_{w \ge 0} \; \sqrt{\sum_i w_i^2 \sigma_i^2} \quad \text{subject to} \quad \sum_i w_i \mu_i \ge r, \;\; \sum_i w_i \le L, \;\; |\text{net exposure}| \le X$$

<<W_lines>>

The x axis is the risk $\sqrt{\sum_i w_i^2 \sigma_i^2}$ and the y axis the reward $\sum_i w_i \mu_i$, both per trade in % of equity. No trading cost is charged here. Up to the leverage cap the line is straight: the same mix held at a smaller size scales risk and reward together, and the rest stays in cash. It bends where the cap starts to bind; beyond that, more reward means leaning on the best signals. The orange point is the optimizer's choice at that rebalance. The held weights listed under the chart are what was traded: a resize smaller than <<min_trade>>% of equity is skipped, so they can differ slightly.""")
REBALANCE_BODY = ("Expected return and risk of a rebalance", r"""$$\text{Expected return} = \sum_i w_i \mu_i, \qquad \text{Risk} = \sqrt{\sum_i w_i^2 \sigma_i^2}$$

- $w_i$: the weights the optimizer chose, notional ÷ equity
- $\mu_i$, $\sigma_i$: each signal's expected return after costs and cash, and standard deviation, per trade (Estimation)

Per trade, in % of equity, with trades treated as independent. The New weights column shows what was traded: resizing a held position by less than <<min_trade>>% of equity is skipped, so it can differ slightly from the $w_i$ here.""")

# ---- Positions and the blind book (fxsim/portfolio.py simulate; fxsim/pipeline.py optimizer_steps) ----------
HELD_LINE = ("- $U$: the P&L of the units held that no sale has taken out yet: price moves and carry since they were "
             "bought, less the cost of buying them")
POSITION_BODIES = {
    "avg_cost": ("Average cost", r"""$$\bar{p} = p - \frac{U + R}{d \cdot n \cdot q}$$

- $n$: units held, in the pair's first currency; $d$: +1 for a long, −1 for a short
- $p$: the price now; $q$: USD per unit of the pair's second currency (1 for a pair quoted in USD)
<<held_line>>
- $R$: what the signal's sales have realized so far

The break-even price: closing the rest at $\bar{p}$ leaves the signal's whole P&L at zero. It is what was paid, plus adds, minus what sales took out, with costs and carry, per unit held. A position is one signal's life, however often it is resized, dropped or bought back. A sale at a profit lowers a long's average cost and raises a short's."""),
    "sale_pnl": ("Realized on a sale", r"""$$P = \frac{s}{n} \, U - c$$

- $s$: units sold (cut back or closed); $n$: units held before the sale
<<held_line>>
- $c$: the sale's own cost, its share of the order's transaction cost and slippage

A signal's sales add up to its whole P&L; the last one takes whatever is left."""),
    "blind_book": ("Blind book", r"""$$w_{i,t} = \frac{L}{n_t}$$

- $w_{i,t}$: the size of open signal $i$ at hour $t$, notional ÷ equity
- $n_t$: the number of signals open at hour $t$; $L$ = <<cap>>×: the leverage cap
- the signals: the ones the portfolio gets, from the strategy–pairs with an expected return above zero after costs and cash

Each signal is bought at its own fill, the next bar's open, and closed on the strategy's exit or stop. Whenever a signal opens or closes, every open position is reset to the equal split at that bar's open (after a stop, at the next one). Nothing else trades: no rebalance checks, no estimates and no resizing for drift. A resize under <<min_trade>>% of equity is skipped. The account, costs, carry and interest are the portfolio's."""),
    "optimizer_effect": ("Optimizer's effect", r"""$$\Delta = E^{\text{portfolio}}_T - E^{\text{blind}}_T$$

- $E_T$: each book's equity at the end of the simulation; both start with the same capital, so $\Delta$ is also the difference in P&L

Split by cause, it is a chain of full runs from the blind book to the portfolio, each adding one of the portfolio's rules:

$$\Delta = \sum_{k=1}^{4} \left( E^{(k)}_T - E^{(k-1)}_T \right)$$

with $E^{(0)}$ the blind book and $E^{(4)}$ the portfolio. Each effect is measured with the rules before it in place, so another order would split the gap a little differently."""),
}

# ---- Tuning scores (fxsim/tuning.py) ------------------------------------------------------------------
TUNING_BODIES = {
    "score": ("Tuning score", "Each parameter set's score is its <<measure>> over a window of the tuning period, on the "
              "pooled hourly returns:\n\n<<measure_body>>"),
    "in_sample": ("In-sample score", "The <<measure>> of the set that scored best over the training window, on that "
                  "same window.\n\n<<measure_body>>"),
    "out_of_sample": ("Out-of-sample score", "The <<measure>> of the set picked on the training window, on the test block "
                      "that follows it, which the pick never saw.\n\n<<measure_body>>"),
    "mean_test_fold": ("Mean test fold", r"""$$\frac{1}{K} \sum_{k=1}^{K} \text{score}_k$$

- $\text{score}_k$: the set's <<measure>> on test fold $k$ (folds without a score are left out)
- $K$: the number of folds

<<measure_body>>"""),
    "worst_fold": ("Worst fold", "The set's worst <<measure>> across the test folds: the lowest, or the highest for a risk "
                   "measure.\n\n<<measure_body>>"),
    "full_period": ("Full period", "The set's <<measure>> over the whole tuning period.\n\n<<measure_body>>"),
    "stitched": ("Walk-forward out-of-sample score", "The <<measure>> of the test blocks joined end to end, each block "
                 "traded with the set picked on the training window just before it.\n\n<<measure_body>>"),
    "windows": ("Walk-forward windows", "For each window, **in-sample** is the <<measure>> of the set that scored best over "
                "the training window, on that window; **out-of-sample** is the same set's <<measure>> on the test block "
                "right after it. The windows then roll forward by one test block.\n\n<<measure_body>>"),
    "folds": ("K-fold cross-validation", "The tuning period is cut into <<folds>> blocks. For each fold, **in-sample** is the "
              "<<measure>> of the set that scored best on the other blocks, minus <<embargo>> bars on each side of the test "
              "block; **out-of-sample** is that set's <<measure>> on the test block.\n\n<<measure_body>>"),
}


PERIOD_NAMES = {"tune": "the tuning period", "est": "the estimation period", "sim": "the simulation"}


def _cash_text(s: dict, period: str | None) -> str:
    """How a Sharpe or Sortino's cash rate reads: the USD policy rate's average over the hours measured."""
    if period is None:  # tuning scores each window against cash over that window
        return "its average over the hours scored, so each window has its own (Data page)"
    avg = compute.cash_pct(s, period)
    if avg is None:
        return "its average over the same hours (Data page)"
    return f"{avg:.2f}% a year on average over {PERIOD_NAMES[period]} (Data page)"


def context(s: dict, basis: str = "portfolio", period: str | None = None) -> dict:
    """The numbers a formula quotes, from a run's settings. period: the settings' period that a "strategy" basis
    measures (the Strategy trades page's choice); a "portfolio" basis is the simulation."""
    period = "sim" if basis == "portfolio" else period if basis == "strategy" else None
    est = compute.cash_pct(s, "est")
    c_i = ("what a dollar of idle cash earned at the USD policy rate while trade $i$ was open, hour by hour"
           + (f"; the rate averaged {est:.2f}% a year over the estimation period" if est is not None else ""))
    return {"basis": basis, "cash": _cash_text(s, period), "c_i": c_i, "notional": rf"\${S.execution(s).notional:,.2f}",
            "cap": f"{s['leverage_cap']:g}", "margin": f"{1 / s['leverage_cap']:g}", "expo": f"{s['expo_cap']:g}",
            "risk_cap": f"{s['risk_cap_pct']:g}", "floor": f"{s['floor_pct']:g}", "measure": s["measure"],
            "objective": s["objective"], "P": str(len(s["pairs"] or [])), "folds": str(s["folds"]),
            "embargo": str(s["embargo"]), "min_trade": f"{s['min_trade_pct']:g}"}


def _fill(text: str, ctx: dict, basis: str) -> str:
    b = BASES.get(basis, BASES["portfolio"])
    for _ in range(3):  # placeholders can hold placeholders
        for name, value in {"r_def": b["r_def"], "E_def": b["E_def"], "span": b["span"], "R_def": R_DEFS.get(basis, ""),
                            "H_line": H_LINE, "P_line": P_LINE, "scope": TRADE_SCOPES.get(basis, TRADE_SCOPES["portfolio"]),
                            "est_trades": EST_TRADES, "W_lines": W_LINES, "held_line": HELD_LINE, **ctx}.items():
            text = text.replace(f"<<{name}>>", str(value))
    return text


def _measure(key: str, basis: str) -> str:
    body = MEASURE_BODIES[key]
    if isinstance(body, dict):
        body = body["portfolio" if basis == "portfolio" else "fixed"]
    return body + ("\n\n" + BASES[basis]["note"] if basis in BASES else "")


def _display(body: str) -> str:
    """Dash's Markdown draws $$...$$ as a centered equation only when each $$ is on its own line."""
    return re.sub(r"\$\$(.+?)\$\$", lambda m: "$$\n" + m.group(1).strip() + "\n$$", body)


def render(key: str, ctx: dict) -> tuple[str, str]:
    """(title, markdown with math) for a formula key, in the context's basis."""
    title, body = _render(key, ctx)
    return title, _display(body)


def _render(key: str, ctx: dict) -> tuple[str, str]:
    basis = ctx.get("basis", "portfolio")
    if key in MEASURE_BODIES:
        return MEASURE_TITLES[key], _fill(_measure(key, basis), ctx, basis)
    if key in TRADE_BODIES:
        title, body = TRADE_BODIES[key]
        return title, _fill(body, ctx, basis)
    if key in EST_BODIES:
        title, body = EST_BODIES[key]
        return title, _fill(body, ctx, basis)
    if key == "leverage":
        return LEVERAGE_BODY[0], _fill(LEVERAGE_BODY[1], ctx, basis)
    if key == "objective":
        title, body = OBJECTIVE_BODIES[ctx["objective"]]
        return f"Objective: {title[0].lower() + title[1:]}", _fill(body, ctx, basis)
    if key == "frontier":
        return FRONTIER_BODY[0], _fill(FRONTIER_BODY[1], ctx, basis)
    if key == "rebalance":
        return REBALANCE_BODY[0], _fill(REBALANCE_BODY[1], ctx, basis)
    if key in POSITION_BODIES:
        title, body = POSITION_BODIES[key]
        return title, _fill(body, ctx, basis)
    if key.startswith("tuning_"):
        title, body = TUNING_BODIES[key[len("tuning_"):]]
        m = ctx["measure"]
        name = MEASURES[m][0]
        measure_title, measure_body = _render(m, {**ctx, "basis": "tuning"})
        return title, _fill(body.replace("<<measure>>", name).replace("<<measure_body>>",
                                                                       f"**{measure_title}**\n\n{measure_body}"), ctx, "tuning")
    raise KeyError(key)
