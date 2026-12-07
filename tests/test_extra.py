"""Regression tests for what the data recon and the odd-input review found (see SOLUTION.md)."""
import json
from pathlib import Path
from jobfeed.feed import load, normalize_city, min_years, is_fresher, dedupe, fresher_feed, search

JOBS = load(Path(__file__).parent.parent / "data" / "jobs.json")
CANON = {"Bengaluru", "Gurugram", "Hyderabad", "Mumbai", "New Delhi", "Pune", "Remote"}

def job(exp="Fresher", city="Pune", url="https://x/1", title="Data Analyst"):
    return {"company": "Acme Labs", "title": title, "city": city, "experience": exp, "url": url}

def test_every_city_spelling_in_data_maps_to_one_name():
    assert normalize_city("Delhi") == "New Delhi"
    assert normalize_city("Gurgaon") == "Gurugram"
    assert normalize_city("Navi Mumbai") == "Mumbai"
    assert normalize_city("  pune ") == "Pune"
    assert {normalize_city(j["city"]) for j in JOBS} == CANON

def test_every_experience_string_in_data():
    expected = {"Fresher": 0, "Freshers welcome": 0, "Internship": 0, "0-1 years": 0, "0 to 1 year": 0,
                "0-2 yrs": 0, "1-3 years": 1, "2+ years": 2, "3-5 years": 3, "5+ years": 5}
    assert {e: min_years(e) for e in expected} == expected
    assert {j["experience"] for j in JOBS} == set(expected)  # data has no string we haven't covered
    assert is_fresher(job("1-3 years"))
    assert not is_fresher(job("2+ years"))

def test_dedupe_drops_tracking_repost_but_keeps_real_query_params():
    assert len(dedupe([job(url="https://x/1"), job(url="https://x/1?utm_source=feed&utm_medium=a")])) == 1
    assert len(dedupe([job(url="https://x/p?id=1"), job(url="https://x/p?id=2&utm_source=feed")])) == 2

def test_dedupe_merges_city_aliases_and_tolerates_missing_url():
    assert len(dedupe([job(city="Delhi"), job(city="new delhi")])) == 1
    assert len(dedupe([{"company": "A", "title": "T", "city": "Pune"}, {"company": "a", "title": "t", "city": "PUNE"}])) == 1

def test_senior_post_listed_first_cannot_hide_fresher_post():
    # recon: J065 (5+ years) used to hide J110 (Fresher): same company/title/city, different URL
    senior, fresher = job("5+ years", url="https://x/65"), job("Fresher", url="https://x/110")
    assert fresher_feed([senior, fresher]) == [fresher]
    # same URL too: filtering before dedupe still keeps the fresher post
    assert fresher_feed([job("5+ years"), job("Fresher")]) == [job("Fresher")]

def test_real_feed():
    feed = fresher_feed(JOBS)
    ids = {j["id"] for j in feed}
    # posts the starter dropped: 0-2/1-3 ranges, and the 7 shadowed by a senior twin
    assert {"J006", "J037", "J081", "J110", "J141", "J217", "J223", "J241", "J272", "J273"} <= ids
    assert {j["city"] for j in feed} == CANON
    assert not any("utm_" in j["url"] for j in feed)
    assert all(is_fresher(j) for j in feed)
    assert len(dedupe(feed)) == len(feed)

# --- odd-input review ---

def test_inner_whitespace_is_collapsed_everywhere():
    assert normalize_city("Navi  Mumbai") == "Mumbai"
    assert normalize_city(" new	delhi ") == "New Delhi"
    messy = dict(job(), company=" Acme  Labs ", title="data  ANALYST", city=" PUNE ")
    assert dedupe([job(), messy]) == [job()]
    assert search([job(city="Navi Mumbai")], city="  navi   mumbai ")[0]["city"] == "Mumbai"
    assert search([job(title="Data  Analyst")], role_contains=" data   analyst ") != []

def test_missing_or_null_fields_do_not_crash_the_feed():
    assert normalize_city(None) == ""
    assert min_years(None) is None
    assert (min_years(0), min_years(2)) == (0, 2)  # JSON numbers, not strings
    assert (min_years("0 - 2 yrs"), min_years("  1-3 years  ")) == (0, 1)  # spaced ranges already worked
    assert is_fresher({}) is False
    assert len(dedupe([dict(job(), company=None), dict(job(), company=None)])) == 1
    assert fresher_feed([job(city=None)])[0]["city"] == ""
    undated = dict(job(url="https://x/2"), posted_on=None)
    dated = dict(job(), posted_on="2026-11-01")
    assert [j["url"] for j in search([undated, dated])] == ["https://x/1", "https://x/2"]  # undated sorts last

def test_load_reads_utf8_from_any_working_directory(tmp_path, monkeypatch):
    f = tmp_path / "jobs.json"
    f.write_text(json.dumps([{"company": "Café Ltd", "experience": "0–2 yrs"}], ensure_ascii=False), encoding="utf-8")
    assert load(f) == [{"company": "Café Ltd", "experience": "0–2 yrs"}]
    monkeypatch.chdir(tmp_path)
    assert len(load()) == len(JOBS) == 325
