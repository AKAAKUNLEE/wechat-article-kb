# wechat-article-kb

把微信公众号文章（`mp.weixin.qq.com/s/...`）抓取并归档为**保排版 Markdown + 本地化图片**的本地知识库工具。一套核心引擎，三种交付形态：

- **CLI** —— `wxkb` 命令行
- **MCP server** —— 供 AI 客户端（CodeBuddy / Claude Desktop 等）调用
- **Skill** —— CodeBuddy / 兼容技能的 Agent 直接加载使用

> 分支说明：`main` 含全部代码；`cli` / `mcp` / `skill` 三个分支各自只保留对应交付物。

## 特性

- 微信 UA 服务端直抓，零浏览器依赖；HTTP 被风控时自动无头浏览器（Chrome/Edge）`--dump-dom` 兜底。
- **`content_noencode` 回退解析**：宣传/纯文本类文章 HTML 里没有现成 `#js_content`，正文以转义 JS 串存在——本工具自动反转义提取（刘润式长文与产品软文常见）。
- 图片 mmbiz 直链永久本地化到 `assets/`，规避 CDN 时效与防盗链。
- 按 `分类|公众号 / YYYY-MM / YYYYMMDD-标题.md` 自动归档，front matter 兼容 Obsidian/Typora。
- 根目录 `INDEX.md` 总索引；同 URL 重复导入自动跳过（去重）。
- 可选「研究笔记」注入归档文件，便于知识库沉淀。
- 批量模式篇间隔防风控；不绕过登录/付费墙。

## 安装

```bash
git clone https://github.com/AKAAKUNLEE/wechat-article-kb.git
cd wechat-article-kb
pip install -e .            # 得到 wxkb 命令
pip install -e ".[mcp]"     # 额外安装 mcp，得到 wxkb-mcp 命令
```

核心零硬依赖：未装 `requests` 时自动降级标准库 `urllib`。

## CLI 用法

```bash
# 归档单篇
wxkb archive "https://mp.weixin.qq.com/s/XXXX" --save-local "D:/微信归档" --category "科技资讯" --json

# 附加研究笔记
wxkb archive "https://mp.weixin.qq.com/s/XXXX" --save-local "D:/微信归档" --notes "本文要点：……"

# 批量（每行一个 URL，篇间隔 3 秒防风控）
wxkb batch --urls-file urls.txt --save-local "D:/微信归档" --interval 3

# 环境自检
wxkb doctor
```

## MCP 用法

在 MCP 客户端配置里注册（CodeBuddy 示例，`~/.codebuddy/mcp.json`）：

```json
{
  "mcpServers": {
    "wechat-article-kb": {
      "command": "python",
      "args": ["-m", "wechat_article_kb.server"]
    }
  }
}
```

暴露三个工具：

| 工具 | 参数 | 作用 |
|---|---|---|
| `archive_wechat_article` | `url, save_local, category?, notes?, title?` | 抓取并归档，返回结构化 JSON |
| `check_archived` | `url, save_local` | 查询链接是否已归档 |
| `doctor` | —— | 运行环境自检 |

## Skill 用法

把仓库根目录（含 `SKILL.md`）放入 `~/.codebuddy/skills/wechat-article-kb/`，或在 Agent 里用 `/wechat-article-kb <URL>` 触发。详见 `SKILL.md`。

## 输出结构

```
归档根/
├── INDEX.md                     # 总索引（归档日期|公众号|标题|分类|文件|原文）
└── 科技资讯/2026-11/
    ├── 20261124-标题.md          # front matter + 正文 + 可选研究笔记
    ├── 20261124-标题.html        # 原始 HTML 备份
    └── assets/img_01.jpg ...     # 本地化图片
```

## 约束与合规

- 仅抓取用户有权访问的公开文章，尊重版权，不用于二次分发。
- 无法枚举公众号历史文章列表（无登录态 key），仅处理显式 URL。
- 高频请求可能触发验证码，批量务必设置 `--interval`。

## License

MIT
