# 面向岗位搜集任务的agent

一个 LLM 驱动的 Agentic AI 求职助手，用于自动收集 AI Engineer 校招 / 实习岗位，提取技术栈与核心要求，并输出标准化 `JSON` / `CSV`。项目同时提供命令行、FastAPI 后端和 React 前端，整体采用前后端分离架构。

## 核心能力

- Agent 会把「找到 N 个岗位」拆成规划 Query、调用搜索工具、LLM 语义筛选、技术栈抽取、去重、持久化。
- 搜索工具只调用 Bing / Tavily / SerpApi 这类官方搜索 API，不使用 Scrapy、Playwright、Selenium、BeautifulSoup，也不做 HTML DOM 爬取。
- 支持随机选择多个常规求职平台，也支持为 BOSS、智联、猎聘等平台指定配额。
- 支持历史去重，重复岗位 URL 不会反复写入 `output/jobs.json` 和 `output/jobs.csv`。
- Web 页面支持创建任务、查看进度日志、查看本次结果、历史结果浏览、CSV 下载和失败重试。

## 整体架构图

```mermaid
flowchart TB
  user["用户"] --> reactApp["React 前端 web"]
  reactApp -->|"HTTP /api"| fastApi["FastAPI 后端 api.py"]
  cli["CLI main.py"] --> service["JobRunService service.py"]
  fastApi --> runStore["RunStore 后台任务队列"]
  runStore --> service
  service --> agent["JobSearchAgent agent.py"]
  agent --> llm["LLM Client"]
  agent --> searchTools["Search Tools"]
  searchTools --> searchApis["Bing / Tavily / SerpApi"]
  agent --> outputFiles["output/jobs.json 和 jobs.csv"]
  fastApi --> outputFiles
```

职责边界：

- `web/`：只负责交互界面、路由、任务状态轮询、结果展示和 CSV 下载入口。
- `src/job_agent/api.py`：只负责 HTTP API、参数校验和响应。
- `src/job_agent/run_store.py`：只负责后台任务状态、日志和任务结果缓存。
- `src/job_agent/service.py`：统一封装采集任务，CLI 和 FastAPI 共用同一套逻辑。
- `src/job_agent/agent.py`：只负责 Agent 规划、搜索、LLM 抽取、去重和结果组织。
- `src/job_agent/output.py`：只负责历史读取、去重身份读取和 JSON / CSV 写入。

## 数据流图

```mermaid
flowchart LR
  form["任务表单"] --> request["JobRunRequest"]
  request --> api["POST /api/jobs/runs"]
  api --> queue["RunStore.submit"]
  queue --> worker["后台线程"]
  worker --> planner["LLM Planner 生成 Query"]
  planner --> search["搜索 API 返回候选结果"]
  search --> extractor["LLM Extractor 筛选并结构化"]
  extractor --> dedupe["历史 URL 和岗位 key 去重"]
  dedupe --> persist["写入 JSON / CSV"]
  persist --> history["历史 rounds"]
  worker --> status["任务状态和日志"]
  status --> ui["前端轮询展示"]
  history --> ui
```

## 任务时序图

```mermaid
sequenceDiagram
  participant User as 用户
  participant Web as React前端
  participant API as FastAPI
  participant Store as RunStore
  participant Service as Service层
  participant Agent as JobSearchAgent
  participant LLM as LLM
  participant Search as 搜索API
  participant Output as 输出文件

  User->>Web: 填写平台数量和岗位目标
  Web->>API: POST /api/jobs/runs
  API->>Store: 创建 run_id 并提交后台任务
  API-->>Web: 返回 run_id
  Web->>API: GET /api/jobs/runs/{run_id}
  Store->>Service: 后台执行采集任务
  Service->>Agent: 构造 Agent 和平台配额
  Agent->>LLM: 规划搜索 Query
  Agent->>Search: 调用官方搜索 API
  Search-->>Agent: 返回候选岗位摘要
  Agent->>LLM: 判断方向并抽取字段
  Agent->>Output: 去重后写入 jobs.json / jobs.csv
  Store-->>API: 更新状态、日志和结果数量
  API-->>Web: 返回 running / succeeded / failed
  Web->>API: GET /api/jobs/runs/{run_id}/jobs
  API-->>Web: 返回本次岗位结果
```

## 目录结构

```text
inspire-aitest/
  main.py                         # CLI 入口
  pyproject.toml                  # Python 项目依赖
  README.md
  .env.example
  src/job_agent/
    agent.py                      # Agent 规划、搜索、抽取、去重
    api.py                        # FastAPI HTTP API
    cli.py                        # CLI 参数解析
    config.py                     # 环境变量配置
    llm.py                        # OpenAI-compatible LLM client
    models.py                     # JobPosting / SearchResult
    output.py                     # JSON / CSV / 历史去重
    platforms.py                  # 平台目录和随机平台池
    run_store.py                  # 后台任务状态管理
    service.py                    # CLI 和 API 共用服务层
    tools.py                      # Bing / Tavily / SerpApi 搜索工具
  web/
    src/api/client.ts             # 前端 API client
    src/routes/NewRunPage.tsx     # 创建任务
    src/routes/RunDetailPage.tsx  # 任务状态和结果
    src/routes/HistoryPage.tsx    # 历史 rounds
    src/components/JobCard.tsx
    src/components/LogPanel.tsx
    src/styles.css
```

## 环境配置

```bash
cd inspire-aitest
copy .env.example .env
```

`.env` 至少需要配置一个 LLM Key 和一个搜索后端 Key：

```dotenv
OPENAI_API_KEY=你的 LLM API Key
OPENAI_BASE_URL=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini

SEARCH_BACKENDS=bing,tavily,serpapi
BING_SEARCH_API_KEY=你的 Bing Search Key
# 或 TAVILY_API_KEY=你的 Tavily Key
# 或 SERPAPI_API_KEY=你的 SerpApi Key
```

## 仅命令行运行

安装后端依赖：

```bash
python -m pip install -e . --no-build-isolation
```

随机挑选多个常规求职平台检索：

```bash
python main.py --multi 3 --jobs-per-site 5 --target-count 50
```

指定平台配额：

```bash
python main.py --multi boss=20,zhilian=20,liepin=10
```

支持的平台别名：

```text
boss, zhipin, zhilian, zhaopin, liepin, lagou, shixiseng,
yingjiesheng, 51job, qiancheng, nowcoder, maimai,
bytedance, alibaba, tencent, meituan, jd, baidu, huawei
```

## 仅后端运行

后端可以独立运行，不依赖 React 前端。启动后可以打开 `http://127.0.0.1:8000/docs` 调试 API。

```bash
cd inspire-aitest
python -m pip install -e . --no-build-isolation
uvicorn job_agent.api:app --reload --host 127.0.0.1 --port 8000
```

主要 API：

```text
GET  /api/health
GET  /api/platforms
POST /api/jobs/runs
GET  /api/jobs/runs
GET  /api/jobs/runs/{run_id}
GET  /api/jobs/runs/{run_id}/jobs
GET  /api/jobs/history
GET  /api/jobs/export/csv
```

随机平台任务请求体：

```json
{
  "target_count": 50,
  "multi_count": 3,
  "jobs_per_site": 5,
  "platform_quotas": null
}
```

指定平台任务请求体：

```json
{
  "target_count": 15,
  "multi_count": null,
  "jobs_per_site": 5,
  "platform_quotas": {
    "boss": 5,
    "zhilian": 5,
    "liepin": 5
  }
}
```

## 前后端一起运行

终端 1：启动 FastAPI。

```bash
cd inspire-aitest
uvicorn job_agent.api:app --reload --host 127.0.0.1 --port 8000
```

终端 2：启动 React。

```bash
cd inspire-aitest/web
npm install --registry=https://registry.npmjs.org --no-audit --no-fund
npm run dev
```

前端访问 Vite 显示的地址，通常是：

```text
http://localhost:5173
```

开发时 Vite 会把 `/api` 代理到 `http://127.0.0.1:8000`，前端不直接读取 Python 文件，也不直接读写 `output/`。

前端路由：

```text
/              创建采集任务
/runs/:runId   查看任务状态、日志、本次结果和重试入口
/history       查看 output/jobs.json 历史 rounds
```

## 输出格式

运行结束后生成：

```text
output/jobs.json
output/jobs.csv
```

`jobs.json` 按 round 追加：

```json
{
  "rounds": [
    {
      "round": 1,
      "timestamp": "2026-03-18 15:12:29",
      "jobs": []
    }
  ]
}
```

`jobs.csv` 字段顺序：

```text
title,company,location,salary,benefits,tech_tags,requirements,source,job_url
```

每条岗位字段：

```text
title, company, location, salary, benefits, tech_tags, requirements, source, job_url
```

## 前端依赖排错

前端依赖固定到 Vite 5，避免 Vite 8 / rolldown 在 Windows 下的 optional native binding 问题：

```json
{
  "vite": "^5.4.11",
  "@vitejs/plugin-react": "^4.3.4",
  "typescript": "^5.7.2"
}
```

如果遇到 `@rollup/rollup-win32-x64-msvc`、`esbuild.exe` 或 `.node is not a valid Win32 application`，说明 `node_modules` 中的原生依赖损坏，清理后用 npm 官方源重装：

```bash
cd inspire-aitest/web
Remove-Item -Recurse -Force node_modules
if (Test-Path package-lock.json) { Remove-Item -Force package-lock.json }
npm install --registry=https://registry.npmjs.org --no-audit --no-fund
npm run build
npm run dev
```

## 设计取舍

- 使用 FastAPI 而不是把采集逻辑塞进前端，保证 LLM Key 和搜索 Key 只在后端使用。
- 使用后台线程而不是 Celery / Redis，因为当前是本地运行的 homework 项目，内存任务状态足够清晰。
- CLI 和 Web API 共用 `service.py`，避免命令行能跑、Web 不能跑的逻辑分叉。
- 搜索只走官方搜索 API，不做网页抓取和反爬适配，符合题目要求的 LLM + Tool Agent 方向。

## 相关问题回答

- 如何判断 AI Engineer：`EXTRACTOR_SYSTEM_PROMPT` 限定 AI / ML / LLM / NLP / CV / 推荐 / 算法方向，并拒绝普通后端、前端岗位。
- 如何补足目标数量：随机平台模式会按 `multi_count` 和 `jobs_per_site` 多轮运行，直到达到 `target_count` 或超过最大迭代次数。
- 如何防止无限循环：通过 `MAX_ITERATIONS`、`used_queries`、连续空结果停止和历史 URL 去重控制。
- 工具失败如何 fallback：单个搜索 backend 抛错后加入 `failed_backends`，后续自动跳过并使用其他 backend。
- 如何扩展岗位类型：修改 Planner 的关键词池和 Extractor 的语义筛选条件即可，例如扩展到数据科学、后端、产品算法等方向。
