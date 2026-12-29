# wxkb — 微信公众号文章本地归档命令行工具

把 `mp.weixin.qq.com/s/...` 文章抓取并归档为保排版 Markdown + 本地化图片的命令行工具。

> 本分支为 **CLI 形态**（`cli.py` + 共享核心 `core.py`）。完整三形态（含 MCP server / CodeBuddy Skill）见默认分支 `main`。

## 安装

```bash
git clone -b cli https://github.com/AKAAKUNLEE/wechat-article-kb.git
cd wechat-article-kb
pip install -e .          # 得到 wxkb 命令；核心零硬依赖，无 requests 自动用 urllib
python -m pytest -q       # 可选：跑离线测试
```

## 命令

```bash
# 归档单篇
wxkb archive "<URL>" --save-local "D:/微信归档" --category "科技资讯" --json

# 附加研究笔记 / 覆盖标题 / 直接解析本地 HTML（跳过抓取）
wxkb archive "<URL>" --save-local DIR --notes "本文要点……" --title "标题"
wxkb archive "<URL>" --save-local DIR --from-html "@page.html"

# 批量（urls.txt 每行一个 URL，篇间隔防风控）
wxkb batch --urls-file urls.txt --save-local DIR --interval 3

# 环境自检（Python / 浏览器探测）
wxkb doctor
```

| 参数 | 说明 |
|---|---|
| `--save-local` | 归档根目录（必填） |
| `--category` | 分类名，留空则按公众号名 |
| `--notes` / `--notes-file` | 注入归档 MD 末尾的研究笔记 |
| `--title` | 覆盖抓取到的标题 |
| `--browser` | 浏览器命令，`auto` 自动探测 Chrome/Edge |
| `--from-html` | 直接解析本地 HTML，跳过联网 |
| `--json` | 输出结构化结果 |

## 输出结构

```
归档根/
├── INDEX.md                       # 总索引（含去重）
└── 科技资讯/2026-11/
    ├── 20261124-标题.md           # front matter + 正文 + 可选研究笔记
    ├── 20261124-标题.html         # 原始 HTML 备份
    └── assets/img_01.jpg …        # mmbiz 图片本地化
```

## 特性

- 抓取三级回退：HTTP 微信 UA → 无头浏览器 `--dump-dom` → **`content_noencode` 反转义**（宣传/纯文本无 `#js_content` 页）。
- 图片永久本地化、按 `分类/YYYY-MM` 归档、同 URL 重复导入自动跳过。
- 批量设 `--interval` 防风控；不绕过登录/付费墙。

MIT License.
