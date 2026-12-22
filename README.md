# sspai-weekly

自用的多个 RSS 订阅源。GitHub Actions 每天北京时间 08:30 / 11:00 / 13:00 / 16:30 / 18:30 / 21:30 生成并提交，经 GitHub Pages 发布，jsDelivr 作为备用线路。

| 订阅源 | 主地址（Pages） | 备用（jsDelivr） |
| --- | --- | --- |
| 少数派 · 本周看什么 | https://dafei-python.github.io/sspai-weekly/feed.xml | https://fastly.jsdelivr.net/gh/dafei-python/sspai-weekly@main/feed.xml |
| 喷嚏图卦 | https://dafei-python.github.io/sspai-weekly/dapenti-tugua.xml | https://fastly.jsdelivr.net/gh/dafei-python/sspai-weekly@main/dapenti-tugua.xml |
| iDaily · 每日环球视野 | https://dafei-python.github.io/sspai-weekly/idaily.xml | https://fastly.jsdelivr.net/gh/dafei-python/sspai-weekly@main/idaily.xml |
| 极客公园 | https://dafei-python.github.io/sspai-weekly/geekpark.xml | https://fastly.jsdelivr.net/gh/dafei-python/sspai-weekly@main/geekpark.xml |
| 少数派 -- Matrix | https://dafei-python.github.io/sspai-weekly/sspai-matrix.xml | https://fastly.jsdelivr.net/gh/dafei-python/sspai-weekly@main/sspai-matrix.xml |

## 数据来源

- 少数派：标签接口 `sspai.com/api/v1/article/tag/page/get` + 整站 feed 兜底，按标题前缀过滤。
- 喷嚏图卦：`dapenti.com/blog/member-search/api.asp?channel=tugua` 列表 + 文章页正文。
- iDaily：`idaily-cdn.idailycdn.com/api/list/v3/iphone/zh-hans`；图片直连图床（又拍云 CDN）的 1920px 封面，避免 wsrv.nl 代理在部分网络下不稳定。
- 极客公园：官方 RSS `www.geekpark.net/rss`。该站有 cookie 挑战，需同一个 CookieJar 先吃一次 403 再重访；正文全文保留，图片 URL 加 `?imageView2/2/w/800/format/webp` 走 800px webp 缩略图。
- 少数派 Matrix：列表 `sspai.com/api/v1/article/matrix/page/get`（接口本身已是 Matrix 栏目），正文 `sspai.com/api/v1/article/info/get?id=` 的 `data.body`（完整 HTML，与旧 RSSHub feed 一致）；列表的 `summary` 只是带省略号的摘要，不能当正文。正文全文保留，图片 URL 改 `?imageView2/2/w/800/format/webp` 走 800px webp 缩略图。guid 与旧 RSSHub feed 一致，换订阅地址不会重复计算已读。

## 本地生成

```bash
python3 sspai_weekly_feed.py feed.xml
python3 dapenti_tugua_feed.py dapenti-tugua.xml
python3 idaily_feed.py idaily.xml
python3 geekpark_feed.py geekpark.xml
python3 sspai_matrix_feed.py sspai-matrix.xml
```

单个源失败时脚本返回非零且不覆盖旧文件，工作流里各新增源也设了 `continue-on-error`，互不影响。
