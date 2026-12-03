"""
PaperScope 流式展示前端
运行命令：$env:PYTHONPATH="src"; uv run streamlit run app.py
"""
import asyncio
import uuid
import streamlit as st
from langchain_core.messages import HumanMessage
from paperscope.graph import build_paperscope_graph
from paperscope.renderer import render_report_to_markdown
from paperscope.state import PaperScopeState

st.set_page_config(page_title="PaperScope · 垂直深度研究 Agent", page_icon="🔬", layout="wide")

st.title("🔬 PaperScope · 垂直领域深度研究 Agent")
st.caption("基于 LangGraph 多智能体并发调度 | 支持 arXiv 论文 · GitHub 仓库 · 官方文档联合调研")

# 初始化会话状态（支持多轮澄清追问）
if "graph_app" not in st.session_state:
    st.session_state.graph_app = build_paperscope_graph()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "last_markdown" not in st.session_state:
    st.session_state.last_markdown = ""

query = st.text_area(
    "请输入你的技术调研或论文综述问题：",
    value="2026年适合中小团队的开源向量数据库选型对比（Qdrant vs Milvus），请结合 GitHub 活跃度与底层检索算法论文分析。",
    height=90,
)

col1, col2 = st.columns([1, 5])
with col1:
    start_btn = st.button("🚀 开始深度研究", type="primary", use_container_width=True)
with col2:
    if st.button("🔄 开启新会话（清空追问历史）"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.last_markdown = ""
        st.rerun()


async def stream_research(user_query: str, status_box):
    """异步消费 LangGraph 的节点流式更新"""
    app = st.session_state.graph_app
    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    initial_input: PaperScopeState = {
        "messages": [HumanMessage(content=user_query)],
        "user_preferences": "",
        "research_brief": "",
        "sub_topics": [],
        "evidences": [],
        "ranked_evidences": [],
        "draft_report": None,
        "citation_verdicts": [],
        "rewrite_count": 0,
    }

    final_evidences = []
    final_report = None
    clarify_msg = None

    # stream_mode="updates" 会在每个节点刚执行完时立刻吐出该节点的输出字典
    async for event in app.astream(initial_input, config=config, stream_mode="updates"):
        for node_name, output in event.items():
            if node_name == "clarify_with_user":
                msgs = output.get("messages", [])
                if msgs:
                    clarify_msg = msgs[-1].content
                status_box.write("🧠 **Scoping 节点**：已完成需求边界评估")

            elif node_name == "write_research_brief":
                status_box.write("📋 **研究简报已生成**：")
                status_box.info(output.get("research_brief", ""))

            elif node_name == "supervisor_dispatch":
                subs = output.get("sub_topics", [])
                evs = output.get("evidences", [])
                final_evidences = evs
                status_box.write(f"🚀 **Supervisor 并发检索完成**：拆解为 {len(subs)} 个子课题，共去重聚合 **{len(evs)} 条** 高质量证据：")
                for st_item in subs:
                    status_box.write(f"&nbsp;&nbsp;&nbsp;&nbsp;• `[{st_item.preferred_source.upper()}]` {st_item.topic}")

            elif node_name == "write_report":
                final_report = output.get("draft_report")
                status_box.write("✍️ **Writer 节点**：结构化研究报告撰写完成！")

    return final_report, final_evidences, clarify_msg


if start_btn and query.strip():
    with st.status("正在执行多智能体深度研究，请稍候...", expanded=True) as status_box:
        report, evidences, clarify_msg = asyncio.run(stream_research(query.strip(), status_box))

        if report is not None:
            status_box.update(label="✅ 深度研究已完成！", state="complete", expanded=False)
            md_text = render_report_to_markdown(report, evidences)
            st.session_state.last_markdown = md_text
        else:
            status_box.update(label="🤔 需要进一步补充需求信息", state="complete", expanded=True)
            st.warning(f"Agent 追问：{clarify_msg}\n\n（请在上方输入框补充细节后再次点击“开始深度研究”）")

# 渲染最终报告与一键导出按钮
if st.session_state.last_markdown:
    st.download_button(
        label="📥 一键导出 Markdown 报告 (.md) 方便分享",
        data=st.session_state.last_markdown,
        file_name="paperscope_report.md",
        mime="text/markdown",
    )

    tab1, tab2 = st.tabs(["📄 结构化研究报告", "📝 Markdown 源码（可直接复制）"])
    with tab1:
        st.markdown(st.session_state.last_markdown)
    with tab2:
        st.code(st.session_state.last_markdown, language="markdown")