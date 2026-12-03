# 🔬 PaperScope —— 面向技术调研的垂直深度研究 Agent

**PaperScope** 是一个基于 **LangGraph** 与 **Pydantic v2** 构建的垂直领域深度研究多智能体系统。针对通用大模型与普通网页搜索在技术选型、论文调研中常见的“幻觉多、来源杂、缺少开源代码活跃度验证”等痛点，系统能够自动完成**需求澄清 → 子课题拆解 → 多源并发检索（arXiv / GitHub / 官方文档） → 结构化报告与可点击证据溯源表导出**。

## ✨ 在线演示与流式前端展示

系统内置基于 **Streamlit** 与 `graph.astream(..., stream_mode="updates")` 实现的实时流式前端，可动态展示研究简报生成、多智能体并发检索进度，并支持一键导出排版好的 Markdown 溯源报告：

[docs/assets/demo_ui.png]

> **当前已实现的核心能力（v0.1）**：
> - **Scoping 意图澄清与断点保持**：基于 LangGraph `Command` 与 `MemorySaver`，遇到宽泛需求时自动暂停追问，信息明确后浓缩为结构化 `ResearchBrief`。
> - **多智能体并行调度（Supervisor + Subgraph）**：通过 `asyncio.gather` 并发调度多个上下文隔离的 Researcher 子图，汇总后按 URL 去重并按来源基准可信度排序。
> - **M1 垂直检索路由与 SQLite 缓存**：确定性规则路由器（`router.py`）分流 arXiv 论文、GitHub 仓库活跃度（Star / Open Issues / 最近 Push 时间）与官方文档，结合 `sqlite3` 持久化缓存实现重复查询 0 毫秒命中。
> - **强类型输出与报告导出**：统一 `Evidence` 与 `ResearchReport` 数据契约，支持渲染带可点击原链接的 Markdown 报告及底部证据溯源表。

## 🏗️ 系统架构与 LangGraph 图设计

为了避免多个检索任务同时运行时互相污染上下文，系统采用**“父图（全局编排）+ 并行子图（局部检索）”**的两层状态机设计：

```mermaid
flowchart TD
    START((开始)) --> C[clarify_with_user<br/>Command 动态路由]
    C -->|需求模糊: goto=END| WAIT([暂停等待用户补充])
    C -->|需求明确: goto=brief| B[write_research_brief<br/>生成精炼研究简报]
    B --> SUP[supervisor_dispatch<br/>拆解 2-4 个垂直子课题]

    subgraph Parallel Subgraphs [asyncio.gather 并发调度子图]
        R1[Researcher 1: arXiv<br/>plan_queries -> vertical_search]
        R2[Researcher 2: GitHub<br/>plan_queries -> vertical_search]
        R3[Researcher 3: Docs/Web<br/>plan_queries -> vertical_search]
    end

    SUP --> R1 & R2 & R3
    R1 & R2 & R3 -->|URL 去重 + 可信度排序| W[write_report<br/>生成结构化 ResearchReport]
    W --> OUT([流式展示 & 导出 Markdown 报告])