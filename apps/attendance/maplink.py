"""
A Google Maps link → coordinates, for the work-location form.

Full links carry the point in the URL (a pin's "!3d…!4d…", "?q=lat,lng", "@lat,lng,zoom"…).
Short share links (maps.app.goo.gl/…, goo.gl/maps/…) are opened once to read where
they lead — only Google hosts are ever requested.
"""

import re
from urllib.parse import parse_qs, unquote, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

SHORT_HOSTS = {"maps.app.goo.gl", "goo.gl"}
GOOGLE_HOSTS = re.compile(r"(^|\.)google\.[a-z.]+$|^maps\.app\.goo\.gl$|^goo\.gl$")
_NUM = r"(-?\d{1,3}(?:\.\d+)?)"
_PAIR = re.compile(rf"^\s*{_NUM}\s*,\s*{_NUM}\s*$")


def _valid(lat, lng):
    lat, lng = float(lat), float(lng)
    return (round(lat, 6), round(lng, 6)) if -90 <= lat <= 90 and -180 <= lng <= 180 else None


def coordinates(text):
    """(lat, lng) from a Google Maps URL or a pasted "lat, lng"; None if not found."""
    text = unquote((text or "").strip())
    m = _PAIR.match(text)
    if m:
        return _valid(*m.groups())
    # a dropped pin / place: the most exact
    m = re.search(rf"!3d{_NUM}!4d{_NUM}", text)
    if m:
        return _valid(*m.groups())
    query = parse_qs(urlparse(text).query)
    for key in ("q", "query", "ll", "destination", "center", "sll"):
        for value in query.get(key, []):
            m = _PAIR.match(value.replace("loc:", ""))
            if m:
                return _valid(*m.groups())
    # the map's centre
    m = re.search(rf"@{_NUM},{_NUM}", text)
    if m:
        return _valid(*m.groups())
    m = re.search(rf"/place/{_NUM},{_NUM}", text) or re.search(rf"/search/{_NUM},\+?{_NUM}", text)
    if m:
        return _valid(*m.groups())
    return None


class _Stop(HTTPRedirectHandler):
    """Follow redirects only while they stay on Google."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not GOOGLE_HOSTS.search(urlparse(newurl).hostname or ""):
            raise ValueError(newurl)  # where it leads is enough: read the point from it
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def resolve(url, timeout=6):
    """The full address a short Google Maps link leads to (the link itself if it isn't short)."""
    host = (urlparse(url).hostname or "").lower()
    if host not in SHORT_HOSTS:
        return url
    opener = build_opener(_Stop)
    try:
        with opener.open(Request(url, headers={"User-Agent": "Mozilla/5.0"}, method="HEAD"), timeout=timeout) as res:
            return res.geturl()
    except ValueError as e:  # left Google: the address is in the error
        return str(e)
    except Exception:
        return url


def from_link(url):
    """(lat, lng, final_url) or None."""
    url = (url or "").strip()
    if not url:
        return None
    if url.startswith("http"):
        host = (urlparse(url).hostname or "").lower()
        if not GOOGLE_HOSTS.search(host):
            return None
        url = resolve(url)
    point = coordinates(url)
    return (*point, url) if point else None
