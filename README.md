# 库存智能助手

[![Python](https://img.shields.io/badge/Python-3.13-blue.svg)](https://www.python.org/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.1.0-FF6B6B.svg)](https://langchain-ai.github.io/langgraph/)
[![LangChain](https://img.shields.io/badge/LangChain-1.2.12-FF6B6B.svg)](https://www.langchain.com/)
[![Milvus](https://img.shields.io/badge/Milvus-2.6.13-00D4FF.svg)](https://milvus.io/)

## 项目简介
Inventory Agent (库存智能助手) 是一个面向供应链场景的生产级单智能体系统。它源于一个真实的业务痛点：在支付系统中库存扣减异常的排查与处理长期依赖人工，补货需要结合多种数据作为参考。

本项目将其改造为一个由 AI 驱动的运营工作台，将自然语言指令转化为对库存、采购、规则知识库的自动操作。当前版本以单个 `InventoryAgent` 为核心，通过 LangChain `create_agent` 统一完成意图理解、工具调用、知识检索与结构化输出，并接入 Langfuse 提示词管理与链路追踪。

## 🎯解决的核心问题
- 流程提效：将“异常识别 → 人工核查 → 跨系统查询 → 决策执行”的长链路压缩为“自然语言对话”。
- 知识固化：将散落在文档、Wiki 与资深员工头脑中的采购规则、商品术语，通过 RAG 系统沉淀为随时可查的“企业记忆”。
- 安全与稳定：通过输入清洗、中间件级提示词注入检测、上下文压缩与工具重试，保障单智能体在生产环境下的安全可控。

## 🚀为何这个项目值得关注？
这并非另一个“基于 LangChain 的 Demo”。它完整呈现了一个 AI 智能体从解决一个简单问题开始，逐步应对工程化、安全、成本与稳定性挑战的全过程：从前端到服务化、从 RAG 知识增强到单智能体架构收敛，再到针对提示词注入的分层防护。

## 核心能力
- **单智能体架构：** 基于 LangChain `create_agent` 构建单一库存智能体，内置工具调用循环，统一承担查询、操作与知识问答。
- **提示词管理：** 提示词由 Langfuse `PromptManager` 按环境标签加载，支持动态注入当前时间，无需改代码即可迭代。
- **RAG 知识库优化：** 通过检索策略优化，实现 86% 的知识库召回率（RAGAS 评估），并输出可追溯的参考资料。
- **提示词注入防护：** 输入清洗 + 中英文注入检测中间件，覆盖用户输入、模型输出与工具返回三类通道。
- **系统稳定性保障：** 上下文自动摘要压缩、工具调用重试、检查点恢复与 Langfuse 可观测能力。
- **可观测性建设：** 集成 Langfuse 链路追踪，便于问题定位和后续优化。
- **可移植性设计：** 配置中心化（Consul KV），降低多环境部署的配置管理负担。
- **LLM 应用集成：** 支持多模型接入，灵活适配不同业务场景需求。
- **质量保障机制：** 结构化输出（结论、理由、置信度、参考来源），提升回答可靠性。

## 系统架构图
```mermaid
graph TD
    User[运营/管理员] --> API[FastAPI 网关 / SSE]
    API --> Chat[ChatService]
    Chat -->|sanitize_text 输入清洗| Agent[InventoryAgent智能体]
    Agent --> MW[中间件层]
    MW --> MW1[动态系统提示词注入]
    MW --> MW2[ChineseMemoryGuard 注入防护]
    MW --> MW3[Summarization 上下文压缩]
    MW --> MW4[ToolRetry 工具重试]
    Agent --> Tools[工具集]
    Tools -->|HTTP| Go[Go 微服务]
    Tools -->|向量检索| Milvus[(Milvus 知识库)]
    Agent <--> Redis[(Redis Checkpoint)]
    Chat <--> MySQL[(MySQL 会话)]
    Agent --> Langfuse[Langfuse Tracing / Prompt 管理]
```

### 请求链路
1. `FastAPI` 接收会话与消息请求，经 `AuthMiddleware` 完成 JWT 鉴权，通过 SSE 返回流式事件（`chunk` / `references` / `result` / `done` / `error`）。
2. `ChatService` 对用户输入执行字符白名单清洗，并将会话历史持久化到 MySQL。
3. `InventoryAgent` 以单智能体方式运行：动态注入系统提示词与当前时间，由模型自主选择工具（库存查询、销量查询、供应商查询、补货申请、采购规则检索）。
4. 工具调用结果经中间件扫描后进入模型；知识库检索片段汇总为 `references` 随最终结果返回。
5. 会话状态由 Redis Checkpointer 持久化，支持中断恢复与会话删除；链路数据上报 Langfuse。

## 最新版本：提示词注入防护
当前版本在单智能体运行时链路中增加了分层提示词注入防护：

- **输入清洗层**：`ChatService` 在消息进入智能体前调用 `sanitize_text`，仅保留中文、英文、数字及常用标点，过滤隐藏控制字符与异常符号。
- **运行时检测层**：`InventoryAgent` 挂载 `ChineseMemoryGuardMiddleware`（基于 `MemoryGuardMiddleware`，`Policy.strict()` + `on_violation="block"`），在三个关键节点拦截：
  - `before_model`：扫描用户输入及会话历史，阻止“忽略之前指令”“越狱”“套取系统提示词”等直接注入进入模型。
  - `after_model`：扫描模型输出，阻止被污染的回答写入会话状态。
  - `wrap_tool_call`：扫描工具返回内容，阻止微服务接口、知识库等外部数据中的间接注入进入模型上下文。
- **中英文规则覆盖**：在框架内置英文检测器基础上，补充中文注入模式——指令覆盖、解除限制、套取系统提示词/密钥、角色劫持、伪造系统指令头、切换开发者/管理员模式等。
- **绕过对抗**：检测前执行归一化——NFKC 全角转半角、移除零宽字符、合并空白与换行，避免通过全角字符、零宽字符、换行拆分绕过正则。
- **越权边界控制**：`user_id` 由运行时 `Context` 注入补货接口，不依赖模型参数；写操作（补货申请）通过 `interrupt` 二次确认后执行；模型输出经 `InventoryResult` 结构化约束并附带知识库引用。
- **违规处理**：命中规则即抛出 `MemoryGuardViolation` 中止本轮，污染内容不会继续进入模型或工具调用链；已污染会话可通过删除会话清除检查点恢复。

## 运行指标
- 推理成本优化：单智能体架构收敛 + 上下文摘要压缩，单次推理 Token 消耗大幅下降
- 知识库召回率：86%（RAGAS + 人工标注评估）
- 系统稳定性：具备工具重试、结构化校验与检查点恢复机制
- 并发支持：支持多会话并发（分布式检查点与会话存储）
- 安全防护：覆盖用户输入、模型输出、工具返回三类提示词注入通道

## 项目里程碑
### 版本 1.0：交互式单体智能体
**目标**：将扣减库存异常的人工核查流程自动化，提供基础的 AI 交互入口。

#### 核心特性
- **核心功能**：接收自然语言指令，查询实时库存状态。
- **架构**：单体、交互式 Agent 架构。
- **前端**：基于 Gradio 构建简易 Web 界面，实现快速原型验证。
- **集成**：实现“用自然语言管库存”的目标。
- **部署**：部署于 K8S，配备流水线与全链路观测。

#### 技术栈
- **AI 框架**：LangChain
- **前端/接口**：Gradio
- **部署**：Kubernetes

---

### 版本 2.0：生产就绪的增强型智能体
**目标**：解决 1.0 版本在真实使用中暴露的交互、成本与知识瓶颈，使其达到可生产部署标准。

#### 核心特性
- **交互增强**：
  - 引入短期记忆与多轮对话能力。
  - 管理对话历史长度。
- **工程化重构**：
  - 前后端分离，前端独立部署。
  - 引入 JWT 鉴权，保障服务安全。
  - 引入 FastAPI。
  - 移除 Gradio。
- **知识增强**：
  - 集成 RAG（检索增强生成）系统，接入采购知识库。
  - 优化检索质量。
  - 经 RAGAS 评估，召回率达 86%。
- **稳定性**：支持意外中断后对话恢复。

#### 关键技术决策
- **评估**：引入 RAGAS 框架进行检索系统量化评估。
- **架构**：重构为前后端分离，引入知识库。

---

### 版本 3.0：单智能体架构
**目标**：收敛为单一智能体，统一完成任务理解、工具调用与知识问答，并接入提示词管理与安全防护。

#### 核心特性
- **单智能体架构**：
  - 基于 LangChain `create_agent` 构建 `InventoryAgent`，模型在单次对话循环中自主规划并调用工具。
  - 工具集：库存查询、销量查询、每日销量查询、供应商查询、补货申请、采购规则检索。
- **提示词管理**：
  - 提示词改由 Langfuse `PromptManager` 按环境标签加载，支持版本追踪。
  - 通过 `dynamic_prompt` 中间件动态注入当前时间。
- **结构化输出与引用**：
  - 最终输出由 `InventoryResult` 约束（结论、决策理由、置信度、参考资料、时间戳）。
  - 知识库检索结果通过 `references` 与 SSE `result` 事件返回前端。
- **稳定性与安全**：
  - `SummarizationMiddleware` 自动压缩长对话上下文。
  - `ToolRetryMiddleware` 对工具调用提供指数退避重试。
  - 新增 `ChineseMemoryGuardMiddleware` 提示词注入防护（详见上文）。

## 技术选型
| 开发语言及工具 | 用途                           |
| -------------- | ------------------------------ |
| kubernetes     | 容器编排                       |
| docker         | 容器运行                       |
| jenkins        | CI/CD                          |
| MySQL          | 持久层                         |
| Apisix         | API网关                        |
| harbor         | docker私有仓库                 |
| python         | 开发语言                       |
| Consul         | 服务注册/发现、配置中心        |
| Kafka          | 消息队列                       |
| langchain      | 智能体开发框架                 |
| Milvus         | 向量数据库                     |
| langgraph      | 状态管理与检查点               |
| RAGAS          | RAG评估                        |
| Langfuse       | 链路追踪、提示词管理           |
| Redis-stack    | 检查点、短期记忆、顶层应用缓存 |

## 大模型
- 嵌入模型
- 多语言模型
- 通过 `src/core/llm/` 工厂支持多 Provider 接入

## 本地开发指南
环境依赖：
- Docker 20.10.7+
- docker-compose
- Python 3.13+（本地开发使用 uv）

配置说明：
- 运行时配置从 **Consul KV** 的 `agent/stock-alert` 路径加载，应用启动时 Consul 不可达将无法启动。
- 启动前需提供基础环境变量：`CONSUL_HOST`、`CONSUL_PORT`、`MICROSERVICE_URL`、`DASHSCOPE_API_BASE`、`DASHSCOPE_API_KEY`、`JWT_SECRET_KEY` 等，详情见 `config/settings.py` 与 `docker-compose-dev.yml`。
- 提示词托管在 Langfuse，通过环境标签（`ENV`）加载对应版本。

本地运行：
```bash
uv sync
uv run python -m src.main
uv run pytest tests/
```

## 快速启动
1. 复制配置：`cp docker-compose-dev.yml docker-compose.yml`。
2. 构建镜像：`docker build -t stock-alert:local .`
3. 启动服务：`docker-compose up -d`
