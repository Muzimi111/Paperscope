"""PaperScope 主图装配与命令行端到端测试入口"""
import asyncio
import sys
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from paperscope.nodes.scoping import clarify_with_user, write_research_brief
from paperscope.nodes.supervisor import supervisor_dispatch
from paperscope.nodes.writer import write_report
from paperscope.state import PaperScopeState


def build_paperscope_graph():
    workflow = StateGraph(PaperScopeState)

    workflow.add_node("clarify_with_user", clarify_with_user)
    workflow.add_node("write_research_brief", write_research_brief)
    workflow.add_node("supervisor_dispatch", supervisor_dispatch)
    workflow.add_node("write_report", write_report)

    workflow.add_edge(START, "clarify_with_user")
    workflow.add_edge("write_research_brief", "supervisor_dispatch")
    workflow.add_edge("supervisor_dispatch", "write_report")
    workflow.add_edge("write_report", END)

    return workflow.compile(checkpointer=MemorySaver())


async def run_cli(query: str) -> None:
    app = build_paperscope_graph()
    config = {"configurable": {"thread_id": "cli-demo-1"}}

    initial_state: PaperScopeState = {
        "messages": [HumanMessage(content=query)],
        "user_preferences": "",
        "research_brief": "",
        "sub_topics": [],
        "evidences": [],
        "ranked_evidences": [],
        "draft_report": None,
        "citation_verdicts": [],
        "rewrite_count": 0,
    }

    final_state = await app.ainvoke(initial_state, config=config)
    report = final_state.get("draft_report")

    if not report:
        # 说明停在了 clarify_with_user 追问阶段
        print(f"\n🤖 Agent 追问: {final_state['messages'][-1].content}")
        return

    print(f"\n==================== {report.title} ====================")
    print(f"\n【TL;DR】{report.tldr}\n")
    for sec in report.sections:
        print(f"## {sec.heading}")
        for claim in sec.claims:
            print(f"- {claim.text}  (引用: {claim.cited_evidence_ids})")
        print()

    if report.open_questions:
        print("## 尚未证实 / 待补充问题 (Open Questions)")
        for oq in report.open_questions:
            print(f"- ❓ {oq}")

    print(f"\n📚 本次共引用底层证据池条目数: {len(final_state['evidences'])}")


if __name__ == "__main__":
    user_q = (
        sys.argv[1]
        if len(sys.argv) > 1
        else "2026年适合中小团队的开源向量数据库选型对比（Qdrant vs Milvus），请结合 GitHub 活跃度与底层检索算法论文分析。"
    )
    asyncio.run(run_cli(user_q))