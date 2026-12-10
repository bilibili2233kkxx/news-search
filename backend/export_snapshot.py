"""Export the public data used by the static Vue build."""

import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .brief import ROOT, web_url


def public_story(story):
    fields = ("title", "title_zh", "why", "score", "source", "published",
              "language", "topic", "event_id")
    return {
        **{field: story[field] for field in fields if field in story},
        "url": web_url(story.get("url")),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path to the output news.json")
    args = parser.parse_args()
    database = Path(os.environ.get("NEWS_DB", ROOT / "news.sqlite3")).resolve()
    with closing(sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)) as connection:
        connection.execute("BEGIN")
        headlines = [
            public_story(json.loads(article))
            for (article,) in connection.execute("SELECT article FROM headlines ORDER BY published DESC, url")
        ]
        issues = [
            {"id": issue_id, "title": "评分新闻", "url": None, "published": published,
             "model": True, "stories": [public_story(story) for story in json.loads(stories)]}
            for issue_id, published, stories in connection.execute(
                "SELECT -id, published, stories FROM scored_issues ORDER BY published DESC, id DESC"
            )
        ]
    args.output.write_text(json.dumps({"issues": issues, "headlines": headlines},
                                      ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
