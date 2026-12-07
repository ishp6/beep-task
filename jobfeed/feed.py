"""Tiny job feed for freshers. Read data/jobs.json, clean it, and filter it."""
import json, re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit

ROOT = Path(__file__).resolve().parent.parent
CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram", "delhi": "New Delhi", "navi mumbai": "Mumbai"}

def load(path=ROOT / "data" / "jobs.json"):
    with open(path, encoding="utf-8") as f:  # JSON is UTF-8; Windows would default to cp1252
        return json.load(f)

def _clean(s):
    """Trim and collapse inner whitespace; None becomes ''."""
    return " ".join((s or "").split())

def normalize_city(city):
    c = _clean(city)
    return CITY_ALIASES.get(c.lower(), c.title())

def min_years(experience):
    """Smallest number of years a post accepts. 'Fresher'/'Internship' = 0. None if unknown."""
    e = "" if experience is None else str(experience).lower()
    if "fresher" in e or "intern" in e:
        return 0
    nums = re.findall(r"\d+", e)
    return min(map(int, nums)) if nums else None

def is_fresher(job):
    """A post is for freshers if it accepts 0 or 1 years."""
    y = min_years(job.get("experience"))
    return y is not None and y <= 1

def _strip_tracking(url):
    """URL without utm_* query params, so a tagged repost matches its original."""
    u = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True) if not k.lower().startswith("utm_")]
    return u._replace(query=urlencode(q)).geturl()

def dedupe(jobs):
    """Remove the same post listed twice: company + title (any case), normalized city, URL minus utm_* params."""
    seen, out = set(), []
    for j in jobs:
        k = (_clean(j.get("company")).casefold(), _clean(j.get("title")).casefold(),
             normalize_city(j.get("city")), _strip_tracking(j.get("url", "")))
        if k not in seen:
            seen.add(k)
            out.append(j)
    return out

def fresher_feed(jobs):
    """Filter before dedupe, so a senior post can't shadow a fresher one."""
    return [dict(j, city=normalize_city(j.get("city"))) for j in dedupe(filter(is_fresher, jobs))]

def search(jobs, city=None, role_contains=None, fresher_only=True):
    """Deduped feed, filtered by city (aliases ok) and title substring (any case), newest first."""
    out = fresher_feed(jobs) if fresher_only else [dict(j, city=normalize_city(j.get("city"))) for j in dedupe(jobs)]
    if _clean(city):
        c = normalize_city(city)
        out = [j for j in out if j["city"] == c]
    q = _clean(role_contains).casefold()
    if q:
        out = [j for j in out if q in _clean(j.get("title")).casefold()]
    return sorted(out, key=lambda j: j.get("posted_on") or "", reverse=True)  # ISO dates sort as strings; undated last

if __name__ == "__main__":  # python -m jobfeed.feed -> web/feed.json, so the page never re-implements cleaning
    out = ROOT / "web" / "feed.json"
    out.write_text(json.dumps(search(load()), indent=1) + "\n")
    print(f"wrote {out}")
