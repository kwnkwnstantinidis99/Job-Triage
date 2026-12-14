from html import escape

from job_triage import jobindex


def item(title, heading, url, area="København"):
    card = f'<div class="PaidJob"><h4><a href="{url}">{title}</a></h4><span class="jix_robotjob--area">{area}</span></div>'
    return f"<item><title>{escape(heading)}</title><link>{url}</link><description>{escape(card)}</description></item>"


def feed(*items):
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>{"".join(items)}</channel></rss>'.encode()


ONE = item("LCA Specialist, Products", "LCA Specialist, Products, Acme A/S", "https://www.jobindex.dk/vis-job/h1", "S&oslash;borg")
TWO = item("ESG Analyst", "ESG Analyst, Beta ApS", "https://www.jobindex.dk/vis-job/h2")


def test_parse_keeps_commas_in_title_and_decodes_entities():
    job = jobindex.parse_feed(feed(ONE))[0]
    assert job == {
        "t": "LCA Specialist, Products",
        "c": "Acme A/S",
        "u": "https://www.jobindex.dk/vis-job/h1",
        "src": "JI",
        "loc": "Søborg",
    }


def test_parse_skips_non_https_links_and_survives_a_bare_item():
    bare = "<item><title>Energy Engineer, Gamma</title><link>https://example.com/1</link></item>"
    bad = "<item><title>X, Y</title><link>javascript:alert(1)</link></item>"
    jobs = jobindex.parse_feed(feed(bare, bad))
    assert [(j["t"], j["c"]) for j in jobs] == [("Energy Engineer", "Gamma")]


def test_disabled_by_default(monkeypatch):
    monkeypatch.delenv("JT_JOBINDEX", raising=False)
    assert jobindex.fetch_jobs() == ([], [])


def test_fetch_deduplicates_and_reports_a_failed_query(monkeypatch):
    monkeypatch.setenv("JT_JOBINDEX", "1")
    monkeypatch.setenv("JT_JOBINDEX_QUERIES", "a, b, c")

    def download(query):
        if query == "b":
            raise OSError("boom")
        return feed(ONE, TWO)

    jobs, errors = jobindex.fetch_jobs(download=download, sleep=lambda _: None)
    assert len(jobs) == 2
    assert errors == ["b: boom"]
