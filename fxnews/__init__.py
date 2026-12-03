"""The news engine: a separate service that reads FX news from many sites, keeps every headline it has seen, and
counts the words they use. The trading code only reads its outputs (fxnews.engine.features).

    python -m fxnews            # one pass over every source, then the top 10 keywords
    python -m fxnews --watch    # keep polling (RSS every 5 minutes, GDELT every 15)
"""
