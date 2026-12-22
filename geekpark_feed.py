#!/usr/bin/env python3
"""生成极客公园的 RSS feed（全文保留，图片走缩略图压缩）。

数据来源：官方 RSS https://www.geekpark.net/rss
该站有 cookie 挑战：首次请求必然 403 并下发 cookie + JS 跳转，
必须用同一个 CookieJar 再请求一次才能拿到 200 的完整 RSS。

图片处理：正文文字一字不动，只把 imgslim.geekpark.net 的图片 URL
加上又拍云 imageView2 参数（宽度 800 + 转 webp），实测 750KB -> 41KB。

用法：
    python3 geekpark_feed.py             # 输出 geekpark.xml
    python3 geekpark_feed.py out.xml     # 指定输出文件
"""

import http.cookiejar
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

URL = "https://www.geekpark.net/rss"
SITE = "https://www.geekpark.net"
LIMIT = 30
IMG_HOST = "imgslim.geekpark.net"
IMG_SUFFIX = "?imageView2/2/w/800/format/webp"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) sspai-weekly-feed/1.0"


def fetch() -> str:
    """两步过 cookie 挑战，返回官方 RSS 文本。"""
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    try:
        opener.open(req, timeout=30)
    except urllib.error.HTTPError:
        pass  # 首次 403，cookie 已写入 jar，继续重访
    with opener.open(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def unwrap(value: str) -> str:
    """去掉 CDATA 包裹并收掉首尾空白。"""
    value = value.strip()
    m = re.fullmatch(r"<!\[CDATA\[(.*)\]\]>", value, re.S)
    return (m.group(1) if m else value).strip()


def field(block: str, name: str) -> str:
    m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", block, re.S)
    return unwrap(m.group(1)) if m else ""


def cdata(value: str) -> str:
    return "<![CDATA[" + value.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def compress_images(html: str) -> tuple[str, int]:
    """只重写图片 src，正文其余内容原样保留。"""
    count = 0

    def repl(m: re.Match) -> str:
        nonlocal count
        prefix, quote, src = m.group(1), m.group(2), m.group(3)
        if IMG_HOST not in src:
            return m.group(0)
        src = src.split("?", 1)[0].split("#", 1)[0]
        count += 1
        return f"{prefix}{src}{IMG_SUFFIX}{quote}"

    out = re.sub(r'(<img\b[^>]*?\bsrc=(["\']))([^"\']+)\2', repl, html, flags=re.I | re.S)
    return out, count


def parse(raw: str) -> list[dict]:
    items = []
    for block in re.findall(r"<item>.*?</item>", raw, re.S):
        title = field(block, "title")
        link = field(block, "link")
        date = field(block, "pubDate")
        if not title or not link:
            continue
        body, _ = compress_images(field(block, "description"))
        items.append({"title": title, "link": link, "pubDate": date, "body": body})
    return items[:LIMIT]


def total_images(items: list[dict]) -> int:
    return sum(len(re.findall(r"<img\b", it["body"], flags=re.I)) for it in items)


def build_rss(items: list[dict], self_url: str = "") -> str:
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        "<title>极客公园</title>",
        f"<link>{SITE}</link>",
    ]
    if self_url:
        parts.append(f'<atom:link href="{escape(self_url)}" rel="self" type="application/rss+xml"/>')
    parts += [
        "<description>极客公园（全文，图片为 800px webp 缩略图）</description>",
        "<language>zh-CN</language>",
        f"<lastBuildDate>{items[0]['pubDate']}</lastBuildDate>" if items else "",
        "<ttl>60</ttl>",
    ]
    for it in items:
        parts += [
            "<item>",
            f"<title>{cdata(it['title'])}</title>",
            f"<link>{escape(it['link'])}</link>",
            f'<guid isPermaLink="true">{escape(it["link"])}</guid>',
            f"<pubDate>{it['pubDate']}</pubDate>",
            f"<description>{cdata(it['body'])}</description>",
            "</item>",
        ]
    parts += ["</channel>", "</rss>", ""]
    return "\n".join(p for p in parts if p != "")


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "geekpark.xml")
    self_url = os.environ.get("FEED_URL", "").strip()
    try:
        raw = fetch()
    except Exception as exc:
        print(f"抓取失败：{exc}", file=sys.stderr)
        return 1
    items = parse(raw)
    if not items:
        print("未解析到任何条目，保留旧 feed", file=sys.stderr)
        return 2
    out.write_text(build_rss(items, self_url), encoding="utf-8")
    print(f"已写入 {out}，共 {len(items)} 条，图片 {total_images(items)} 张（已加压缩参数）；"
          f"最新：{items[0]['title'][:40]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
