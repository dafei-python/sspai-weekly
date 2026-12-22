#!/usr/bin/env python3
"""生成少数派 Matrix 栏目的 RSS feed。

数据来源：https://sspai.com/api/v1/article/matrix/page/get
该接口本身就是 Matrix 栏目，不需要标题过滤（tag 接口查 Matrix 返回空）。

guid 与旧 RSSHub feed 保持一致（https://sspai.com/post/{id}），
这样在 FeedMe 里只改订阅地址不会把历史文章重新算成未读。

用法：
    python3 sspai_matrix_feed.py             # 输出 sspai-matrix.xml
    python3 sspai_matrix_feed.py out.xml     # 指定输出文件
"""

import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

CST = timezone(timedelta(hours=8))
API = "https://sspai.com/api/v1/article/matrix/page/get"
SITE = "https://sspai.com"
CDN = "https://cdnfile.sspai.com"
LIMIT = 20
PAGE_SIZE = 50
MAX_PAGES = 2
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) sspai-weekly-feed/1.0"


def rfc822(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), CST).strftime("%a, %d %b %Y %H:%M:%S +0800")


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def fetch() -> list[dict]:
    articles: list[dict] = []
    for page in range(MAX_PAGES):
        url = f"{API}?limit={PAGE_SIZE}&offset={page * PAGE_SIZE}&created_at=0"
        payload = json.loads(get(url))
        batch = payload.get("data") or []
        articles.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        time.sleep(0.5)
    return articles


def normalize(articles: list[dict]) -> list[dict]:
    seen: dict[int, dict] = {}
    for a in articles:
        if not a.get("id") or not a.get("title"):
            continue
        seen[int(a["id"])] = a
    return sorted(seen.values(), key=lambda x: int(x.get("released_time") or 0), reverse=True)[:LIMIT]


def build_rss(articles: list[dict], self_url: str = "") -> str:
    newest = int(articles[0].get("released_time") or time.time()) if articles else int(time.time())
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        "<title>少数派 -- Matrix</title>",
        f"<link>{SITE}/matrix</link>",
    ]
    if self_url:
        parts.append(f'<atom:link href="{escape(self_url)}" rel="self" type="application/rss+xml"/>')
    parts += [
        "<description>少数派 Matrix 栏目更新</description>",
        "<language>zh-CN</language>",
        f"<lastBuildDate>{rfc822(newest)}</lastBuildDate>",
        "<ttl>60</ttl>",
    ]
    for a in articles:
        link = f"{SITE}/post/{a['id']}"
        summary = (a.get("summary") or "").strip()
        banner = (a.get("banner") or "").strip()
        html = f"<p>{escape(summary)}</p>"
        if banner:
            img = banner if banner.startswith("http") else f"{CDN}/{banner.lstrip('/')}"
            html = f'<p><img src="{escape(img)}" alt=""/></p>' + html
        parts += [
            "<item>",
            f"<title>{escape(a['title'])}</title>",
            f"<link>{escape(link)}</link>",
            f'<guid isPermaLink="true">{escape(link)}</guid>',
            f"<pubDate>{rfc822(a.get('released_time') or 0)}</pubDate>",
            f"<description>{escape(html)}</description>",
            "</item>",
        ]
    parts += ["</channel>", "</rss>", ""]
    return "\n".join(parts)


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "sspai-matrix.xml")
    self_url = os.environ.get("FEED_URL", "").strip()
    try:
        articles = normalize(fetch())
    except Exception as exc:
        print(f"抓取失败：{exc}", file=sys.stderr)
        return 1
    if not articles:
        print("未匹配到任何条目，保留旧 feed", file=sys.stderr)
        return 2
    out.write_text(build_rss(articles, self_url), encoding="utf-8")
    print(f"已写入 {out}，共 {len(articles)} 条；最新：{articles[0]['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
