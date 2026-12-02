"""The stress-test scenarios: what happened in currency markets each year of the data, and what could happen next.

A past scenario replays the real hourly moves of that stretch (from the candle files) from the date it is tested
on, so its sizes are measured, not assumed. A future scenario is a set of shocks whose sizes are assumptions,
some modelled on episodes from before the data begins (2008, 2015, 2016).
"""
from fxsim.stress import Shock

# (id, year, title, start, end, what happened)
PAST = [
    ("p20a", 2020, "US election and the first vaccine", "2020-11-02", "2020-11-13",
     "Biden wins; on 9 Nov Pfizer's trial result sets off a jump into risk and out of the yen."),
    ("p21a", 2021, "Reflation: US yields jump", "2021-02-15", "2021-03-31",
     "Ten-year Treasury yields rise fast on stimulus and reopening; the dollar climbs against the yen."),
    ("p21b", 2021, "The Fed's hawkish surprise", "2021-06-16", "2021-06-25",
     "The Fed's projections bring rate hikes forward; the dollar has one of its strongest weeks in a year."),
    ("p21c", 2021, "Omicron scare", "2021-11-24", "2021-12-03",
     "A new variant is found; markets drop into safe havens, the yen strengthens, the Australian dollar falls."),
    ("p22a", 2022, "Russia invades Ukraine", "2022-02-21", "2022-03-08",
     "War in Europe: energy prices spike, the euro falls, commodity currencies rise."),
    ("p22b", 2022, "The Fed starts hiking, the yen slides", "2022-03-09", "2022-04-28",
     "The Fed raises rates while the Bank of Japan holds at zero; the yen falls about 12% in seven weeks."),
    ("p22c", 2022, "Japan's first intervention", "2022-09-21", "2022-09-23",
     "Japan sells dollars for the first time since 1998; USD/JPY drops about four yen within hours."),
    ("p22d", 2022, "UK mini-budget: the pound crashes", "2022-09-22", "2022-10-03",
     "Unfunded tax cuts send gilts and the pound tumbling; GBP/USD hits a record low near 1.035."),
    ("p22e", 2022, "Japan intervenes again at 152", "2022-10-20", "2022-10-25",
     "A second, unannounced intervention knocks USD/JPY from about 152 to 146 overnight."),
    ("p22f", 2022, "US inflation surprise", "2022-11-09", "2022-11-16",
     "October inflation comes in below forecasts; the dollar has its biggest one-day fall in years."),
    ("p22g", 2022, "The Bank of Japan widens its yield band", "2022-12-19", "2022-12-23",
     "A surprise change to yield-curve control; the yen jumps about 4% in a day."),
    ("p23a", 2023, "Silicon Valley Bank collapses", "2023-03-08", "2023-03-24",
     "US regional banks fail; yields fall hard, the dollar drops against the yen."),
    ("p23b", 2023, "The Bank of Japan loosens yield control", "2023-07-27", "2023-08-04",
     "The 0.5% yield cap becomes a reference; the yen swings both ways in a day."),
    ("p23c", 2023, "Rate-cut hopes: the dollar falls", "2023-11-13", "2023-11-24",
     "Soft US inflation convinces markets the Fed is done hiking; the dollar falls across the board."),
    ("p24a", 2024, "The Bank of Japan ends negative rates", "2024-03-18", "2024-03-27",
     "Japan's first hike in 17 years; the yen still weakens, as the move was expected and small."),
    ("p24b", 2024, "Japan intervenes at 160", "2024-04-26", "2024-05-06",
     "USD/JPY touches 160; Japan steps in twice and pushes it below 152."),
    ("p24c", 2024, "The yen carry trade unwinds", "2024-07-10", "2024-08-09",
     "Intervention, a Bank of Japan hike and weak US jobs data; USD/JPY falls from 161 to 142 and markets crash on 5 Aug."),
    ("p24d", 2024, "US election: the Trump trade", "2024-11-04", "2024-11-15",
     "Tariff and deficit expectations lift US yields and the dollar."),
    ("p25a", 2025, "Tariff shock", "2025-04-01", "2025-04-22",
     "Sweeping US tariffs on 2 Apr; the dollar falls against the euro, yen and franc instead of rising."),
    ("p25b", 2025, "The dollar's slide through 2025", "2025-01-13", "2025-06-30",
     "The dollar's worst first half in decades, against nearly every currency."),
]

# (id, title, what could happen, Shock fields): the sizes are assumptions.
FUTURE = [
    ("f01", "The Bank of Japan hikes by surprise",
     "The yen jumps 8% and keeps rising for three months; markets are twice as volatile for a month.",
     dict(jumps=(("JPY", 8.0),), follow=0.3, vol_mult=2.0, hours=24 * 30)),
    ("f02", "The yen collapses",
     "Japan loses control of its bond market; the yen falls 12%, then another 6% a month for three months.",
     dict(jumps=(("JPY", -12.0),), follow=0.5, vol_mult=1.5, hours=24 * 60)),
    ("f03", "Flash crash in USD/JPY",
     "The yen spikes 7% in thin overnight trading and is back within three hours.",
     dict(jumps=(("JPY", 7.0),), revert_hours=3)),
    ("f04", "A peg breaks, 2015-style, on the yen",
     "Like the Swiss franc's 30% jump in January 2015: the yen jumps 20% at once; four times the volatility for a week.",
     dict(jumps=(("JPY", 20.0),), vol_mult=4.0, hours=24 * 7)),
    ("f05", "The Fed cuts in an emergency",
     "The dollar falls 5%, the US rate drops 1.5 points, and volatility rises by half for a month.",
     dict(jumps=(("USD", -5.0),), rate_shift=(("USD", -1.5),), vol_mult=1.5, hours=24 * 30)),
    ("f06", "A global panic, 2008-style",
     "Modelled on autumn 2008: the yen +12%, the dollar +6%, the Australian dollar −15%; three times the "
     "volatility for three months and costs four times higher.",
     dict(jumps=(("JPY", 12.0), ("USD", 6.0), ("AUD", -15.0), ("CAD", -8.0), ("GBP", -8.0), ("EUR", -4.0)),
          follow=0.2, vol_mult=3.0, hours=24 * 90, cost_mult=4.0)),
    ("f07", "The pound crashes, Brexit-style",
     "Like June 2016: the pound falls 10% overnight; twice the volatility for a week.",
     dict(jumps=(("GBP", -10.0),), vol_mult=2.0, hours=24 * 7)),
    ("f08", "Euro break-up fears",
     "A member state's debt crisis: the euro falls 10% and keeps sliding; twice the volatility for two months.",
     dict(jumps=(("EUR", -10.0),), follow=0.3, vol_mult=2.0, hours=24 * 60)),
    ("f09", "Commodities crash",
     "Oil and metals collapse: the Australian dollar −10%, the Canadian dollar −7%, and both keep falling.",
     dict(jumps=(("AUD", -10.0), ("CAD", -7.0)), follow=0.2)),
    ("f10", "The dollar surges",
     "A strong-dollar squeeze: the dollar +8% against everything and still rising.",
     dict(jumps=(("USD", 8.0),), follow=0.25)),
    ("f11", "Liquidity dries up",
     "Dealers pull back: costs ten times higher, and two and a half times the volatility for two weeks.",
     dict(cost_mult=10.0, vol_mult=2.5, hours=24 * 14)),
    ("f12", "A dead-calm market",
     "Volatility falls to 40% of normal for the rest of the period; trends never get going.",
     dict(vol_mult=0.4)),
    ("f13", "Wild markets for months",
     "Every move two and a half times larger for three months.",
     dict(vol_mult=2.5, hours=24 * 90)),
    ("f14", "Rates spike everywhere",
     "An inflation scare: every policy rate up 2 points, Japan's up 1.5.",
     dict(rate_shift=(("USD", 2.0), ("EUR", 2.0), ("GBP", 2.0), ("AUD", 2.0), ("CAD", 2.0), ("JPY", 1.5)))),
    ("f15", "Japan raises rates fast",
     "The Bank of Japan lifts its rate 2 points within months; the yen +5% and rising.",
     dict(rate_shift=(("JPY", 2.0),), jumps=(("JPY", 5.0),), follow=0.2)),
    ("f16", "Costs triple for good",
     "Wider spreads and higher fees for the rest of the period.",
     dict(cost_mult=3.0)),
    ("f17", "A panic with leverage at 5×",
     "The 2008-style panic, with the leverage cap raised to 5×.",
     dict(jumps=(("JPY", 12.0), ("USD", 6.0), ("AUD", -15.0), ("CAD", -8.0), ("GBP", -8.0), ("EUR", -4.0)),
          follow=0.2, vol_mult=3.0, hours=24 * 90, cost_mult=4.0, leverage_cap=5.0)),
    ("f18", "Everything at once",
     "The yen +10%, three times the volatility for a month, costs five times higher and leverage at 4×.",
     dict(jumps=(("JPY", 10.0),), vol_mult=3.0, hours=24 * 30, cost_mult=5.0, leverage_cap=4.0)),
]

PAST_BY_ID = {x[0]: x for x in PAST}
FUTURE_BY_ID = {x[0]: x for x in FUTURE}


def shock_of(sid: str, at) -> Shock:
    """The scenario's shock, hitting on `at`."""
    if sid in PAST_BY_ID:
        return Shock(at=at, replay=PAST_BY_ID[sid][3:5])
    return Shock(at=at, **FUTURE_BY_ID[sid][3])
