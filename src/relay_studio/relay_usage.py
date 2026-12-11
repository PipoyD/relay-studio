"""Local-calendar accounting for the persistent usage ledger."""
from datetime import datetime, date, timedelta
from relay_cost import COUNTERS, n

def local_day(timestamp):
    # Windows system time zone, including the offset on the historical date.
    return datetime.fromtimestamp(timestamp).date()

def day_summary(rows, requested=None, now=None, day_of=local_day):
    today = day_of(datetime.now().timestamp() if now is None else now)
    try:
        day = date.fromisoformat(requested) if requested else today
        if day > today: day = today
    except (TypeError, ValueError):
        day = today
    daily = {"date": day.isoformat(), "today": today.isoformat(), "cost": 0., "cost_max": 0., "tokens": dict.fromkeys(COUNTERS, 0), "calls": 0, "entries": 0, "unknown": 0, "by_model": {}, "by_session": {}}
    recent = {today-timedelta(days=i): 0. for i in range(7)}
    since = None
    for row in rows:
        try: d = day_of(row["time"])
        except (KeyError, TypeError, ValueError, OverflowError, OSError): continue
        if since is None or d < since: since = d
        cost = n(row.get("cost")); upper = max(cost, n(row.get("cost_max")))
        if d in recent: recent[d] += upper
        if d != day: continue
        daily["entries"] += 1
        daily["cost"] += cost; daily["cost_max"] += upper
        daily["unknown"] += row.get("cost_status") != "estimated"
        daily["calls"] += n(row.get("calls"))
        for k in COUNTERS: daily["tokens"][k] += n((row.get("usage") or {}).get(k))
        for k, key in [("by_model", row.get("model") or "unknown"), ("by_session", row.get("sid") or "")]:
            daily[k][key] = daily[k].get(key, 0.) + cost
    # The ledger only covers calls made through Relay on this PC: days before its first row are unknown, not zero.
    tracked = since or today
    daily["since"] = since.isoformat() if since else None
    daily["nodata"] = day < tracked
    daily["recent"] = [dict({"date": d.isoformat(), "cost": recent[d]}, **({"nodata": True} if d < tracked else {})) for d in sorted(recent)]
    return daily
