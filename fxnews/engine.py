"""Fetch, store and count FX news.

Sources (no API key needed): RSS feeds of FX and markets sites and central banks, refreshed every 5 minutes, and the
GDELT 2.0 DOC API, which indexes news worldwide every 15 minutes (the finest granularity on offer; its rules allow
one request every 5 seconds). GDELT's tone timeline also gives each currency's daily news tone for the past 3 months,
which seeds the history before the engine's own log starts.

Everything is kept in one SQLite file in the user's app-data folder (never in the project): headlines, deduplicated
by link, and daily tone per currency. Keywords are words of three letters or more from headlines and summaries, less
common English and newsroom words; their counts over any window give the "most used words" distribution.
"""
import html
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

DB = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "FXPortfolio" / "news.db"
AGENT = "curl/8.0"   # several feeds refuse Python's default agent and browser look-alikes
RSS = {
    "FXStreet": "https://www.fxstreet.com/rss/news",
    "Investing.com": "https://www.investing.com/rss/news_1.rss",
    "MarketWatch": "https://feeds.content.dowjones.io/public/rss/mw_marketpulse",
    "Google News (FX)": "https://news.google.com/rss/search?q=forex+OR+dollar+OR+%22exchange+rate%22+OR+%22central+bank%22"
                        "&hl=en-US&gl=US&ceid=US:en",
    "BBC Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "ECB": "https://www.ecb.europa.eu/rss/press.html",
    "Bank of England": "https://www.bankofengland.co.uk/rss/news",
}
GDELT = "https://api.gdeltproject.org/api/v2/doc/doc?{q}"
GDELT_QUERY = '(forex OR "exchange rate" OR "central bank" OR "interest rate" OR currency) sourcelang:english'
# What a currency's news is found by, for mention counts and GDELT tone.
CURRENCY_TERMS = {
    "USD": ["dollar", "fed", "federal reserve", "powell", "fomc", "treasury"],
    "EUR": ["euro", "ecb", "lagarde", "eurozone", "euro zone"],
    "JPY": ["yen", "boj", "bank of japan", "ueda"],
    "GBP": ["pound", "sterling", "bank of england", "boe"],
    "CHF": ["swiss franc", "snb", "swiss national bank"],
    "AUD": ["aussie", "australian dollar", "rba", "reserve bank of australia"],
    "CAD": ["loonie", "canadian dollar", "bank of canada"],
    "CNY": ["yuan", "renminbi", "pboc", "people's bank of china"],
    "HKD": ["hong kong dollar", "hkma"],
    "SGD": ["singapore dollar", "mas ", "monetary authority of singapore"],
}
GDELT_TONE_QUERY = {
    "USD": '("federal reserve" OR "us dollar")', "EUR": '(ecb OR "euro zone" OR eurozone)',
    "JPY": '("bank of japan" OR yen)', "GBP": '("bank of england" OR sterling)', "CHF": '("swiss franc" OR snb)',
    "AUD": '("reserve bank of australia" OR "australian dollar")', "CAD": '("bank of canada" OR "canadian dollar")',
    "CNY": '(yuan OR pboc)', "HKD": '("hong kong dollar" OR hkma)', "SGD": '("singapore dollar" OR "monetary authority of singapore")',
}
STOP = set("""a about above after again against all also am an and any are aren as at be because been before being
below between both but by can cannot could did do does doing down during each few for from further had has have
having he her here hers herself him himself his how i if in into is it its itself just let me more most my myself no
nor not now of off on once only or other ought our ours ourselves out over own same she should so some such than
that the their theirs them themselves then there these they this those through to too under until up very was we
were what when where which while who whom why will with would you your yours yourself yourselves
says said say new news year years week weeks day days today yesterday tomorrow month months time first last next one
two three may might could get gets got make makes made amid via per vs ahead after report reports reported update
live latest more least see seen set sets look looks still back like near top big early late way set amid rise rises
how what why where its it's here's after mln bln pct percent per cent read full article continue reading
com www http https html nbsp amp quot reuters bloomberg cnbc fxstreet marketwatch investing yahoo bbc""".split())
WORD = re.compile(r"[a-z][a-z'\-]{2,}")
_LOCK = threading.Lock()


def _get(url: str, timeout: int = 30) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=timeout) as r:
        return r.read()


def connect() -> sqlite3.Connection:
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=30, check_same_thread=False)
    con.execute("""create table if not exists items (link text primary key, source text, title text, summary text,
                   published text, fetched text)""")
    con.execute("create index if not exists items_pub on items(published)")
    con.execute("create table if not exists tone (day text, currency text, tone real, primary key (day, currency))")
    con.execute("create table if not exists runs (at text, source text, new integer, error text)")
    return con


def _text(el, *names) -> str:
    for n in names:
        x = el.find(n)
        if x is not None and (x.text or "").strip():
            return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x.text))).strip()
    return ""


def _when(s: str) -> str:
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            d = datetime.now(timezone.utc)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def read_rss(source: str, url: str) -> list[dict]:
    root = ET.fromstring(_get(url))
    atom = "{http://www.w3.org/2005/Atom}"
    out = []
    for it in root.iter("item"):
        out.append({"source": source, "link": _text(it, "link", "guid"), "title": _text(it, "title"),
                    "summary": _text(it, "description")[:600], "published": _when(_text(it, "pubDate", "date"))})
    for it in root.iter(f"{atom}entry"):
        link = it.find(f"{atom}link")
        out.append({"source": source, "link": link.get("href") if link is not None else _text(it, f"{atom}id"),
                    "title": _text(it, f"{atom}title"), "summary": _text(it, f"{atom}summary")[:600],
                    "published": _when(_text(it, f"{atom}updated", f"{atom}published"))})
    return [x for x in out if x["link"] and x["title"]]


def read_gdelt(timespan: str = "15min", max_records: int = 250) -> list[dict]:
    q = urllib.parse.urlencode({"query": GDELT_QUERY, "mode": "artlist", "format": "json", "sort": "datedesc",
                                "maxrecords": max_records, "timespan": timespan})
    raw = _get(GDELT.format(q=q), timeout=60)
    try:
        arts = json.loads(raw).get("articles", [])
    except ValueError:   # a rate-limit message instead of JSON
        return []
    return [{"source": "GDELT: " + a.get("domain", ""), "link": a["url"], "title": a.get("title", ""), "summary": "",
             "published": datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").strftime("%Y-%m-%d %H:%M:%S")}
            for a in arts if a.get("url")]


def read_tone(currency: str, timespan: str = "3m") -> list[tuple[str, float]]:
    """GDELT's average daily tone of the news matching a currency's query (negative: gloomy)."""
    q = urllib.parse.urlencode({"query": GDELT_TONE_QUERY[currency] + " sourcelang:english", "mode": "timelinetone",
                                "format": "csv", "timespan": timespan})
    lines = _get(GDELT.format(q=q), timeout=60).decode("utf-8-sig", "ignore").splitlines()[1:]
    out = []
    for ln in lines:
        parts = ln.split(",")
        if len(parts) >= 3:
            try:
                out.append((parts[0][:10], float(parts[-1])))
            except ValueError:
                pass
    return out


def store(con, items: list[dict], source: str, error: str = "") -> int:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    with _LOCK:
        before = con.total_changes
        con.executemany("insert or ignore into items values (?,?,?,?,?,?)",
                        [(i["link"], i["source"], i["title"], i["summary"], i["published"], now) for i in items])
        new = con.total_changes - before
        con.execute("insert into runs values (?,?,?,?)", (now, source, new, error))
        con.commit()
    return new


def poll_rss(con) -> dict:
    got = {}
    for name, url in RSS.items():
        try:
            got[name] = store(con, read_rss(name, url), name)
        except Exception as e:   # a site down or changed: logged, the rest go on
            store(con, [], name, str(e)[:200])
            got[name] = None
    return got


def poll_gdelt(con, timespan: str = "15min") -> int | None:
    try:
        return store(con, read_gdelt(timespan), "GDELT")
    except Exception as e:
        store(con, [], "GDELT", str(e)[:200])
        return None


def backfill_tone(con) -> None:
    """Three months of daily tone per currency (one GDELT request each, 5 s apart)."""
    for c in GDELT_TONE_QUERY:
        try:
            rows = read_tone(c)
            with _LOCK:
                con.executemany("insert or replace into tone values (?,?,?)", [(d, c, t) for d, t in rows])
                con.commit()
        except Exception:
            pass
        time.sleep(5.5)


def tokens(text: str) -> list[str]:
    text = re.sub(r"\s[-|]\s[^-|]{2,40}$", "", text)   # Google News ends titles with " - Publisher"
    return [w.strip("'-") for w in WORD.findall(text.lower()) if w.strip("'-") not in STOP and len(w.strip("'-")) > 2]


def items(con, hours: float = 24.0):
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    with _LOCK:
        return con.execute("select source, title, summary, published, link from items where published >= ? "
                           "order by published desc", (since,)).fetchall()


def top_keywords(con, hours: float = 24.0, n: int = 10) -> list[tuple[str, int]]:
    """The n words used most in the headlines and summaries of the last `hours`, each counted once per article."""
    c = Counter()
    for _, title, summary, _, _ in items(con, hours):
        c.update(set(tokens(f"{title} {summary}")))
    return c.most_common(n)


def keywords_by_source(con, words, hours: float = 24.0) -> dict[str, Counter]:
    out: dict[str, Counter] = {}
    for source, title, summary, _, _ in items(con, hours):
        s = "GDELT (worldwide)" if source.startswith("GDELT") else source
        found = set(tokens(f"{title} {summary}")) & set(words)
        out.setdefault(s, Counter()).update(found)
    return out


def mentions(con, hours: float = 24.0) -> Counter:
    """Articles that mention each currency (by its CURRENCY_TERMS)."""
    c = Counter()
    for _, title, summary, _, _ in items(con, hours):
        t = f" {title} {summary} ".lower()
        c.update(k for k, terms in CURRENCY_TERMS.items() if any(term in t for term in terms))
    return c


def features(con=None):
    """Daily news features per currency for the models: articles mentioning it in the engine's own log, and GDELT's
    tone. A DataFrame indexed by (day, currency); empty days are absent (the log only grows from its first run)."""
    import pandas as pd
    con = con or connect()
    with _LOCK:
        it = pd.read_sql("select title, summary, published from items", con)
        tone = pd.read_sql("select day, currency, tone from tone", con)
    rows = []
    for r in it.itertuples():
        t = f" {r.title} {r.summary} ".lower()
        for k, terms in CURRENCY_TERMS.items():
            if any(term in t for term in terms):
                rows.append((r.published[:10], k))
    m = pd.DataFrame(rows, columns=["day", "currency"]).value_counts().rename("mentions").reset_index()
    out = tone.merge(m, on=["day", "currency"], how="outer")
    out["day"] = pd.to_datetime(out["day"])
    return out.set_index(["day", "currency"]).sort_index()


class Engine:
    """Polls in a background thread: RSS every 5 minutes, GDELT every 15, tone once a day."""

    def __init__(self, rss_every: int = 300, gdelt_every: int = 900):
        self.rss_every, self.gdelt_every = rss_every, gdelt_every
        self.con = connect()
        self.last = {}
        self._thread = None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return self

    def _loop(self):
        next_rss = next_gdelt = next_tone = 0.0
        first = True
        while True:
            now = time.time()
            if now >= next_rss:
                self.last["rss"] = (datetime.now(timezone.utc), poll_rss(self.con))
                next_rss = now + self.rss_every
            if now >= next_gdelt:
                # the first pass fills the last day, later ones the last 15 minutes
                self.last["gdelt"] = (datetime.now(timezone.utc), poll_gdelt(self.con, "1d" if first else "15min"))
                next_gdelt = now + self.gdelt_every
                first = False
            if now >= next_tone:
                time.sleep(6)
                backfill_tone(self.con)
                next_tone = now + 24 * 3600
            time.sleep(10)


_ENGINE = None


def engine() -> Engine:
    """The one engine of this process, started on first use."""
    global _ENGINE
    if _ENGINE is None:
        _ENGINE = Engine().start()
    return _ENGINE
