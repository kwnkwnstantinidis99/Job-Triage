"""Optional Jobindex (jobindex.dk) source, read from the RSS version of its search. Off by default: JT_JOBINDEX=1.

One request per query, first page only: Jobindex's robots.txt disallows paginated search URLs, so never add page=.
Set your own queries with JT_JOBINDEX_QUERIES="sustainability,ESG,LCA".
"""

from __future__ import annotations

import html
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

QUERIES = ["sustainability", "bæredygtighed", "ESG", "LCA", "klima", "energy", "energi"]
BASE = "https://www.jobindex.dk/jobsoegning.rss"
USER_AGENT = "job-triage/0.1 (personal job search)"
DELAY = 2.0
MAX_PAGES = 1
SRC = "JI"

_H4 = re.compile(r"<h4\b[^>]*>(.*?)</h4>", re.I | re.S)
_AREA = re.compile(r"<span\b[^>]*class=[\"'][^\"']*jix_robotjob--area[^\"']*[\"'][^>]*>(.*?)</span>", re.I | re.S)


def enabled() -> bool:
    return os.environ.get("JT_JOBINDEX") == "1"


def queries() -> list[str]:
    own = [q.strip() for q in os.environ.get("JT_JOBINDEX_QUERIES", "").split(",") if q.strip()]
    return own or QUERIES


def _clean(fragment: str) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return " ".join(text.replace("​", "").split())


def parse_feed(xml: str | bytes) -> list[dict]:
    """Extract {t, c, u, src, loc} from a Jobindex RSS search feed.

    The item <title> is "<job title>, <employer>"; the description holds an HTML card with the title and area.
    """
    jobs = []
    for item in ET.fromstring(xml).iter("item"):
        url = (item.findtext("link") or "").strip()
        heading = " ".join((item.findtext("title") or "").split())
        card = item.findtext("description") or ""
        if not url.startswith("https://"):
            continue
        h4 = _H4.search(card)
        title = _clean(h4.group(1)) if h4 else ""
        if title and heading.startswith(title + ","):
            company = heading[len(title) + 1 :].strip()
        elif ", " in heading:
            head, company = heading.rsplit(", ", 1)
            title = title or head
        else:
            title, company = title or heading, ""
        if not title:
            continue
        area = _AREA.search(card)
        jobs.append({"t": title, "c": company or "Jobindex", "u": url, "src": SRC, "loc": _clean(area.group(1)) if area else ""})
    return jobs


def _download(query: str) -> bytes:
    url = BASE + "?" + urllib.parse.urlencode({"q": query})
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def fetch_jobs(download=_download, sleep=time.sleep) -> tuple[list[dict], list[str]]:
    """Run every query and return (jobs without duplicates, errors). One failed query does not stop the rest."""
    if not enabled():
        return [], []
    found: dict[str, dict] = {}
    errors = []
    for i, query in enumerate(queries()):
        if i:
            sleep(DELAY)
        try:
            for job in parse_feed(download(query)):
                found.setdefault(job["u"], job)
        except (OSError, ET.ParseError, ValueError) as exc:  # a network or feed problem should not kill a scan
            errors.append(f"{query}: {exc}"[:120])
    return list(found.values()), errors
