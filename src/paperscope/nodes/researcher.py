"""Researcher 子图：将子课题转为精准检索词，并调用 M1 垂直检索工具收集 Evidence"""
import asyncio
from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field
from paperscope.llm import structured_invoke
from paperscope.models import Evidence
from paperscope.state import ResearcherState
from paperscope.tools.router import vertical_search


class QueryList(BaseModel):
    queries: list[str] = Field(
        min_length=1,
        max_length=2,
        description="1~2 个精准检索词。注意：如果目标是 arxiv 或 github，请务必使用简短准确的英文关键词！",
    )


async def plan_queries(state: ResearcherState) -> dict:
    """节点 1：根据子课题与目标数据源，生成高召回率检索词"""
    sub = state["sub_topic"]
    #model = get_model().with_structured_output(QueryList)
    prompt = (
        f"你要针对子课题『{sub.topic}』在数据源 [{sub.preferred_source}] 上执行检索。\n"
        f"请生成 1~2 个简短、精准的检索关键词：\n"
        f"- 若目标源为 arxiv 或 github，必须输出 2~4 个英文核心词（例如 'GraphRAG community detection' 或 'qdrant vector database'）；\n"
        f"- 若目标源为 docs 或 web，可输出英文或精准中文关键词。"
    )
    res = await structured_invoke(QueryList, [HumanMessage(content=prompt)])
    return {"search_queries": res.queries}


async def execute_search(state: ResearcherState) -> dict:
    """节点 2：并发调用 M1 vertical_search，汇总去重 Evidence"""
    sub = state["sub_topic"]
    queries = state["search_queries"]

    tasks = [
        vertical_search(query=q, source_override=sub.preferred_source, max_results=3)
        for q in queries
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    collected: list[Evidence] = []
    seen_urls: set[str] = set()

    for q, res in zip(queries, results):
        if isinstance(res, Exception):
            print(f"  ⚠️ [Researcher:{sub.preferred_source}] 检索 '{q}' 异常: {res}")
            continue
        source_used, ev_list, err = res
        if err:
            print(f"  ⚠️ [Researcher:{source_used}] '{q}' 返回提示: {err}")
        for ev in ev_list:
            if ev.url not in seen_urls:
                seen_urls.add(ev.url)
                collected.append(ev)

    print(f"  ✅ [Researcher:{sub.preferred_source}] 子课题完成，检索词 {queries} -> 收获 {len(collected)} 条证据")
    return {"collected_evidences": collected}


def build_researcher_subgraph():
    builder = StateGraph(ResearcherState)
    builder.add_node("plan_queries", plan_queries)
    builder.add_node("execute_search", execute_search)
    builder.add_edge(START, "plan_queries")
    builder.add_edge("plan_queries", "execute_search")
    builder.add_edge("execute_search", END)
    return builder.compile()