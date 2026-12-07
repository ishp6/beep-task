# NOTES

- **What broke:** `min_years` used the upper bound ("0-2 yrs" → 2, "1-3 years" → 3). City aliases and `dedupe` were case-sensitive. `fresher_feed` removed duplicates before filtering for freshers, so a senior post listed first hid a fresher one (7 posts lost, e.g. J110).
- **What I changed:** the lowest bound now wins. Aliases match in any case. Two posts are duplicates when company and title match (any case), the city matches after aliasing, and the URL matches once `utm_*` parameters are removed. The feed is filtered first, then deduplicated. Feed size went from 132 to 206 rows, with no duplicates and 7 city names.
- **Search and API:** `search()` matches cities through aliases, matches titles in any case, and returns newest first. `GET /jobs?city=&q=` runs on the standard-library `http.server` (`python -m jobfeed.server`) and returns 404 for any other path.
- **Frontend:** `web/index.html` is plain HTML/CSS/JS. It reads `web/feed.json`, which `python -m jobfeed.feed` writes, so all cleaning stays in Python. Checked at 360px in Chrome.
- **Tests:** the 3 original tests plus 12 new ones: data-profile regressions, search, a check that `feed.json` matches the Python output, and one real HTTP round trip. All 15 pass.
- **Threw away:** a title-based "Senior" filter (the spec judges experience, so those 17 posts stay), a web framework (the standard library was enough), any cleaning logic in JS, and the one-off profiling scripts (kept out of the repo).
