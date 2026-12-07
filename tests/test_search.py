import json, threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from jobfeed.feed import fresher_feed, is_fresher, search
from jobfeed.server import JOBS, Handler

def test_city_respects_aliases_and_case():
    blr = search(JOBS, city="bangalore")
    assert blr
    assert {j["city"] for j in blr} == {"Bengaluru"}
    assert search(JOBS, city="BANGALORE") == search(JOBS, city="Bengaluru") == blr
    assert {j["city"] for j in search(JOBS, city="Navi Mumbai")} == {"Mumbai"}  # alias, not its own city

def test_role_is_case_insensitive_substring():
    hits = search(JOBS, role_contains="ANALYST")
    assert hits
    assert hits == search(JOBS, role_contains="analyst")
    assert all("analyst" in j["title"].lower() for j in hits)

def test_newest_first_and_blank_filters_mean_no_filter():
    every = search(JOBS, city="  ", role_contains="")
    dates = [j["posted_on"] for j in every]
    assert dates == sorted(dates, reverse=True)
    assert sorted(j["id"] for j in every) == sorted(j["id"] for j in fresher_feed(JOBS))

def test_fresher_only_flag():
    assert all(is_fresher(j) for j in search(JOBS))
    everyone = search(JOBS, fresher_only=False)
    assert len(everyone) > len(search(JOBS))
    assert not all(is_fresher(j) for j in everyone)

def test_web_feed_json_is_in_sync_with_python():
    # fails if cleaning logic changes and nobody reran `python -m jobfeed.feed`
    path = Path(__file__).parent.parent / "web" / "feed.json"
    assert json.loads(path.read_text()) == search(JOBS)

def test_http_endpoint():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)  # port 0 = any free port
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        conn = HTTPConnection("127.0.0.1", srv.server_port, timeout=5)
        conn.request("GET", "/jobs?city=pune&q=Analyst")
        r = conn.getresponse()
        assert (r.status, r.getheader("Content-Type")) == (200, "application/json")
        body = json.loads(r.read())
        assert body
        assert body == search(JOBS, city="Pune", role_contains="analyst")
        for path in ("/", "/jobs/", "/nope?city=Pune"):
            conn.request("GET", path)
            r = conn.getresponse()
            assert (r.status, json.loads(r.read())) == (404, {"error": "not found"})
    finally:
        srv.shutdown()
        srv.server_close()
