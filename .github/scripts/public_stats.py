"""Public project statistics for the last 42 complete days in Beijing."""

import json
import os
from datetime import datetime, time, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

LOGIN = "Unirevora"
OWNER_ID = 50532990
BEIJING = timezone(timedelta(hours=8))
DAY_COUNT = 42


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _pages(path, **params):
    # Never follow URLs from redirects or pagination headers with credentials.
    client = build_opener(_NoRedirect())
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-public-stats"}
    if token := os.environ.get("PROFILE_STATS_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    page = 1
    while True:
        query = urlencode(dict(params, per_page=100, page=page))
        request = Request(f"https://api.github.com/{path}?{query}", headers=headers)
        try:
            with client.open(request, timeout=30) as response:
                items = json.load(response)
                links = response.headers.get("Link", "")
        except HTTPError as exc:
            with exc:
                if exc.code == 409 and page == 1 and path.endswith("/commits"):
                    message = json.load(exc).get("message", "")
                    if message.lower().rstrip(".") == "git repository is empty":
                        return
            raise RuntimeError(f"GitHub statistics request failed (HTTP {exc.code})") from None
        except (OSError, ValueError) as exc:
            raise RuntimeError(f"GitHub statistics request failed ({type(exc).__name__})") from None
        if not isinstance(items, list):
            raise ValueError("Expected a GitHub list response")
        yield from items
        if 'rel="next"' not in links:
            return
        page += 1


def _utc(value):
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def collect() -> dict:
    stop = datetime.combine(datetime.now(BEIJING).date(), time.min, BEIJING)
    start = stop - timedelta(days=DAY_COUNT)
    repos = {}
    for repo in _pages(f"users/{LOGIN}/repos", type="owner", sort="full_name"):
        if (
            repo["owner"]["id"] == OWNER_ID
            and not repo["private"]
            and not repo["fork"]
            and repo["name"].casefold() != LOGIN.casefold()
        ):
            repos[repo["id"]] = repo["name"]
    if not repos:
        raise ValueError("No public projects found; refusing to replace existing statistics")

    days = [0] * DAY_COUNT
    seen = set()
    for project in repos.values():
        name = quote(project, safe="")
        # Omitting sha selects the default branch. The author query can miss
        # linked identities, so match the public account ID on each result.
        commits = _pages(
            f"repos/{LOGIN}/{name}/commits",
            since=_utc(start - timedelta(seconds=1)),
            until=_utc(stop),
        )
        for item in commits:
            author = item["author"]
            if author is None or author["id"] != OWNER_ID or item["sha"] in seen:
                continue
            stamp = datetime.fromisoformat(item["commit"]["committer"]["date"])
            if start <= stamp < stop:
                days[(stamp - start).days] += 1
                seen.add(item["sha"])

    return {
        "projects": len(repos),
        "days": days,
        "start": start.date().isoformat(),
        "end": (stop.date() - timedelta(days=1)).isoformat(),
    }


if __name__ == "__main__":
    print(json.dumps(collect()))
