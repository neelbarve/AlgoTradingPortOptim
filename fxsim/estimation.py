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

from .rates import accrued


def cash_while_open(trades: pd.DataFrame, cash: np.ndarray, dt: np.ndarray) -> np.ndarray:
    """What one dollar of cash earned while each trade was open, as a fraction: the cash rate (yearly, one
    value per bar of the market) accrued from the entry bar to the exit bar, as carry accrues."""
    if trades.empty:
        return np.zeros(0)
    earned = np.cumsum(accrued(np.asarray(cash, dtype=float), np.asarray(dt, dtype=float)))
    return earned[trades["exit_i"].to_numpy(dtype=int)] - earned[trades["entry_i"].to_numpy(dtype=int)]


def estimate_asset(trades: pd.DataFrame, cash_earned=0.0, margin_req: float = 1.0) -> dict:
    """Per-trade statistics for one asset.

    cash_earned: what one dollar of idle cash earned while each trade was open, as a fraction, one value
    per trade (cash_while_open) or a constant. margin_req is the margin posted per dollar of notional:
    only that part of equity stops earning cash while a trade is open, so it sets the hurdle a trade must
    clear.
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
    given_up = margin_req * np.broadcast_to(np.asarray(cash_earned, dtype=float), (n,))
    excess = trades["ret_net"].to_numpy() - given_up
    return {
        "n_trades": n,
        "mean_ret": mean,
        "std_ret": float(gross.std(ddof=1)) if n > 1 else float("nan"),
        "mean_ret_net": mean_net,
        "win_rate": float((trades["ret_net"] > 0).mean()),
        "avg_hours": avg_hours,
        # The estimate the optimizer uses: return after costs, above the cash interest
        # given up on the posted margin while the trades were open.
        "excess_ret": float(excess.mean()),
        # Downside deviation of those returns: every trade counts, one that made money as zero (as in Sortino).
        "downside_ret": float(np.sqrt(np.mean(np.minimum(excess, 0.0) ** 2))),
    }
