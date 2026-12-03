"""The improvements from the research note (docs/FX_Strategy_Research.pdf, section 4), each one switchable.

They change how the existing books trade, not what they trade; the new strategies the note suggests are strategy
blocks of their own (fxsim/strategies/research.py). A run's improvements are a list of the keys below.
"""
import numpy as np
import pandas as pd

# key: (name, what it does). The order is the note's.
IMPROVEMENTS = {
    "carry_vol": ("Protect carry from crashes",
                  "The carry strategy goes flat while the pair's 20-day realized volatility is above the 80th "
                  "percentile of its past year, the regime in which carry unwinds."),
    "band": ("Cost-aware rebalancing",
             "The strategy portfolio skips any resize smaller than 10% of equity (instead of the minimum trade), and "
             "the GARCH book moves only halfway to its new weights when it rebalances."),
    "garch_t": ("GARCH: Student-t errors", "Fit the GARCH models with fat-tailed Student-t errors instead of normal ones."),
    "garch_refit": ("GARCH: monthly rolling refit",
                    "Refit each pair's model on the trailing estimation-length window every month of the simulation, "
                    "instead of once, keeping the order BIC picked."),
    "garch_dcc": ("GARCH: moving correlations (DCC)",
                  "Let the correlations between the pairs move with a DCC(1,1) model fitted on the estimation period, "
                  "instead of holding them constant."),
    "garch_shrink": ("GARCH: shrink noisy mean forecasts",
                     "Scale each pair's return forecast by t²/(1+t²), t being the t-statistic of its fitted mean, so "
                     "pairs whose mean is mostly noise get less weight."),
    "garch_hybrid": ("GARCH sizes, the strategies decide direction",
                     "The GARCH book takes each pair's side from the strategy portfolio's net position, and uses the "
                     "GARCH volatilities and correlations only to size it."),
    "rollover": ("Avoid the rollover hours",
                 "No strategy decides anything on the bars that fill around the 5 pm New York rollover (20:00 and "
                 "21:00 UTC), when spreads are widest; trailing stops still fire. The GARCH book checks at 17:00 UTC "
                 "instead of 21:00."),
    "cpi_check": ("Rebalance check at each US CPI release",
                  "The strategy portfolio also checks for rebalancing on the first bar after every US CPI release "
                  "(8:30 New York time), when the dollar side of every pair reprices, instead of waiting for the "
                  "next clock check."),
    "model_agree": ("Only trade with the integrated model",
                    "A strategy's position is cut to flat on days the integrated signal model (every data source "
                    "combined) has the opposite view; days without a view are left alone."),
    "viv_regime": ("Stand aside when volume says turbulence",
                   "Every strategy is flat on days the pair's volume-implied volatility is in the top 10% of its "
                   "past year."),
    "validate": ("Validation report",
                 "Trade every parameter set tuning tried over the unseen simulation period, on each pair, and show "
                 "where tuning's pick ranks. Changes no trade."),
}
# The ones the strategy blocks apply to their own signals (passed to them as the `tweaks` option).
SIGNAL_TWEAKS = ("carry_vol", "rollover", "model_agree", "viv_regime")
# The ones that need the feature store and model (fxsim.research_data) attached to the hourly frames.
MODEL_TWEAKS = ("model_agree", "viv_regime")
ROLLOVER_HOURS = (20, 21)   # UTC stamps of the hourly bars whose close (21:00, 22:00) fills at the rollover


def adjust(sig: np.ndarray, frame: pd.DataFrame, key: str, tweaks) -> np.ndarray:
    """A strategy's +1/-1/0 signal with the signal-level improvements in `tweaks` applied."""
    if not tweaks:
        return sig
    s = pd.Series(sig, index=frame.index, dtype=float)
    if "carry_vol" in tweaks and key == "carry":
        r = np.log(frame["close"]).diff()
        vol = r.rolling(24 * 20, min_periods=24 * 10).std()
        high = vol.rolling(6240, min_periods=24 * 60).quantile(0.8)   # one year of hourly bars
        s[(vol > high).to_numpy()] = 0.0
    if "model_agree" in tweaks or "viv_regime" in tweaks:
        day = (frame.index + pd.Timedelta(hours=1)).normalize()   # the day the position will be held in
        if "model_agree" in tweaks and frame.attrs.get("bias") is not None:
            b = frame.attrs["bias"].reindex(day).fillna(0.0).to_numpy()
            s[(b != 0) & (np.sign(s.to_numpy()) == -b)] = 0.0
        if "viv_regime" in tweaks and frame.attrs.get("viv_pct") is not None:
            v = frame.attrs["viv_pct"].reindex(day).to_numpy()
            s[v > 0.9] = 0.0
    if "rollover" in tweaks:
        s[np.isin(frame.index.hour, ROLLOVER_HOURS)] = np.nan   # keep the previous bar's decision
        s = s.ffill().fillna(0.0)
    return s.to_numpy().astype(np.int8)
