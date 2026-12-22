#!/usr/bin/env python3
"""生成少数派 Matrix 栏目的 RSS feed（全文，图片走 800px webp 缩略图）。

数据来源：
  - 列表：https://sspai.com/api/v1/article/matrix/page/get
    该接口本身就是 Matrix 栏目，不需要标题过滤（tag 接口查 Matrix 返回空）。
  - 正文：https://sspai.com/api/v1/article/info/get?id={id} 的 data.body
    这是完整的 HTML 正文；旧 RSSHub feed 的 description 就是「封面图 + body」，
    实测文字逐篇一致。列表接口的 summary 只是带省略号的摘要，不能当正文用。

图片处理：正文文字与 HTML 结构一字不动，只把 cdnfile.sspai.com 的图片 URL
（含 data-original）去掉原有 imageView2 参数，改成 ?imageView2/2/w/800/format/webp；
实测 1.48MB -> 40KB。封面图同样处理。

guid 与旧 RSSHub feed 保持一致（https://sspai.com/post/{id}），
这样在 FeedMe 里只改订阅地址不会把历史文章重新算成未读。

用法：
    python3 sspai_matrix_feed.py             # 输出 sspai-matrix.xml
    python3 sspai_matrix_feed.py out.xml     # 指定输出文件
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.sax.saxutils import escape

CST = timezone(timedelta(hours=8))
API = "https://sspai.com/api/v1/article/matrix/page/get"
DETAIL_API = "https://sspai.com/api/v1/article/info/get"
SITE = "https://sspai.com"
CDN = "https://cdnfile.sspai.com"
IMG_HOST = "cdnfile.sspai.com"
IMG_SUFFIX = "?imageView2/2/w/800/format/webp"
LIMIT = 20
PAGE_SIZE = 50
MAX_PAGES = 2
DETAIL_RETRIES = 3
DETAIL_INTERVAL = 0.25
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) sspai-weekly-feed/1.0"


def rfc822(ts: int) -> str:
    return datetime.fromtimestamp(int(ts), CST).strftime("%a, %d %b %Y %H:%M:%S +0800")


def get(url: str, retries: int = 1) -> bytes:
    """带退避重试的 GET；retries 为额外重试次数。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    last = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except (urllib.error.URLError, OSError) as exc:
            last = exc
            if attempt < retries:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"GET failed: {url}: {last}")


def fetch() -> list[dict]:
    articles: list[dict] = []
    for page in range(MAX_PAGES):
        url = f"{API}?limit={PAGE_SIZE}&offset={page * PAGE_SIZE}&created_at=0"
        payload = json.loads(get(url, retries=2))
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


def fetch_body(article_id: int) -> str:
    """取单篇完整正文 HTML；失败返回空串，由调用方降级为摘要。"""
    url = f"{DETAIL_API}?id={article_id}"
    try:
        data = json.loads(get(url, retries=DETAIL_RETRIES)).get("data") or {}
        return (data.get("body") or "").strip()
    except Exception as exc:
        print(f"正文抓取失败 id={article_id}: {exc}", file=sys.stderr)
        return ""


def compress_images(html: str) -> tuple[str, int]:
    """只重写图片 URL（src / data-original），其余 HTML 原样保留。"""
    count = 0

    def repl(m: re.Match) -> str:
        nonlocal count
        prefix, quote, src = m.group(1), m.group(2), m.group(3)
        if IMG_HOST not in src:
            return m.group(0)
        clean = src.split("?", 1)[0].split("#", 1)[0]
        count += 1
        return f"{prefix}{clean}{IMG_SUFFIX}{quote}"

    out = re.sub(r'(\b(?:src|data-original)=(["\']))([^"\']+)\2', repl, html, flags=re.I | re.S)
    return out, count


def article_html(a: dict, body: str) -> tuple[str, int]:
    """封面图 + body（有正文）或降级摘要（无正文）。"""
    banner = (a.get("banner") or "").strip()
    cover = ""
    if banner:
        img = banner if banner.startswith("http") else f"{CDN}/{banner.lstrip('/')}"
        cover = (f'<img src="{escape(img)}" alt="Article Cover Image" '
                 f'style="display: block; margin: 0 auto;" referrerpolicy="no-referrer"/><br>')
    if body:
        html = cover + body
    else:
        summary = (a.get("summary") or "").strip()
        html = cover + f"<p>{escape(summary)}</p>"
    return compress_images(html)


def build_rss(articles: list[dict], bodies: dict[int, str], self_url: str = "") -> tuple[str, int, int]:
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
        "<description>少数派 Matrix 栏目更新（全文，图片为 800px webp 缩略图）</description>",
        "<language>zh-CN</language>",
        f"<lastBuildDate>{rfc822(newest)}</lastBuildDate>",
        "<ttl>60</ttl>",
    ]
    full = 0
    images = 0
    for a in articles:
        link = f"{SITE}/post/{a['id']}"
        body = bodies.get(int(a["id"]), "")
        if body:
            full += 1
        html, n = article_html(a, body)
        images += n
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
    return "\n".join(parts), full, images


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

    bodies: dict[int, str] = {}
    for a in articles:
        aid = int(a["id"])
        bodies[aid] = fetch_body(aid)
        time.sleep(DETAIL_INTERVAL)
    if not any(bodies.values()):
        print("全部正文抓取失败，保留旧 feed", file=sys.stderr)
        return 3

    rss, full, images = build_rss(articles, bodies, self_url)
    out.write_text(rss, encoding="utf-8")
    print(f"已写入 {out}，共 {len(articles)} 条（全文 {full} 篇），图片 {images} 个 URL 已压缩；"
          f"最新：{articles[0]['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
