# 全球简报

全球简报是一个中文新闻聚合项目，使用 Vue、FastAPI 和 SQLite。它从媒体 RSS 采集报道，支持按主题浏览历史新闻，并可用 OpenAI 兼容模型为新闻评分、翻译标题和合并同一事件的报道。

[打开在线演示](https://bilibili2233kkxx.github.io/news-brief-site/)（静态新闻快照）

## Windows 本地运行

安装 uv 和 Node.js 后，双击 `start-news.cmd`。它会准备依赖、构建页面、在没有本地媒体报道时导入 RSS，再打开浏览器。启动窗口保持开启，按 `Ctrl+C` 可以停止服务。

默认访问 [全球简报](http://127.0.0.1:8000)。如端口被其他应用占用，可在项目目录运行 `.\start-news.cmd --port 8010`。

也可以在仓库根目录逐步执行：

```powershell
uv sync
uv run python -m backend.brief --media
npm --prefix frontend ci
npm --prefix frontend run build
uv run uvicorn backend.brief:app
```

打开 [全球简报](http://127.0.0.1:8000)。默认显示「评分新闻」，点击「历史新闻」可看媒体 RSS。双击 `fetch-news.cmd` 或执行 `uv run python -m backend.brief --media` 刷新媒体报道。用 `uv run python -m backend.brief` 导入 News Minimalist 历史简报，离线导入简报可传入 `--file <RSS 文件路径>`。数据库默认为仓库根目录的 `news.sqlite3`，可用 `NEWS_DB` 指定路径。

## 新闻来源

媒体入口配置在 `backend/media_feeds.py`。采集程序直接访问媒体 RSS，按规范化的原文链接去重。历史新闻按发布时间倒序，每次显示 50 条，点「加载更多」可查看更早的报道。分类筛选适用于整个报道库。时间按北京时间显示。

首批选源参考 World Monitor，另有 CNA 亚洲频道、The Japan Times 和 Globo G1。 [World Monitor 的来源配置](https://github.com/koala73/worldmonitor/blob/main/src/config/feeds.ts)

## 生成精选简报

RSS 采集完成后，连接一个支持 JSON 输出的 OpenAI 兼容模型服务，再运行 `score-news.cmd` 评分。执行成功后刷新网页即可。在项目目录运行 `.\score-news.cmd --workers 6` 可调整评分并发。

也可以直接执行对应的 Python 命令：

```powershell
uv run python -m backend.brief --score --workers 4
```

默认给北京时间当天首次采集的全部报道评分（可用 `--limit` 限制篇数），每批 12 篇，关闭思考。同一模型已经给相同标题和摘要评过分时，直接复用结果。重复采集同一链接保留首次采集日期。

「评分新闻」保留所选日期已评分的全部报道。评分命令会让模型核对疑似重复的报道，同一事件默认折叠为一条，展开可查看每篇的分数、理由和原文。分类和分数滑杆筛选报道后再折叠。同日有新结果时更新同一期，候选未变化时沿用已经发布的结果。评分或事件判断失败时，已发布的评分新闻仍可阅读。

对已有的最新一期补做折叠时，可以运行 `uv run python -m backend.brief --fold-latest --workers 4`，复用已保存的分数。

默认端点为 `http://127.0.0.1:8001/v1`，只有一个可用模型时自动选取。可用 `NEWS_LLM_BASE_URL`、`NEWS_LLM_MODEL` 和 `NEWS_LLM_API_KEY` 覆盖。评分并发独立于 RSS 拉取并发。

使用其他模型服务时，可以在同一个 PowerShell 会话中设置下列变量，再运行评分命令。将示例地址和模型名替换为服务提供的值，需要认证时再设置密钥。

```powershell
$env:NEWS_LLM_BASE_URL = 'https://llm.example.com/v1'
$env:NEWS_LLM_MODEL = 'your-model-id'
$env:NEWS_LLM_API_KEY = 'your-api-key'
.\score-news.cmd
```

## 中文内容

设置 `NEWS_LLM_BASE_URL`（OpenAI 兼容接口的基础 URL，包含服务商要求的版本路径）、`NEWS_LLM_MODEL`，以及服务商要求的 `NEWS_LLM_API_KEY`，再运行：

```powershell
uv run python -m backend.brief --translate
```

此翻译命令用于历史 News Minimalist 简报。媒体精选的中文标题和「为什么值得看」由评分命令生成。

## 本地开发

分别运行 `uv run uvicorn backend.brief:app --reload` 和 `npm --prefix frontend run dev`，打开 Vite 提供的地址。生产构建由 FastAPI 在本地提供前端页面。

## 静态快照

在项目根目录运行以下命令。将 `dist/github-pages/` 作为静态站点目录发布，GitHub Pages 的分支发布模式还需要在目录根部添加空的 `.nojekyll`。

```powershell
npm --prefix frontend run build -- --mode snapshot --base ./ --outDir ../dist/github-pages
uv run python -m backend.export_snapshot dist/github-pages/news.json
```

[项目构想](doc/新闻简报构想.md)
