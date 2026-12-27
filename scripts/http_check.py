"""Run ordered HTTP assertions against one authorized lab origin. No external redirects."""

import argparse
import json
import os
import sys
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    ProxyHandler,
    Request,
    build_opener,
)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("base")
    p.add_argument("cases", type=Path)
    p.add_argument("--post", action="store_true", help="allow reviewed POST cases")
    a = p.parse_args()
    origin = urlsplit(a.base)
    if (
        origin.scheme not in ("http", "https")
        or not origin.hostname
        or origin.username is not None
        or origin.query
        or origin.fragment
    ):
        sys.exit("Use a lab base URL without credentials or query")
    cases = json.loads(a.cases.read_text(encoding="utf-8-sig"))
    if not cases:
        sys.exit("No tests")
    for i, c in enumerate(cases):
        if i == 0 or c.get("fresh"):
            client = build_opener(
                ProxyHandler({}), NoRedirect(), HTTPCookieProcessor(CookieJar())
            )
        url = urljoin(a.base.rstrip("/") + "/", c["path"])
        if urlsplit(url)[:2] != origin[:2]:
            sys.exit("Blocked cross-origin request")
        data = None
        if "form" in c or "env_form" in c:
            if not a.post:
                sys.exit("Review POST and pass --post explicitly")
            values = dict(c.get("form", {}))
            values.update({k: os.environ[v] for k, v in c.get("env_form", {}).items()})
            data = urlencode(values, doseq=True).encode("ascii")
        try:
            response = client.open(Request(url, data=data), timeout=25)
        except HTTPError as err:
            response = err
        with response:
            body = response.read(4194305)
            if len(body) > 4194304:
                sys.exit("Response too large")
            text = body.decode(
                c.get("encoding") or response.headers.get_content_charset() or "utf-8",
                "replace",
            )
            ok = (
                response.code == c.get("status", 200)
                and all(x in text for x in c.get("contains", []))
                and not any(x in text for x in c.get("absent", []))
                and all(text.count(k) == v for k, v in c.get("counts", {}).items())
            )
            print(
                i + 1, c["label"], response.code, "PASS" if ok else "FAIL", flush=True
            )
            if not ok:
                sys.exit(1)


if __name__ == "__main__":
    main()
