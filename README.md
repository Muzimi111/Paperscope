# Paperscope
描述：一个基于LangGraph的“懂垂直数据源、带防幻觉质检、能记住用户偏好”的自动化技术调研 Agent

## 核心功能
1. 需求澄清与长期记忆注入（Scoping + Memory）
    - 自动读取 SQLite 里的用户画像（比如“5 人初创团队、偏好 Python/Rust 栈”）。
    - 遇到宽泛问题（如“帮我调研向量数据库”）会主动暂停追问；信息明确后浓缩成一份结构化的 ResearchBrief。
2. 垂直多源并行检索（路由 + 并发 + 缓存）
    - 确定性路由（router.py）：论文/算法类问题走 arXiv，开源维护/Star 趋势走 GitHub，报错/用法走 官方文档/Tavily。
    - 异步并发与缓存：主节点拆出 3–5 个子课题后，用 asyncio.gather 并发检索并写入本地 SQLite 缓存，统一打包成 Evidence 模型。
3. Hybrid RAG 局部精排（长文降噪）
    - 论文摘要或网页正文太长时，先切块再用 BM25 + 向量相似度 做混合重排，只把最相关的 Top-K 段落喂给写作节点，省 Token 且防“中间迷失”。
4. Citation Guard 引用核验闭环（防幻觉核心）
    - 报告写完后不直接输出，而是提取每条论断的引用，并发调用 LLM Judge 去比对 Evidence.snippet 原文。
    - 发现“无依据引用（unsupported）”时触发最多 1 次局部重写；重写后仍无法证实的论断，降级标上 ⚠️ 待人工核实 并放进 open_questions。
5. 结构化导出与流式前端
    - 每次运行产出 report.md、evidence.json、citations.json 三个标准文件，并在 Streamlit 前端通过 graph.astream 实时展示执行进度与证据核验表。