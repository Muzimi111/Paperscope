"""Supervisor 节点：任务拆解 + asyncio.gather 并发调度多路 Researcher 子图"""
import asyncio
import time
from langchain_core.messages import HumanMessage
from paperscope.llm import structured_invoke
from paperscope.models import Evidence
from paperscope.nodes.researcher import build_researcher_subgraph
from paperscope.state import PaperScopeState, ResearchPlan

_RESEARCHER_SUBGRAPH = build_researcher_subgraph()


async def supervisor_dispatch(state: PaperScopeState) -> dict:
    """拆解子课题并并发调度子图执行"""
    t0 = time.perf_counter()
    brief = state["research_brief"]

    # 1. 拆解子课题
    # planner = get_model().with_structured_output(ResearchPlan)
    plan_prompt = (
        f"请将以下《研究简报》拆解为 3 个互不重叠、侧重点不同的垂直调研子课题。\n"
        f"尽量合理分配数据源：理论/算法走 arxiv，开源项目活跃度走 github，工程实践/架构对比走 docs 或 web。\n\n"
        f"<研究简报>\n{brief}\n</研究简报>"
    )
    plan = await structured_invoke(ResearchPlan, [HumanMessage(content=plan_prompt)])
    print("🚀 [Supervisor] 拆解子课题如下，准备并发启动 Researcher：")
    for idx, st in enumerate(plan.sub_topics, 1):
        print(f"  {idx}. [{st.preferred_source.upper()}] {st.topic}")

    # 2. 使用 asyncio.gather 并发调用多个独立子图
    coros = [
        _RESEARCHER_SUBGRAPH.ainvoke(
            {"sub_topic": st, "search_queries": [], "collected_evidences": []}
        )
        for st in plan.sub_topics
    ]
    outcomes = await asyncio.gather(*coros, return_exceptions=True)

    # 3. 聚合、按 URL 去重、按可信度降序排列
    merged: list[Evidence] = []
    seen_urls: set[str] = set()
    for outcome in outcomes:
        if isinstance(outcome, Exception):
            print(f"  ❌ [Supervisor] 某个子图执行崩溃: {outcome}")
            continue
        for ev in outcome.get("collected_evidences", []):
            if ev.url not in seen_urls:
                seen_urls.add(ev.url)
                merged.append(ev)

    merged.sort(key=lambda x: x.reliability, reverse=True)
    elapsed = time.perf_counter() - t0
    print(f"⏱️ [Supervisor 完成] 并发耗时 {elapsed:.2f}s，共去重聚合 {len(merged)} 条高质量证据。\n")

    return {
        "sub_topics": plan.sub_topics,
        "evidences": merged,
    }