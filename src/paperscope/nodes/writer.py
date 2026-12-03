"""Writer 节点：基于检索到的 Evidence 列表生成结构化 ResearchReport"""
from langchain_core.messages import HumanMessage
from paperscope.llm import structured_invoke
from paperscope.models import ResearchReport
from paperscope.state import PaperScopeState


def format_evidences_for_writer(evidences) -> str:
    blocks = []
    for ev in evidences:
        meta_str = f" | 元数据: {ev.metadata}" if ev.metadata else ""
        blocks.append(
            f"[{ev.id}] ({ev.source_type.upper()} | 可信度:{ev.reliability}{meta_str})\n"
            f"标题: {ev.title}\n"
            f"链接: {ev.url}\n"
            f"原文摘录: {ev.snippet}"
        )
    return "\n\n---\n\n".join(blocks)


async def write_report(state: PaperScopeState) -> dict:
    """根据证据生成结构化报告草稿"""
    evidences = state.get("ranked_evidences") or state.get("evidences", [])
    if not evidences:
        raise RuntimeError("未收集到任何有效 Evidence，无法生成报告！")

    evidence_context = format_evidences_for_writer(evidences[:12])

    prompt = (
        f"你是一名严谨的技术深度研究报告作者。请严格依据下方提供的真实证据，围绕《研究简报》撰写结构化报告。\n\n"
        f"<研究简报>\n{state['research_brief']}\n</研究简报>\n\n"
        f"<可用证据库>\n{evidence_context}\n</可用证据库>\n\n"
        f"硬性写作纪律：\n"
        f"1. 每条 Claim（论断）必须真实反映可用证据库里的内容，并在 text 末尾标注引用编号（如 [ARX-1a2b3c]），同时把编号填入 cited_evidence_ids 列表；\n"
        f"2. 严禁编造证据库中没有的性能数字、Star 数或论文结论；\n"
        f"3. 证据库未覆盖到的维度，必须诚实地列在 open_questions 列表中。"
    )

    print("✍️ [Writer] 正在基于结构化证据撰写研究报告...")
    report = await structured_invoke(ResearchReport, [HumanMessage(content=prompt)])
    return {"draft_report": report}