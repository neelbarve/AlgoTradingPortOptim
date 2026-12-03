import sys
import time

from . import engine as E

con = E.connect()
print("RSS:", E.poll_rss(con))
print("GDELT, last day:", E.poll_gdelt(con, "1d"))
print("Top 10 keywords, last 24 h:", E.top_keywords(con, 24))
print("Currencies mentioned:", dict(E.mentions(con, 24).most_common()))
if "--watch" in sys.argv:
    E.engine()
    while True:
        time.sleep(300)
        print(time.strftime("%H:%M"), E.top_keywords(con, 24), flush=True)
