"""Optimizer: what the optimizer was worth against following the signals blindly, and what the rebalance checks
decided, apart from what the strategies did."""
import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, no_update

from .. import compute
from .. import formulas as F
from .. import theme as T
from ..components import card, data_table, formula, graph, grid, metric, note, page, simple_table, tiles
from fxsim.portfolio import SALE_KINDS

BOOK_COLOR = {"Portfolio": T.BLUE, "Blind book": T.ORANGE}
# What a position did, in the order a position lives (fxsim.portfolio: positions_log "kind").
KIND_NAMES = {"entry": "Opened", "re-entry": "Bought back after being dropped", "add": "Added to", "trim": "Cut back",
              "signal": "Closed by the strategy's exit", "rebalanced out": "Dropped by the optimizer",
              "trailing stop": "Closed by the trailing stop", "target": "Closed at the take-profit",
              "end of simulation": "Closed at the end of the simulation"}
VERBS = {"entry": "opened", "re-entry": "bought back", "add": "added", "trim": "cut back",
         "signal": "closed (strategy exit)", "rebalanced out": "dropped by the optimizer", "trailing stop": "stopped out",
         "target": "closed at the take-profit", "end of simulation": "closed at the end"}
ENTERED = {"first check": "At the first check", "later check": "At a later check", "between checks": "Between checks",
           "never": "Never held"}
EXITS = {"signal": "strategy exit", "trailing stop": "trailing stop", "target": "take-profit", "end": "end of simulation"}
STEP_LABELS = {"blind": "Blind book", "checks": "Wait for checks", "between": "Between-check entries",
               "drift": "Resize on drift", "weights": "Optimizer's weights"}


def _pair(asset: str) -> str:
    return asset.rsplit(" · ", 1)[-1]


def _price(pair: str, v) -> str:
    if v is None or v != v:
        return "—"
    return f"{v:,.3f}" if pair.endswith("JPY") else f"{v:,.5f}"


def _units(pair: str, u: float) -> str:
    return f"{abs(u):,.0f} {pair[:3]}"


def _event_text(row, with_name: bool = True) -> str:
    """A buy or a sale, for hover text. A sale says what it realized and where the signal's total stands."""
    pair = _pair(row.asset)
    who = f"<b>{T.asset_name(row.asset)}</b> " if with_name else ""
    head = f"{who}{VERBS.get(row.kind, row.kind)} {_units(pair, row.units)} at {_price(pair, row.price)}"
    if row.kind in SALE_KINDS:
        tail = f"realized {T.money(row.realized, signed=True)} · signal so far {T.money(row.signal_total, signed=True)}"
        if row.units_after > 0:
            tail += f"<br>average cost now {_price(pair, row.avg_cost)} · holding {_units(pair, row.units_after)}"
    else:
        tail = f"average cost now {_price(pair, row.avg_cost)} · holding {_units(pair, row.units_after)}"
    return f"{head}<br>{tail}"


def _books(run):
    vb = compute.versus_blind(run)
    return [("Portfolio", run.result["sim"]), ("Blind book", vb["blind"])]


def _equity_chart(books) -> go.Figure:
    """Both books' equity, hour by hour, with a dot at every sale (a cut or a close); its hover says what it realized.
    The lines don't answer hover (a dot sits on its line), and hover goes by time, so when both books sold at about
    the same hour both are listed."""
    fig = go.Figure()
    for name, sim in books:
        eq = sim["hourly"]["equity"]
        fig.add_scatter(x=eq.index, y=eq.values, name=name, mode="lines", line=dict(color=BOOK_COLOR[name], width=1.6),
                        legendgroup=name, hoverinfo="skip")
    for name, sim in books:
        eq = sim["hourly"]["equity"]
        log = sim["positions_log"]
        sales = log[log["kind"].isin(SALE_KINDS)]
        xs, ys, texts = [], [], []
        for t, g in sales.groupby("time", sort=True):
            xs.append(t)
            ys.append(float(eq.loc[t]))
            texts.append(f"<b>{name}</b> · {t:%Y-%m-%d %H:%M} UTC · equity {T.money(ys[-1])}<br>"
                         + "<br>".join(_event_text(row) for row in g.itertuples(index=False)))
        fig.add_scatter(x=xs, y=ys, mode="markers", name=f"{name} sales", legendgroup=name, hovertext=texts,
                        marker=dict(color=BOOK_COLOR[name], size=8, line=dict(color=T.SURFACE, width=1)),
                        hovertemplate="%{hovertext}<extra></extra>")
    return T.style(fig, height=360, yprefix="$", hover="x")


def _waterfall(steps, capital: float) -> go.Figure:
    pnl = [s["final"] - capital for s in steps]
    effects = [pnl[k] - pnl[k - 1] for k in range(1, len(pnl))]
    text = [T.money(pnl[0], signed=True)] + [T.money(e, signed=True) for e in effects] + [T.money(pnl[-1], signed=True)]
    hover = ([f"Blind book P&L {text[0]}"] + [f"{steps[k]['name']}: {text[k]}" for k in range(1, len(steps))]
             + [f"Portfolio P&L {text[-1]}"])
    fig = go.Figure(go.Waterfall(
        x=[STEP_LABELS[s["key"]] for s in steps] + ["Portfolio"], y=[pnl[0]] + effects + [0.0],
        measure=["absolute"] + ["relative"] * len(effects) + ["total"], text=text, textposition="outside",
        textfont=dict(color=T.INK2), cliponaxis=False, hovertext=hover, hovertemplate="%{hovertext}<extra></extra>",
        increasing=dict(marker=dict(color=T.SERIES[2])), decreasing=dict(marker=dict(color=T.SERIES[7])),
        totals=dict(marker=dict(color=T.MUTED)), connector=dict(line=dict(color=T.AXIS, width=1))))
    T.style(fig, height=340, yprefix="$", legend=False, hover="closest")
    fig.update_layout(margin=dict(t=34))  # room for the label above the tallest bar
    fig.update_xaxes(type="category")
    return fig


def _kind_table(books) -> html.Div:
    counts = {name: sim["positions_log"].groupby("kind")["cost"].agg(["size", "sum"]) for name, sim in books}
    rows = []
    for kind, label in KIND_NAMES.items():
        if not any(kind in c.index for c in counts.values()):
            continue
        row = [label]
        for name, _ in books:
            c = counts[name]
            row += [f"{int(c.loc[kind, 'size']):,}" if kind in c.index else "0",
                    T.money(float(c.loc[kind, "sum"])) if kind in c.index else T.money(0.0)]
        rows.append(row)
    total = ["Total"]
    for name, _ in books:
        total += [f"{int(counts[name]['size'].sum()):,}", T.money(float(counts[name]["sum"].sum()))]
    return simple_table(["What the position did", "Portfolio", "Costs", "Blind book", "Costs"], rows, total=total)


def _pair_table(m) -> html.Div:
    rows = []
    for asset, g in m.groupby("asset", sort=False):
        rows.append([html.Span([html.Span(className="swatch", style={"background": T.css_color(T.pair_color(_pair(asset)))}),
                                T.asset_name(asset)]),
                     f"{len(g):,}", f"{int((g['entered_p'] != 'never').sum()):,}",
                     T.money(g["net_pnl_p"].sum(), signed=True), T.money(g["net_pnl_b"].sum(), signed=True),
                     T.money((g["net_pnl_p"] - g["net_pnl_b"]).sum(), signed=True),
                     T.money(g["costs_p"].sum()), T.money(g["costs_b"].sum()),
                     T.money(g["carry_p"].sum(), signed=True), T.money(g["carry_b"].sum(), signed=True)])
    total = ["Total", f"{len(m):,}", f"{int((m['entered_p'] != 'never').sum()):,}",
             T.money(m["net_pnl_p"].sum(), signed=True), T.money(m["net_pnl_b"].sum(), signed=True),
             T.money((m["net_pnl_p"] - m["net_pnl_b"]).sum(), signed=True), T.money(m["costs_p"].sum()),
             T.money(m["costs_b"].sum()), T.money(m["carry_p"].sum(), signed=True), T.money(m["carry_b"].sum(), signed=True)]
    return simple_table(["Strategy · pair", "Signals", "Held by the portfolio", "Portfolio P&L", "Blind book P&L", "Gap",
                         "Portfolio costs", "Blind book costs", "Portfolio carry", "Blind book carry"], rows, total=total)


def _signal_rows(m) -> pd.DataFrame:
    if m.empty:  # nothing qualified, so neither book had a signal
        return pd.DataFrame(columns=["id"] + [c for c, _, _ in SIGNAL_COLUMNS])
    v = pd.DataFrame({
        "id": [f"{a}|{k}" for a, k in zip(m["asset"], m["signal"])],
        "name": m["asset"].map(T.asset_name), "side": m["side_p"],
        "opened": m["signal_entry_p"].dt.strftime("%Y-%m-%d %H:%M"), "closed": m["signal_exit_p"].dt.strftime("%Y-%m-%d %H:%M"),
        "exit": m["exit_reason_p"].map(lambda x: EXITS.get(x, x)), "entered": m["entered_p"].map(ENTERED),
        "p_entry": m["entry_price_p"].round(5), "p_avg": m["avg_cost_p"].round(5), "p_peak": m["peak_weight_p"].round(2),
        "p_pnl": m["net_pnl_p"].round(2),
        "b_entry": m["entry_price_b"].round(5), "b_avg": m["avg_cost_b"].round(5), "b_peak": m["peak_weight_b"].round(2),
        "b_pnl": m["net_pnl_b"].round(2), "gap": (m["net_pnl_p"] - m["net_pnl_b"]).round(2)})
    return v.astype(object).where(v.notna(), None)  # a signal never held has no prices: blank, not NaN


SIGNAL_COLUMNS = [("name", "Strategy · pair", "text"), ("side", "Side", "text"), ("opened", "Signal opened", "text"),
                  ("closed", "Signal closed", "text"), ("exit", "Closed by", "text"),
                  ("entered", "Portfolio bought it", "text"), ("p_entry", "Portfolio entry price", "num"),
                  ("p_avg", "Portfolio average cost", "num"), ("p_peak", "Portfolio largest (× equity)", "num"),
                  ("p_pnl", "Portfolio P&L", "money"), ("b_entry", "Blind entry price", "num"),
                  ("b_avg", "Blind average cost", "num"), ("b_peak", "Blind largest (× equity)", "num"),
                  ("b_pnl", "Blind P&L", "money"), ("gap", "Gap", "money")]


def _pad(index, i: int, step: int, n: int, first: int, last: int) -> int:
    """Up to n bars on from bar i (step -1 or +1), stopping before a market gap, so the padding shows no weekend."""
    j = i
    for _ in range(n):
        k = j + step
        if k < first or k > last or abs((index[k] - index[j]).total_seconds()) > 3600:
            break
        j = k
    return j


def signal_view(run, sid: str) -> html.Div:
    """One signal's life in both books: the price, each book's average cost, every buy and sale, and the sizes."""
    r = run.result
    asset, k = sid.rsplit("|", 1)
    k = int(k)
    pair = _pair(asset)
    a = next(x for x in r["assets"] if x.key == asset)
    t = a.trades.iloc[k]
    md = compute.market()
    mk = md["market"]
    s0, s1 = mk.window(*r["ranges"]["sim"])
    e, x = int(t["entry_i"]), int(t["exit_i"])
    pad = max(6, (x - e) // 6)
    lo, hi = _pad(mk.index, e, -1, pad, s0, s1 - 1), _pad(mk.index, x, 1, pad, s0, s1 - 1)
    # The paths are per strategy–pair: keep only this signal's life (a signal exit sells at the open of its exit bar).
    last = mk.index[x if t["exit_reason"] == "end" else max(x - 1, e)]
    ctx = F.context(run.settings)
    books = _books(run)
    m = compute.versus_signals(run).set_index(["asset", "signal"]).loc[(asset, k)]

    close = md["frames"][pair]["close"].iloc[lo:hi + 1]
    price = go.Figure()
    # Hover goes by time and only the buys and sales answer it, so when both books traded at the same bar (often at the
    # same price, one dot on the other) both are listed.
    price.add_scatter(x=close.index, y=close.values, name="Close", mode="lines", line=dict(color=T.MUTED, width=1.2),
                      hoverinfo="skip")
    size_series = []
    for name, sim in books:
        color = BOOK_COLOR[name]
        path = sim["position_paths"][asset].iloc[lo - s0:hi - s0 + 1].copy()
        outside = (path.index < mk.index[e]) | (path.index > last)
        path.loc[outside, "avg_cost"] = float("nan")
        path.loc[outside, "notional"] = 0.0
        price.add_scatter(x=path.index, y=path["avg_cost"], name=f"{name} average cost", mode="lines", legendgroup=name,
                          line=dict(color=color, width=2, shape="hv"), hoverinfo="skip")
        log = sim["positions_log"]
        ev = log[(log["asset"] == asset) & (log["signal"] == k)]
        for sales, label, symbol in ((False, "buys", "circle"), (True, "sales", "diamond")):
            part = ev[ev["kind"].isin(SALE_KINDS) == sales]
            if part.empty:
                continue
            price.add_scatter(x=part["time"], y=part["price"], name=f"{name} {label}", mode="markers", legendgroup=name,
                              marker=dict(symbol=symbol, size=10, color=color, line=dict(color=T.SURFACE, width=1.5)),
                              hovertext=[f"<b>{name}</b> · {row.time:%Y-%m-%d %H:%M} UTC<br>{_event_text(row, with_name=False)}"
                                         for row in part.itertuples(index=False)],
                              hovertemplate="%{hovertext}<extra></extra>")
        eq = sim["hourly"]["equity"].iloc[lo - s0:hi - s0 + 1]
        size_series.append({"name": name, "x": path.index, "y": (path["notional"] / eq).values, "color": color, "step": True})
    T.style(price, height=360, hover="x")
    sizes = T.lines(None, size_series, height=200, ysuffix="×", dec=2)

    def side(sfx):
        return [ENTERED[m[f"entered{sfx}"]] if sfx == "_p" else "At its own fill",
                _price(pair, m[f"entry_price{sfx}"]), _price(pair, m[f"avg_cost{sfx}"]), f"{m[f'peak_weight{sfx}']:.2f}×",
                f"{int(m[f'adds{sfx}'])} / {int(m[f'trims{sfx}'])}", T.money(m[f"net_pnl{sfx}"], signed=True)]

    labels = ["Bought", "Entry price", [html.Span("Average cost at the end "), formula("avg_cost", ctx)], "Largest size",
              "Adds / cuts", "P&L"]
    p_side, b_side = side("_p"), side("_b")
    facts = simple_table(["", "Portfolio", "Blind book"], [[lab, p, b] for lab, p, b in zip(labels, p_side, b_side)])
    title = (f"{T.asset_name(asset)}, {'long' if t['direction'] > 0 else 'short'}: signal {t['entry_time']:%Y-%m-%d %H:%M} to "
             f"{t['exit_time']:%Y-%m-%d %H:%M} ({EXITS.get(t['exit_reason'], t['exit_reason'])})")
    return card(title,
                html.P(["Circles are buys (opened, added); diamonds are sales (cut back, closed). Hover near one for the units "
                        "and price, and for a sale what it realized ", formula("sale_pnl", ctx), "; both books are listed "
                        "when they traded at the same bar. The colored lines are each book's average cost, hour by hour; "
                        "the gray line is the price."], className="note"),
                graph(price),
                html.H3("Size, × equity"), graph(sizes),
                facts,
                extra=f"Gap {T.money(m['net_pnl_p'] - m['net_pnl_b'], signed=True)}")


def _versus(run, ctx) -> list:
    """What the optimizer was worth against following the same signals blindly."""
    r = run.result
    vb = compute.versus_blind(run)
    books = _books(run)
    cap = r["ps"].capital
    steps = vb["steps"]
    p_final, b_final = steps[-1]["final"], steps[0]["final"]
    p_cost, b_cost = steps[-1]["costs"], steps[0]["costs"]
    m = compute.versus_signals(run)
    gap = (r["sim"]["hourly"]["equity"] - vb["blind"]["hourly"]["equity"]).resample("1D").last().dropna()
    rows = [[s["name"], T.money(s["final"]), T.money(s["final"] - cap, signed=True),
             "—" if k == 0 else T.money(s["final"] - steps[k - 1]["final"], signed=True), f"{s['fills']:,}",
             T.money(s["costs"]), T.money(s["carry"], signed=True), T.money(s["interest"], signed=True)]
            for k, s in enumerate(steps)]
    sig = _signal_rows(m)
    default = sig.loc[pd.to_numeric(sig["gap"]).abs().idxmax(), "id"] if len(sig) else None
    interest_p, interest_b = r["sim"]["totals"]["interest"], vb["blind"]["totals"]["interest"]
    return [
        html.H2("The optimizer against following the signals blindly", className="section-title"),
        html.P(["The blind book trades the same signals as the portfolio, from the strategy–pairs that qualify, in the same "
                "account with the same costs, carry and interest. It buys each signal at its own fill and splits the "
                "leverage cap equally among the signals open, resetting every position whenever one opens or closes ",
                formula("blind_book", ctx), ". It uses no estimates and never waits for a check, so the gap is what the "
                "optimizer's timing and weights did."], className="intro"),
        tiles([("Portfolio P&L", T.money(p_final - cap, signed=True), T.pct((p_final / cap - 1) * 100, signed=True)),
               (metric("Blind book P&L", "blind_book", ctx), T.money(b_final - cap, signed=True),
                T.pct((b_final / cap - 1) * 100, signed=True)),
               (metric("Optimizer's effect", "optimizer_effect", ctx), T.money(p_final - b_final, signed=True),
                "portfolio minus blind book"),
               ("Portfolio costs", T.money(p_cost), f"{steps[-1]['fills']:,} fills"),
               ("Blind book costs", T.money(b_cost), f"{steps[0]['fills']:,} fills")], min_width=180),
        card("Equity of both books", graph(_equity_chart(books)),
             note="Each dot is a sale: a position cut back or closed. Hover near one for what it realized and where that "
                  "signal's total stands; sales at the same hour are listed together, and both books' when they sold at "
                  "about the same time. Click a legend entry to hide a series.",
             extra=["What a sale realizes ", formula("sale_pnl", ctx)]),
        card("The gap, day by day",
             graph(T.lines(gap.index, [{"name": "Portfolio minus blind book", "y": gap.values, "color": T.BLUE, "area": True}],
                           height=220, yprefix="$", refs=[(0.0, None)]))),
        card(metric("The gap by cause", "optimizer_effect", ctx), graph(_waterfall(steps, cap)),
             simple_table(["Step", "Final equity", "P&L", "Effect", "Fills", "Costs", "Carry", "Interest"], rows),
             note="Each step is a full run that adds one of the portfolio's rules to the step above; the last is the "
                  "portfolio. Each effect is measured with the steps above it in place."),
        card("Costs by what the position did", _kind_table(books),
             note="Each count is one position's buy or sale. Orders on one pair are netted before they go to market, "
                  "so these counts can be higher than the fills, and each position pays its share of the order's cost. "
                  "Resizing costs are the added-to and cut-back rows."),
        card("By strategy–pair", _pair_table(m),
             note=f"P&L is each signal's price move and carry, less its costs. Interest on idle cash belongs to the account, "
                  f"not to a signal: the portfolio's {T.money(m['net_pnl_p'].sum(), signed=True)} plus "
                  f"{T.money(interest_p, signed=True)} of interest is its P&L, {T.money(p_final - cap, signed=True)}; the blind "
                  f"book's {T.money(m['net_pnl_b'].sum(), signed=True)} plus {T.money(interest_b, signed=True)} is "
                  f"{T.money(b_final - cap, signed=True)}."),
        card("Every signal",
             html.P("Click a row to see that signal's chart below. The chart starts on the signal with the largest gap.",
                    className="note"),
             data_table(sig, SIGNAL_COLUMNS, page_size=10, id="opt-signals"),
             extra=["Average cost: the break-even price at the end ", formula("avg_cost", ctx)]),
        dcc.Loading(html.Div(signal_view(run, default) if default else None, id="opt-signal-view"), type="dot",
                    color="var(--accent)"),
        html.H2("What the rebalance checks decided", className="section-title"),
    ]


def layout(run):
    r = run.result
    sim = r["sim"]
    o = compute.optimizer_stats(run)
    ctx = F.context(run.settings)
    nv = o["never"]
    never_total = sum(nv.values())
    blind_pnl = compute.versus_signals(run).set_index(["asset", "signal"])["net_pnl_b"]
    missed = {g: float(sum(blind_pnl.get(i, 0.0) for i in ids)) for g, ids in o["never_ids"].items()}
    decided = o["late"] + o["closed"]
    callout = None
    if decided == 0:
        n_ok = o["n_ok"]
        callout = note(f"On this run every signal is funded when it opens: only {n_ok} strategy–pair"
                       f"{'s' if n_ok != 1 else ''} qualif{'y' if n_ok != 1 else 'ies'} for money, so nothing was opened late "
                       "or closed early. The optimizer still decides how much of each to hold.")

    reb = sim["rebalances"].copy()
    log = reb.copy()
    if len(log):
        log["time"] = log["time"].dt.strftime("%Y-%m-%d %H:%M")
        for c in ("trigger", "old_weights", "new_weights"):
            for p in T.PAIR_ORDER:
                log[c] = log[c].str.replace(p, T.pair_name(p), regex=False)
        log["reward"] = (log["reward"] * 100).round(4)
        log["risk"] = (log["risk"] * 100).round(4)
    n_unreach = int(reb["unreachable"].sum()) if len(reb) else 0

    front = sim["frontier"]
    if front is not None:
        fig = go.Figure()
        fig.add_scatter(x=front["risks"] * 100, y=front["rewards"] * 100, mode="lines", name="Frontier",
                        line=dict(color=T.BLUE, width=2), hovertemplate="risk %{x:.3f}%<br>reward %{y:.4f}%<extra></extra>")
        fig.add_scatter(x=[front["risk"] * 100], y=[front["reward"] * 100], mode="markers", name="Chosen point",
                        marker=dict(color=T.ORANGE, size=12, line=dict(color=T.SURFACE, width=2)),
                        hovertemplate="chosen<br>risk %{x:.3f}%<br>reward %{y:.4f}%<extra></extra>")
        T.style(fig, height=300, ysuffix="%", hover="closest").update_xaxes(ticksuffix="%", title=dict(text="Standard deviation per trade"))
        fig.update_yaxes(title=dict(text="Expected return per trade"))
        held = ", ".join(f"{T.asset_name(l)} {w:.2f}×" for l, w in zip(front["labels"], front["weights"]) if w > 0)
        frontier = card(metric("Efficient frontier at the latest rebalance that held a position", "frontier", ctx), graph(fig),
                        note=f"{front['time']:%Y-%m-%d %H:%M} UTC, {len(front['labels'])} open signals. Held: {held}.")
    else:
        frontier = card("Efficient frontier", html.P("No rebalance held a position, so there is no frontier to show.", className="note"))

    away_n, away_cost, away_reasons, away_exits = o["away"]
    away_parts = [f"{away_exits:,} strategy exits at a bar with no check"] + \
                 [f"{n:,} {k}" + ("s" if n != 1 and not k.endswith("s") else "") for k, n in away_reasons.items() if k != "rebalance"]
    return page(
        "Optimizer",
        html.Span(["First, what the optimizer was worth: the portfolio against a blind book that follows the same signals "
                   "without it. Then what the rebalance checks decided, apart from what the strategies did. A trade counts as ",
                   html.Strong("opened by rebalancing"), " when it opened at a later check than the first one after its signal, "
                   "and as ", html.Strong("closed by rebalancing"), " when the optimizer gave it zero weight. Fills are every "
                   "order sent at a check, split by cause. Entries between checks are on the ",
                   dcc.Link("Trades", href="/trades"), " page."]),
        *_versus(run, ctx),
        callout,
        tiles([("Trades opened by rebalancing", f"{o['late']:,}", f"{o['rebuy']:,} buy back a signal the optimizer had dropped"),
               ("Trades closed by rebalancing", f"{o['closed']:,}", "given zero weight by the optimizer"),
               ("Opened at the first check", f"{o['on_time']:,}", "the signal set the timing"),
               ("Opened between checks", f"{o['between']:,}", "into capital an exit freed"),
               ("Signals never held", f"{never_total:,}", f"of {o['signals']:,} sent; missed P&L "
                                                          f"{T.money(missed['zero'] + missed['before'], signed=True)}")],
              min_width=200),
        grid(
            card("Signals never held",
                 simple_table(["Why", "Signals", "Missed P&L"], [
                     ["Open at a check, given zero weight (the optimizer's choice)", f"{nv['zero']:,}",
                      T.money(missed["zero"], signed=True)],
                     ["Closed before any check came (the schedule's effect)", f"{nv['before']:,}",
                      T.money(missed["before"], signed=True)]],
                     total=["Total", f"{never_total:,}", T.money(missed["zero"] + missed["before"], signed=True)]),
                 note=[f"Signals sent by the {o['n_ok']} of {o['n_assets']} strategy–pairs that qualify (a positive estimate "
                       "after costs and cash ", formula("est_excess", ctx), f"). The other {o['n_assets'] - o['n_ok']} sent none: "
                       f"their {o['not_sent']:,} signals in the simulation never reached the portfolio. Missed P&L is what the "
                       "blind book made on these signals, after costs ", formula("blind_book", ctx), ": what holding them would "
                       "have earned, or cost, at its size."]),
            card("Fills sent at a check, by cause",
                 simple_table(["Cause", "Fills", "Costs"], [[c, f"{n:,}", T.money(cost)] for c, n, cost in o["causes"]],
                              total=["Total at a check", f"{o['at_check'][0]:,}", T.money(o["at_check"][1])]),
                 note=f"Away from a check: {away_n:,} fills ({T.money(away_cost)}): " + ", ".join(away_parts) + "."),
            min_width=520,
        ),
        card("Rebalance log",
             data_table(log, [("time", "Time (UTC)", "text"), ("trigger", "Trigger", "text"), ("open_signals", "Open signals", "num"),
                              ("old_weights", "Old weights (× equity)", "text"), ("new_weights", "New weights (× equity)", "text"),
                              ("reward", "Expected return (%)", "num"), ("risk", "Risk (%)", "num"),
                              ("unreachable", "Unreachable", "text"), ("note", "Note", "text")], page_size=12),
             extra=[f"{len(reb):,} rebalances, {n_unreach:,} flagged unreachable · expected return and risk ",
                    formula("rebalance", ctx)]),
        frontier,
    )


def register(app):
    @app.callback(Output("opt-signal-view", "children"), Input("opt-signals", "active_cell"),
                  State("active", "data"), State("theme", "data"), prevent_initial_call=True)
    def show_signal(cell, active, mode):
        """The chart for the signal whose row was clicked."""
        if not cell or not cell.get("row_id"):
            return no_update
        T.use(mode)
        run = compute.ensure(active)
        if not run.done:
            return no_update
        return signal_view(run, cell["row_id"])
