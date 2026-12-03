"""PaperScope LangGraph 主图与子图状态定义"""
import operator
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from paperscope.models import CitationVerdict, Evidence, ResearchReport, SourceType


class SubTopic(BaseModel):
    """Supervisor 拆解出的单个子课题"""
    topic: str = Field(description="需要独立调研的具体子课题描述")
    preferred_source: SourceType = Field(
        description="建议优先使用的垂直数据源：arxiv(论文原理)、github(开源活跃度)、docs(官方文档)、web(社区评测)"
    )


class ResearchPlan(BaseModel):
    """Supervisor 的任务拆解输出"""
    sub_topics: list[SubTopic] = Field(
        min_length=2,
        max_length=4,
        description="拆解出的 2~4 个互不重叠的子课题，尽量覆盖论文、代码与工程对比",
    )


class PaperScopeState(TypedDict):
    """主图全局状态黑板（预留 D9 RAG/记忆 与 D10 引用核验字段）"""
    messages: Annotated[list[BaseMessage], add_messages]
    user_preferences: str                                  # D9: SQLite 读取的长期用户偏好
    research_brief: str                                    # D8: Scoping 生成的研究简报
    sub_topics: list[SubTopic]                             # D8: Supervisor 拆解的子课题
    evidences: Annotated[list[Evidence], operator.add]     # D8: 多路子图并发汇总的原始证据
    ranked_evidences: list[Evidence]                       # D9: Hybrid RAG 重排后的 Top-K 证据
    draft_report: ResearchReport | None                    # D8/D10: 结构化报告草稿
    citation_verdicts: list[CitationVerdict]               # D10: Citation Guard 核验结果
    rewrite_count: int                                     # D10: 局部重写防死循环计数器


class ResearcherState(TypedDict):
    """单个 Researcher 子图的隔离状态"""
    sub_topic: SubTopic
    search_queries: list[str]
    collected_evidences: list[Evidence]