# GitLab MR 爬虫 — 简明使用说明

简洁说明如何使用本脚本抓取 GitLab Merge Requests（含 comments/discussions）。

先决条件
- Python 3.8+
- 安装依赖：

```bash
pip install python-gitlab
```

快速使用（推荐：通过环境变量传 token）

1) 使用环境变量：

```bash
export GITLAB_PRIVATE_TOKEN="<your-token>"
export GITLAB_PROJECT_ID="owner/name"   # 可选，或在命令行传入
python crawler.py
```

2) 直接在命令行传 project id：

```bash
export GITLAB_PRIVATE_TOKEN="<your-token>"
python crawler.py --project-id owner/name
```

输出
- 默认输出目录为 `mr_data/`（脚本中为 `output_dir`），每个 MR 保存为 `mr_{iid}.json`。
- 输出 JSON 包含 MR 基本信息、`changes`（变更文件）、以及默认包含的 `comments` 与 `discussions` 字段。

安全提示
- 切勿把私有 token 提交到仓库。请使用环境变量 `GITLAB_PRIVATE_TOKEN` 或 CI 的 Secret 管理。脚本源码中不应保留明文 token。

可选配置
- 仓库根目录已有 `config.yml`（示例），可以手动编辑后按需使用。当前脚本优先级：命令行参数 > 环境变量；如果需要我可以把脚本改为也读取 `config.yml`。

示例：只抓指定项目的 MR 并包含评论

```bash
export GITLAB_PRIVATE_TOKEN="<your-token>"
python crawler.py --project-id chou-zy23/llm_evaluation
```
