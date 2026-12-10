"""Fetch the publisher RSS feeds used for the latest headlines."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .news_topics import classify_topic

# Publisher URLs discovered via World Monitor and News Minimalist, verified directly.
FEEDS = (
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "en", None),
    ("The Guardian", "https://www.theguardian.com/world/rss", "en", None),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "en", None),
    ("BBC Asia", "https://feeds.bbci.co.uk/news/world/asia/rss.xml", "en", None),
    ("Africanews", "https://www.africanews.com/feed/rss", "en", None),
    ("Africanews (FR)", "https://fr.africanews.com/feed/rss", "fr", None),
    ("France 24 Africa", "https://www.france24.com/en/africa/rss", "en", None),
    ("DW Deutsch", "https://rss.dw.com/xml/rss-de-all", "de", None),
    ("La Silla Vacía", "https://www.lasillavacia.com/rss", "es", None),
    ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "en", "business"),
    ("BBC Science", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml", "en", "science"),
    ("BBC Health", "https://feeds.bbci.co.uk/news/health/rss.xml", "en", "health"),
    ("CNA Asia", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=6511", "en", None),
    ("The Japan Times", "https://www.japantimes.co.jp/feed/", "en", None),
    ("Globo G1", "https://g1.globo.com/rss/g1/", "pt", None),
)


def canonical_url(link):
    parts = urlsplit(link)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return None
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid"}]
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, urlencode(query), ""))


def parse_articles(xml, name, language, feed_topic):
    articles = []
    for item in ElementTree.fromstring(xml).findall("./channel/item"):
        link = canonical_url(item.findtext("link", "").strip())
        title = re.sub(r"\s+", " ", item.findtext("title", "")).strip()
        if not link or not title:
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate", ""))
        except (ValueError, OverflowError):
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published > datetime.now(timezone.utc):
            continue
        summary = BeautifulSoup(item.findtext("description", ""), "html.parser").get_text(" ", strip=True)
        topic = classify_topic(title, summary) if language == "en" else "other"
        articles.append({
            "url": link,
            "source": name,
            "language": language,
            "title": title,
            "summary": summary,
            "published": published.astimezone(timezone.utc).isoformat(),
            "topic": feed_topic if topic == "other" and feed_topic else topic,
            "score": None,
        })
    if not articles:
        raise ValueError("没有可用的带日期报道")
    return articles


def fetch_articles(source):
    name, url, language, feed_topic = source
    request = Request(url, headers={
        "User-Agent": "GlobalNewsBrief/0.1 (RSS reader)",
        "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.1",
    })
    try:
        with urlopen(request, timeout=12) as response:
            xml = response.read(4_000_001)
        if len(xml) > 4_000_000:
            raise ValueError("RSS 超过 4 MB")
        return name, parse_articles(xml, name, language, feed_topic), None
    except (OSError, ValueError, ElementTree.ParseError, DefusedXmlException) as error:
        return name, [], str(error)


def collect_headlines(connection_factory):
    articles = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for name, results, error in pool.map(fetch_articles, FEEDS):
            if error:
                print(f"{name}：{error}", flush=True)
                continue
            print(f"{name}：{len(results)} 条", flush=True)
            for article in results:
                previous = articles.setdefault(article["url"], article)
                if previous["topic"] == "other" and article["topic"] != "other":
                    previous["topic"] = article["topic"]
    if not articles:
        raise ValueError("本次没有抓到新闻，已保留现有内容。")
    collected = datetime.now(timezone.utc).isoformat()
    with connection_factory() as connection:
        connection.executemany("""
            INSERT INTO headline_intake (url, collected)
            SELECT ?, ? WHERE NOT EXISTS (SELECT 1 FROM headlines WHERE url = ?)
            ON CONFLICT(url) DO NOTHING
        """, [(url, collected, url) for url in articles])
        connection.executemany("""
            INSERT INTO headlines (url, published, article) VALUES (?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET published=excluded.published, article=excluded.article
        """, [(article["url"], article["published"], json.dumps(article, ensure_ascii=False))
              for article in articles.values()])
    return len(articles)
