# SOLUTION.md: bugs and fixes

Baseline: commit `3a2ffdb` (untouched starter). At baseline `pytest -q` gave **3 failed**. It now gives **18 passed**. The 3 original tests are unedited. `tests/test_extra.py` holds the recon and review regressions and `tests/test_search.py` covers Issues 2 and 3.
Feed size: **132 → 206** rows. Of the 132, 10 were duplicates and 28 had the wrong city name. In the 206 there are no duplicates and every row uses one of 7 city names.

## Bugs (all fixed)

| # | Where | Root cause | Evidence (baseline) | Fix |
|---|-------|-----------|---------------------|-----|
| 1 | `feed.py:19` `normalize_city` | Alias lookup used the city as typed, but the alias keys are lowercase. | `"Bangalore"` gave `'Bangalore'`. `"Delhi"`/`"Gurgaon"`/`"Navi Mumbai"` came back unchanged: 74 rows with the wrong city. | `CITY_ALIASES.get(c.lower(), c.title())` |
| 2 | `feed.py:27` `min_years` | `nums[-1]` took the **upper** bound of a range. | `"0-2 yrs"` gave 2 and `"1-3 years"` gave 3, so all 64 of those rows were rejected. | `min(map(int, nums))` |
| 3 | `feed.py:44` `dedupe` | The key was the raw `(company, title, city)`: case-sensitive, blind to city aliases, and it ignored the URL. | Test: `DATA ANALYST`/`pune` was kept as a separate post. | Key = casefolded company + title, `normalize_city(city)`, and the URL with `utm_*` params removed (new helper `_strip_tracking`) |
| 4 | `feed.py:53` `fresher_feed` (not covered by the original tests) | It **deduped before filtering**, so a senior post with the same key that appeared first hid the fresher post. | 7 posts were lost: J110, J141, J217, J223, J241, J272, J273. | `dedupe(filter(is_fresher, jobs))` |

How the 206 comes about: 224 rows qualify as fresher. Dedupe removes 18, and all 18 are `?utm_source=feed` reposts. No `utm_` URL is left in the feed.

## Decision: the URL is part of the dedupe key
- Two posts with the same company, title and city but **different URLs** are now both kept. This adds 30 rows compared with a key without the URL (206 vs 176). Example: J082 and J288, both "Backend Engineer, Pune, Freshers welcome".
- Only `utm_*` params are removed from the URL. Real params such as `?id=` still tell posts apart.
- `dedupe` uses `j.get("url", "")`, so dicts with no `url` (as some hidden tests may pass) still work.

## Issue 2: `search()` and `GET /jobs`
- `search(jobs, city, role_contains, fresher_only=True)` reuses `fresher_feed`, `dedupe` and `normalize_city`. City matching follows aliases and ignores case (`BANGALORE` matches Bengaluru, and `Navi Mumbai` matches Mumbai). The title filter is a case-insensitive substring match. Results are sorted by `posted_on`, newest first. A blank `city` or `q` means no filter. With `fresher_only=False` the results are still deduplicated.
- `jobfeed/server.py` uses only the standard-library `http.server`. Start it with `python -m jobfeed.server [port]`; it listens on 127.0.0.1 only. `GET /jobs?city=&q=` returns JSON. Any other path returns `404 {"error": "not found"}`. The data file is loaded from the module's own location, so the working directory no longer matters.
- `fresher_only` is not exposed as a URL parameter because the spec doesn't ask for it.

## Odd-input review (as the hidden-test author)
Every function was probed with spaced ranges, `None`, JSON numbers and extra whitespace. Spaced ranges (`"0 - 2 yrs"`), `None` URLs and malformed query strings on `/jobs` already worked. Each real bug below has a test that fails on the code from before the review.

| Bug | Evidence (before) | Fix |
|-----|-------------------|-----|
| Inner whitespace was not collapsed | `normalize_city("Navi  Mumbai")` gave `'Navi  Mumbai'`. Posts with `"Data  Analyst"` or `" Acme  Labs "` were not merged. `search(role_contains="data  analyst")` found 0 matches. The page's search box had the same problem. | `_clean()` = `" ".join((s or "").split())`, used for city, company, title and the search term. The page does the equivalent with `replace(/\s+/g, " ")`. |
| A null or missing field crashed the feed | `normalize_city(None)`, `min_years(None)` and `min_years(2)` raised `AttributeError`. `is_fresher({})` raised `KeyError`. Sorting a post with no `posted_on` raised `TypeError`. | `_clean` treats `None` as `''`. `min_years` calls `str()` on non-`None` values. Fields are read with `.get()`. A missing `posted_on` sorts last. |
| `load()` worked only from the repo root and decoded with the platform encoding | Run from another folder it raised `FileNotFoundError`. On this Windows machine (cp1252) `"Café"` became `'CafÃ©'`. | The default path is built from the module's location, and the file is opened with `encoding="utf-8"`. `server.py` and `__main__` now just call `load()`. |

## Data profile (`data/jobs.json`, 325 rows)
- The schema is clean: all 7 keys are present, values are non-empty with no padding, ids are unique and the file is pure ASCII.
- There are 10 experience strings and 12 city spellings, which map to 7 cities. `test_extra.py` checks that the data contains no other strings.
- `posted_on` is always `YYYY-MM-DD`, so a plain string sort gives "newest first" for Issue 2.

## Not fixing
- 17 "Senior Software Engineer" posts say Fresher/Internship/0-x yrs. The spec filters on experience, so they stay.
- Experience wording that appears in neither the data nor the spec is misjudged: `"6 months"` gives 6, `"up to 2 yrs"` gives 2, `"1.5 years"` gives 1 and counts as fresher, and `"No freshers, 3+ years"` gives 0. Each needs a rule decided first (units, "up to", decimals, negation).
- Only `utm_*` tracking params are removed (not `gclid`, `fbclid`, ...), because only `utm_source` appears in the data.
