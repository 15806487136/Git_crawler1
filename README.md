# GitLab MR 爬虫 — 使用说明

依赖
- python-gitlab

用途
- 抓取指定 GitLab 项目的已合并 Merge Requests，并把每个 MR 保存为 JSON 文件，包含变更（changes）和评论（comments、discussions）。

使用方法
1. 在脚本中设置 token：打开 `crawler.py`，在文件顶部找到 `private_token = '***Your token here***'` 并替换为你的私有 token。
2. 运行脚本并指定项目：

```bash
python crawler.py --project-id owner/name
```

或通过环境变量指定项目：

```bash
export GITLAB_PROJECT_ID="owner/name"
python crawler.py
```

输出
- 输出目录（脚本内配置）：`mr_data/`。
- 每个 MR 保存为 `mr_{iid}.json`，包含字段：id, iid, title, description, state, created_at, merged_at, web_url, changes_count, changes, diff_refs, author, comments, discussions。

说明
- 脚本当前默认会抓取并写入 `comments` 与 `discussions`。
- 脚本不会在运行时自动读取其它配置文件（如 `config.yml`）。

注意
- 当前脚本在源码中包含 token，请勿将含 token 的脚本提交到公开仓库。
- 建议将 `mr_data/` 加入 `.gitignore`，避免把抓取数据推送到远程。

