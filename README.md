# KYB Data API — FastAPI 数据服务 Demo

> 面向「AI 数据创业公司后端实习生」岗位准备的工程 Demo。
> 用 **FastAPI + SQLAlchemy + Pydantic v2 + pytest** 实现一个贴近真实业务的小服务：
> 企业身份核验（KYB, Know Your Business）数据 API —— 这也是很多面向 AI Agent 的数据公司的典型产品形态。

一句话定位：**把多来源、口径不一致的企业原始数据，清洗成一份带「来源 + 置信度」的可信数据，并通过结构化 API 提供给人和 Agent 使用。**

---

## 为什么做这个 Demo（对应岗位要求）

| 岗位要求 | 本 Demo 的对应实现 |
|---|---|
| 开发和维护数据 API 与后台服务 | `/v1/companies` 搜索、详情、`/enrich` 批量核验三组 REST 接口 |
| 对接数据库，写接口文档和测试 | SQLAlchemy ORM + SQLite；OpenAPI 自动生成；10 个 pytest 用例 |
| 掌握 Python，了解 HTTP 接口 / SQL / Git | 全 Python 实现；RESTful 设计；SQLAlchemy 查询；本仓库即 Git 工程 |
| 用过 FastAPI / Spring Boot 之一更好 | 主框架为 FastAPI |
| 给 AI Agent 用的数据 API | `/enrich` 批量接口：单次最多 100 个标识，部分失败不影响整批，返回结构化结果 |

---

## 技术栈与目录结构

```
fastapi-kyb-api/
├── app/
│   ├── main.py                  # 应用入口：中间件、异常处理、路由注册、OpenAPI 元信息
│   ├── config.py                # 环境变量配置（API key、DB URL、限流阈值）
│   ├── database.py              # 引擎 / Session / get_db 依赖 / init_db
│   ├── models.py                # ORM：company + company_source（字段级来源）
│   ├── schemas.py               # Pydantic v2 请求/响应模型（同时是接口文档）
│   ├── errors.py                # 统一错误码 + 异常处理器
│   ├── auth.py                  # API Key 鉴权 + 滑动窗口限流
│   ├── services/
│   │   └── company_service.py   # 业务逻辑：实体解析、置信度聚合、字段口径统一
│   └── routers/
│       ├── companies.py         # 企业数据接口
│       └── health.py            # 健康检查
├── tests/
│   ├── conftest.py              # 内存 SQLite + 依赖注入覆写
│   └── test_companies.py        # 10 个接口测试
├── seed.py                      # 演示数据
├── requirements.txt
└── README.md
```

**分层思路**：`routers（HTTP）→ services（业务逻辑）→ models/database（数据）`。
路由层只做参数校验和响应组装，业务规则集中在 service 层，未来换框架或接入新数据源都不用改接口。

---

## 架构与请求链路

```mermaid
flowchart LR
    C[客户端 / AI Agent] --> K[API Key 鉴权<br/>+ 滑动窗口限流]
    K --> R[routers<br/>参数校验 / 响应组装]
    R --> S[services/company_service<br/>实体解析 + 多源聚合]
    S --> DB[(SQLite<br/>company + company_source)]
    S --> CONF[字段级置信度<br/>加权平均 × 一致率]
    CONF --> R
    R --> O[统一响应<br/>code + request_id]

    style C fill:#e8f0fe,stroke:#4285f4
    style S fill:#e6f4ea,stroke:#34a853
    style DB fill:#fef7e0,stroke:#f9ab00
    style O fill:#fce8e6,stroke:#ea4335
```

一次核验请求的数据流：`鉴权 → 限流 → 参数校验 → 注册号精确匹配 / 名称归一化模糊匹配 → 读取多源记录 → 字段级置信度聚合 → 结构化响应`。
任一环节失败都走统一异常处理器，返回稳定的 `code` + `request_id`，Agent 可据此分支。

---

## 快速启动

```bash
# 1. 安装依赖
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. 填充演示数据
python seed.py

# 3. 启动服务
uvicorn app.main:app --reload

# 4. 打开接口文档
# Swagger UI: http://127.0.0.1:8000/docs
# ReDoc:      http://127.0.0.1:8000/redoc
```

调用示例（默认 API key 为 `demo-key`，可在环境变量 `API_KEYS` 中修改）：

```bash
curl -H "X-API-Key: demo-key" \
  "http://127.0.0.1:8000/v1/companies?q=TEST-001"
```

```bash
# 供 AI Agent 批量核验（一次最多 100 个）
curl -X POST -H "X-API-Key: demo-key" -H "Content-Type: application/json" \
  -d '{"identifiers":["TEST-001","NOT-EXIST"]}' \
  "http://127.0.0.1:8000/v1/companies/enrich"
```

---

## 接口一览

| 方法 | 路径 | 说明 | 鉴权 |
|---|---|---|---|
| GET | `/health` | 健康检查 | 否 |
| GET | `/v1/companies?q=&page=&page_size=` | 企业搜索（注册号精确 / 名称模糊） | 是 |
| GET | `/v1/companies/{id}` | 企业详情，含逐字段来源与置信度 | 是 |
| POST | `/v1/companies/enrich` | 批量核验（Agent 工具调用） | 是 |

**统一响应约定**

- 成功：业务 JSON，分页接口返回 `{total, page, page_size, items}`。
- 失败：`{"code": "UNAUTHORIZED", "message": "...", "request_id": "..."}`，
  `code` 为稳定的机器可读错误码，调用方（含 Agent）按 `code` 分支，不解析文案。
- 每个响应带 `X-Request-ID`，便于跨服务追踪。

字段级 provenance 示例（详情接口）：

```json
{
  "name": "深圳测试科技有限公司",
  "sources": [
    {"source_name": "registry", "field_name": "status",
     "field_value": "active", "confidence": 1.0, "fetched_at": "..."}
  ]
}
```

---

## 运行效果（真实输出，非示意图）

启动后访问 `http://127.0.0.1:8000/docs` 可见自动生成的 Swagger 文档。批量核验接口调用示例：

```bash
$ curl -X POST -H "X-API-Key: demo-key" -H "Content-Type: application/json" \
    -d '{"identifiers":["91440300MA5EXAMPLE1","NOT-EXIST"]}' \
    http://127.0.0.1:8000/v1/companies/enrich
```

```json
{
  "requested": 2,
  "matched": 1,
  "results": [
    {
      "identifier": "91440300MA5EXAMPLE1",
      "found": true,
      "company": {
        "name": "深圳前海星辰科技有限公司",
        "status": "active", "risk_level": "low",
        "sources": [
          {"source_name": "registry", "field_name": "status",
           "field_value": "active", "confidence": 1.0, "fetched_at": "..."},
          {"source_name": "tax_office", "field_name": "status",
           "field_value": "active", "confidence": 0.95, "fetched_at": "..."}
        ]
      },
      "error": null
    },
    {"identifier": "NOT-EXIST", "found": false, "company": null, "error": null}
  ]
}
```

**注意**：单条未命中用 `found=false` 表达（是正常业务结果，不是错误），不影响整批返回 200——这是给 Agent 用的关键设计（Agent 按 `found` 分支），而不是一条查不到就整批 500。`matched` 字段直接给出命中数，调用方无需自己遍历统计。

鉴权失败返回统一结构：

```json
{"code": "UNAUTHORIZED", "message": "Missing or invalid API key", "request_id": "..."}
```

---

## 测试

```bash
pytest -q
```

覆盖 10 个场景：健康检查、鉴权失败、搜索命中、分页、详情含来源、404、
参数校验错误结构、批量部分命中、批量空输入拒绝、OpenAPI 文档可访问。
测试使用内存 SQLite 并通过 `app.dependency_overrides` 覆写 `get_db`，不污染开发库。

---

## 设计要点（面试可讲）

1. **多源数据不覆盖，只聚合**。KYB 场景里工商、税务、制裁名单常常口径冲突。
   本 Demo 保留每条来源记录 + 置信度，聚合得分 = 加权平均 × 一致率，
   而不是简单 `UPDATE` 覆盖。这与我做科研数据时「口径校验 + 异常识别」的思路一致。
2. **实体解析**。注册号精确匹配优先；名称经 NFKC + 去标点 + 小写归一化后模糊匹配，
   这是低成本的 blocking 策略；真实高并发场景可再加向量召回 / 相似度模型。
3. **给 Agent 的接口设计**。`enrich` 批量接口单条失败仅标记 `error`，不整批 500；
   响应模型显式声明，OpenAPI 文档即契约；错误码稳定，Agent 可据此决定重试或转人工。
4. **安全与稳定性**。API Key 鉴权 + 滑动窗口限流（生产环境换 Redis 以支持多 worker）；
   统一异常处理保证任何错误都返回同一结构；`request_id` 贯穿全链路。
5. **可测试性**。业务逻辑与 HTTP 解耦，依赖注入让测试可用内存库，无需外部服务。

---

## 已知简化（诚实说明，面试加分）

- 限流为进程内内存实现，多实例部署时需换 Redis。
- 置信度权重为演示值，真实系统应由数据质量团队标定并做 A/B 校验。
- 未接入真实上游数据源与异步任务队列（生产环境 KYB 核验通常是异步 case + 轮询）。
- 用户认证用静态 API Key，正式产品应使用签名密钥 / OAuth 并做租户隔离。
