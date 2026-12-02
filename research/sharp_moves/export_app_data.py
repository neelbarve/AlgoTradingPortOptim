"""Copy the study's summaries that the app's Sharp moves study charts (fxapp/studies/sharp-moves-data/).

Run after study.py:  python research/sharp_moves/export_app_data.py
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
OUT = HERE.parents[1] / "fxapp" / "studies" / "sharp-moves-data"
SETTING = ["side", "pair", "hours", "rev_%", "sharp_%"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    grid, chosen = pd.read_csv(RES / "grid.csv"), pd.read_csv(RES / "chosen.csv")
    pd.read_csv(RES / "by_bar_length.csv").round(4).to_csv(OUT / "by_bar_length.csv", index=False)
    # every stop at each pair's picked bar length and thresholds
    stops = grid.merge(chosen[SETTING + ["stop_%"]].rename(columns={"stop_%": "picked_stop"}), on=SETTING)
    stops["chosen"] = stops["stop_%"] == stops["picked_stop"]
    stops[SETTING + ["stop_%", "chosen", "pick_sharpe", "check_sharpe", "pick_trades"]].round(4).to_csv(
        OUT / "stop_sensitivity.csv", index=False)
    # follow: every reversal and sharp-move size at each pair's picked bar length and stop
    f = chosen[chosen.side == "follow"][["side", "pair", "hours", "stop_%"]]
    surf = grid.merge(f, on=["side", "pair", "hours", "stop_%"])
    surf[["pair", "rev_%", "sharp_%", "pick_sharpe", "check_sharpe"]].round(4).to_csv(OUT / "surface.csv", index=False)
    chosen.round(4).to_csv(OUT / "chosen.csv", index=False)
    # follow: every setting with enough trades to judge, for the parallel-coordinates chart
    g = grid[(grid.side == "follow") & (grid.pick_trades >= 30)]
    g[["pair", "hours", "rev_%", "sharp_%", "stop_%", "pick_sharpe", "check_sharpe"]].round(3).to_csv(
        OUT / "grid_follow.csv", index=False)
    print("wrote", *sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
