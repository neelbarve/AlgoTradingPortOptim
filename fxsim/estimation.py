"""Asset estimation: expected return and risk measured per trade (decision D2).

An asset is one strategy on one pair. Its expected return is the mean of its
historical per-trade returns after costs (transaction cost and slippage), less
the cash interest its margin gives up; its risk is the standard deviation of its
per-trade returns before costs. Returns include carry. Its downside deviation
(for the best-Sortino objective) is measured on the same returns the expected
return averages: after costs and the cash given up, counting only the shortfall
below zero.
"""
import numpy as np
import pandas as pd

HOURS_PER_CALENDAR_YEAR = 365.25 * 24


def estimate_asset(trades: pd.DataFrame, cash_rate: float = 0.0, margin_req: float = 1.0) -> dict:
    """Per-trade statistics for one asset.

    cash_rate is a yearly fraction. margin_req is the margin posted per dollar
    of notional: only that part of equity stops earning the cash rate while a
    trade is open, so it sets the hurdle a trade must clear.
    """
    n = len(trades)
    if n == 0:
        return {
            "n_trades": 0, "mean_ret": float("nan"), "std_ret": float("nan"),
            "mean_ret_net": float("nan"), "win_rate": float("nan"),
            "avg_hours": float("nan"), "excess_ret": float("nan"), "downside_ret": float("nan"),
        }
    gross = trades["ret_gross"].to_numpy()
    avg_hours = float(trades["hours_held"].mean())
    mean = float(gross.mean())
    mean_net = float(trades["ret_net"].mean())
    # Each trade's return after costs and the cash its margin gave up while it was open; their mean is excess_ret.
    excess = trades["ret_net"].to_numpy() - cash_rate * margin_req * trades["hours_held"].to_numpy() / HOURS_PER_CALENDAR_YEAR
    return {
        "n_trades": n,
        "mean_ret": mean,
        "std_ret": float(gross.std(ddof=1)) if n > 1 else float("nan"),
        "mean_ret_net": mean_net,
        "win_rate": float((trades["ret_net"] > 0).mean()),
        "avg_hours": avg_hours,
        # The estimate the optimizer uses: return after costs, above the cash interest
        # given up on the posted margin over an average holding time.
        "excess_ret": mean_net - cash_rate * margin_req * avg_hours / HOURS_PER_CALENDAR_YEAR,
        # Downside deviation of those returns: every trade counts, one that made money as zero (as in Sortino).
        "downside_ret": float(np.sqrt(np.mean(np.minimum(excess, 0.0) ** 2))),
    }
