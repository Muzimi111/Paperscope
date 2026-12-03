"""Scoping 节点：用户意图澄清（Command 动态路由）与研究简报生成"""
from datetime import datetime
from typing import Literal
from langchain_core.messages import AIMessage, HumanMessage, get_buffer_string
from langgraph.graph import END
from langgraph.types import Command
from pydantic import BaseModel, Field
from paperscope.llm import get_model
from paperscope.state import PaperScopeState


class ClarifyWithUser(BaseModel):
    need_clarification: bool = Field(description="问题是否过于宽泛、缺少基本对象或约束而必须追问")
    question: str = Field(description="若需追问，向用户提出的简短澄清问题；否则留空")
    verification: str = Field(description="若无需追问，简短确认即将启动研究；否则留空")


class ResearchQuestion(BaseModel):
    research_brief: str = Field(description="结构化、可执行的深度研究简报")


async def clarify_with_user(
    state: PaperScopeState,
) -> Command[Literal["write_research_brief", "__end__"]]:
    model = get_model().with_structured_output(ClarifyWithUser)
    today = datetime.now().strftime("%Y-%m-%d")
    conv = get_buffer_string(state["messages"])

    prompt = (
        f"今天是 {today}。请判断用户的技术调研需求是否明确。\n"
        f"对话记录：\n{conv}\n\n"
        f"规则：只要用户指出了具体的技术对象、框架、论文方向或对比目标，就设 need_clarification=False 直接开始研究；"
        f"只有当输入极度含糊（如'帮我查点资料'）且之前未追问过时，才设 need_clarification=True。"
    )
    res: ClarifyWithUser = await model.ainvoke([HumanMessage(content=prompt)])

    if res.need_clarification:
        return Command(goto=END, update={"messages": [AIMessage(content=res.question)]})
    return Command(
        goto="write_research_brief",
        update={"messages": [AIMessage(content=res.verification)]},
    )


async def write_research_brief(state: PaperScopeState) -> dict:
    model = get_model().with_structured_output(ResearchQuestion)
    today = datetime.now().strftime("%Y-%m-%d")
    conv = get_buffer_string(state["messages"])
    prefs = state.get("user_preferences", "").strip()
    pref_block = f"\n已知用户长期技术偏好（可作背景约束）：{prefs}\n" if prefs else ""

    prompt = (
        f"今天是 {today}。{pref_block}"
        f"请将以下对话需求提炼为一份《研究简报 (Research Brief)》，明确调研目标、技术维度与边界：\n{conv}"
    )
    res: ResearchQuestion = await model.ainvoke([HumanMessage(content=prompt)])
    print(f"\n📋 [Scoping 完成] 研究简报已生成:\n{res.research_brief}\n")
    return {"research_brief": res.research_brief}