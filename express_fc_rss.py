#!/usr/bin/env python3
"""Generate a private RSS feed from the EXPRESS.de 1. FC Koeln topic page.

Uses only Python's standard library. The category page is fetched once per run;
individual article pages are fetched only when an article is not in the cache.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path


SOURCE_URL = "https://www.express.de/sport/fussball/1-fc-koeln"
ARTICLE_PATH_PREFIX = "/sport/fussball/1-fc-koeln/"
USER_AGENT = "Mozilla/5.0 (compatible; PersonalExpressFCRSS/1.0; private use)"
TIMEOUT_SECONDS = 30
DEFAULT_ITEMS = 30
MAX_CACHE_ITEMS = 80

NS_ATOM = "http://www.w3.org/2005/Atom"
NS_CONTENT = "http://purl.org/rss/1.0/modules/content/"
NS_MEDIA = "http://search.yahoo.com/mrss/"
ET.register_namespace("atom", NS_ATOM)
ET.register_namespace("content", NS_CONTENT)
ET.register_namespace("media", NS_MEDIA)


def fetch(url: str) -> str:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "de-DE,de;q=0.9",
        },
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


class CategoryParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.current: dict[str, str] | None = None
        self.articles: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = dict(attrs_list)
        if tag == "article" and "data-content-article" in attrs:
            if self.current is None:
                self.current = {
                    "title": (attrs.get("aria-label") or "").strip(),
                    "url": "",
                    "image": "",
                }
                self.depth = 1
            else:
                self.depth += 1
            return

        if self.current is None:
            return

        if tag == "a" and not self.current["url"]:
            href = (attrs.get("href") or "").split("#", 1)[0]
            path = urllib.parse.urlparse(href).path
            if path.startswith(ARTICLE_PATH_PREFIX) and re.search(r"-\d+/?$", path):
                self.current["url"] = urllib.parse.urljoin(SOURCE_URL, href)

        if tag == "img" and not self.current["image"]:
            image = attrs.get("src") or ""
            if image.startswith("http"):
                self.current["image"] = html.unescape(image)

    def handle_endtag(self, tag: str) -> None:
        if self.current is None or tag != "article":
            return
        self.depth -= 1
        if self.depth == 0:
            if self.current["url"] and self.current["title"]:
                self.articles.append(self.current)
            self.current = None


class ArticleMetaParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        if tag != "meta":
            return
        attrs = dict(attrs_list)
        key = (attrs.get("property") or attrs.get("name") or "").lower()
        content = (attrs.get("content") or "").strip()
        if key and content:
            self.meta[key] = content


def parse_category(page: str, limit: int) -> list[dict[str, str]]:
    parser = CategoryParser()
    parser.feed(page)
    unique: list[dict[str, str]] = []
    seen: set[str] = set()
    for article in parser.articles:
        if article["url"] in seen:
            continue
        seen.add(article["url"])
        unique.append(article)
        if len(unique) >= limit:
            break
    return unique


def parse_article(page: str, fallback: dict[str, str]) -> dict[str, str]:
    parser = ArticleMetaParser()
    parser.feed(page)
    meta = parser.meta

    published_match = re.search(r'"datePublished"\s*:\s*"([^"]+)"', page)
    modified_match = re.search(r'"dateModified"\s*:\s*"([^"]+)"', page)
    published = published_match.group(1) if published_match else ""
    modified = modified_match.group(1) if modified_match else published

    return {
        "title": meta.get("og:title", fallback["title"]),
        "url": fallback["url"],
        "description": meta.get("og:description", meta.get("description", "")),
        "image": meta.get("og:image", fallback.get("image", "")),
        "published": published,
        "modified": modified,
    }


def load_cache(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        items = raw.get("items", []) if isinstance(raw, dict) else []
        return {item["url"]: item for item in items if isinstance(item, dict) and item.get("url")}
    except (OSError, ValueError, TypeError):
        return {}


def parse_iso(value: str) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return datetime.now(timezone.utc)


def save_cache(path: Path, items: list[dict[str, str]]) -> None:
    payload = {
        "source": SOURCE_URL,
        "updated": datetime.now(timezone.utc).isoformat(),
        "items": items[:MAX_CACHE_ITEMS],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_rss(items: list[dict[str, str]], feed_url: str | None = None) -> bytes:
    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    ET.SubElement(channel, "title").text = "EXPRESS.de – 1. FC Köln"
    ET.SubElement(channel, "link").text = SOURCE_URL
    ET.SubElement(channel, "description").text = (
        "Neue Beiträge von EXPRESS.de zum 1. FC Köln. Privater, inoffizieller Feed."
    )
    ET.SubElement(channel, "language").text = "de-DE"
    ET.SubElement(channel, "lastBuildDate").text = format_datetime(datetime.now(timezone.utc))
    ET.SubElement(channel, "generator").text = "PersonalExpressFCRSS"
    ET.SubElement(channel, "ttl").text = "30"
    if feed_url:
        ET.SubElement(channel, f"{{{NS_ATOM}}}link", {
            "href": feed_url,
            "rel": "self",
            "type": "application/rss+xml",
        })

    for article in items:
        entry = ET.SubElement(channel, "item")
        ET.SubElement(entry, "title").text = article["title"]
        ET.SubElement(entry, "link").text = article["url"]
        ET.SubElement(entry, "guid", {"isPermaLink": "true"}).text = article["url"]
        ET.SubElement(entry, "pubDate").text = format_datetime(parse_iso(article.get("published", "")))
        summary = article.get("description", "")
        ET.SubElement(entry, "description").text = summary
        body = ""
        if article.get("image"):
            image_url = html.escape(article["image"], quote=True)
            body += f'<p><img src="{image_url}" alt=""></p>'
            ET.SubElement(entry, f"{{{NS_MEDIA}}}content", {
                "url": article["image"],
                "medium": "image",
            })
        if summary:
            body += f"<p>{html.escape(summary)}</p>"
        body += f'<p><a href="{html.escape(article["url"], quote=True)}">Artikel bei EXPRESS.de öffnen</a></p>'
        ET.SubElement(entry, f"{{{NS_CONTENT}}}encoded").text = body

    ET.indent(rss, space="  ")
    return ET.tostring(rss, encoding="utf-8", xml_declaration=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create an RSS feed for EXPRESS.de 1. FC Köln news")
    parser.add_argument("--output", default="rss.xml", help="RSS output path")
    parser.add_argument("--cache", default=".rss-cache.json", help="Metadata cache path")
    parser.add_argument("--items", type=int, default=DEFAULT_ITEMS, help="Number of feed items")
    parser.add_argument("--feed-url", default="", help="Public URL of rss.xml (optional)")
    args = parser.parse_args()

    output_path = Path(args.output)
    cache_path = Path(args.cache)
    cached = load_cache(cache_path)

    try:
        category_items = parse_category(fetch(SOURCE_URL), max(args.items, DEFAULT_ITEMS))
    except (OSError, urllib.error.URLError) as exc:
        raise SystemExit(f"Category page could not be fetched: {exc}") from exc

    if not category_items:
        raise SystemExit("No article links found; the page structure may have changed.")

    gathered: list[dict[str, str]] = []
    for teaser in category_items:
        if teaser["url"] in cached:
            gathered.append(cached[teaser["url"]])
            continue
        try:
            gathered.append(parse_article(fetch(teaser["url"]), teaser))
        except (OSError, urllib.error.URLError):
            gathered.append({
                **teaser,
                "description": "",
                "published": datetime.now(timezone.utc).isoformat(),
                "modified": datetime.now(timezone.utc).isoformat(),
            })
        time.sleep(0.35)

    # Keep older cached items so entries do not vanish immediately when the
    # source page changes. Sort newest first and limit the published feed.
    known_urls = {item["url"] for item in gathered}
    gathered.extend(item for url, item in cached.items() if url not in known_urls)
    gathered.sort(key=lambda item: parse_iso(item.get("published", "")), reverse=True)

    save_cache(cache_path, gathered)
    output_path.write_bytes(build_rss(gathered[: args.items], args.feed_url or None))
    print(f"Wrote {min(len(gathered), args.items)} items to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
