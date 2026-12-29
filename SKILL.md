# 微信公众号文章 → 本地知识库 Markdown 归档

把用户给出的 `mp.weixin.qq.com/s/...` 文章链接抓取并归档为保排版的 Markdown，图片永久本地化，按 `分类/YYYY-MM/` 自动归档并维护 `INDEX.md` 总索引，支持重复导入去重。可额外附加一段「研究笔记」用于知识库沉淀。

## 触发条件

用户给出一个或多个微信公众号文章 URL，并要求：保存到本地 / 导出 Markdown / 归档 / 导入本地知识库 / 建立文章库。

## 前置

- Python 3.8+，`pip install -e .`（安装 `wxkb` 命令；核心零硬依赖，无 `requests` 自动用标准库 `urllib`）。
- 浏览器兜底需本机装有 Chrome/Edge（HTTP 被风控时自动调用）。
- 抓取仅用公开微信 UA，**不绕过登录/付费墙**；仅归档用户有权访问的文章用于个人知识库。

## 工作流

### 1. 收集输入
- 从用户消息提取所有 `mp.weixin.qq.com` URL。
- **归档根目录**：用户明说则用之；未明说先问一句，不擅自选盘。
- 可选：`--category 分类名`（默认按公众号名）。

### 2. 研究（可选，本技能特色）
若用户要求"研究一下/分类/沉淀"，先用 WebFetch 读正文，提炼文章性质、核心要点、与知识库的相关性，整理成一段 Markdown 笔记，稍后用 `--notes` 附加到归档文件末尾。

### 3. 抓取与归档
```bash
wxkb archive "<URL>" --save-local "<归档根目录>" [--category "<分类>"] [--notes "<研究笔记>"] [--json]
```
脚本内置三级回退：HTTP 微信 UA 直抓 → 无头浏览器 `--dump-dom` → **`content_noencode` 反转义**（针对宣传/纯文本类文章，正文以转义 JS 串存在、HTML 无现成 `#js_content` 的情况）。

### 4. 产物
- `<根>/<分类|公众号>/<YYYY-MM>/YYYYMMDD-标题.md`：front matter（title/author/publish_time/source/category/archived_at）+ 保排版正文（标题/加粗/引用/列表完整）+ 图片本地引用。
- 同级 `.html`：原始 HTML 备份。
- `assets/`：mmbiz 图片永久本地化。
- 根目录 `INDEX.md`：自动追加一行；同 URL 已在索引则跳过（`skipped:true`）。

### 5. 反馈
`--json` 返回结构化结果：`ok/title/author/category/relative/images_localized/extract/fetch_method`。
- `extract: "js_content"` 标准文章；`extract: "content_noencode"` 走回退解析。
- `author` 为 `未知公众号` 时说明精简页未暴露公众号名，可用 WebFetch 补齐后通过 `--notes` 或后续手动修正。

## 关键约束
- **风控**：批量 >10 篇用 `wxkb batch --urls-file urls.txt --save-local DIR --interval 3`，篇间隔 ≥2–5 秒；命中验证页报 `E-FETCH-003` 而非存垃圾。
- **图片尽力而为**：个别防盗链 SVG 跳过（`images_failed` 计数），MD 以远程 URL 兜底。
- **去重**：同 URL 已在 INDEX 跳过；要重下先删旧条目再跑。
- **仅支持显式 URL**，不能枚举公众号历史文章列表。

## MCP 形态
注册为 MCP server 后暴露 `archive_wechat_article(url, save_local, category?, notes?)`、`check_archived(url, save_local)`、`doctor()` 三个工具。详见 README。
