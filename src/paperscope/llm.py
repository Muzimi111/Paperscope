"""统一大模型初始化与高可靠结构化输出封装"""
import json
import os
import re
from typing import TypeVar
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import BaseMessage, SystemMessage
from pydantic import BaseModel

load_dotenv()

T = TypeVar("T", bound=BaseModel)


def get_model(temperature: float = 0.0):
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_BASE_URL")
    model_name = os.getenv("LLM_MODEL")
    if not api_key:
        raise RuntimeError("未检测到 OPENAI_API_KEY，请检查项目根目录下的 .env 文件！")
    return init_chat_model(
        model=model_name,
        model_provider="openai",
        api_key=api_key,
        base_url=base_url,
        temperature=temperature,
    )


async def structured_invoke(schema: type[T], messages: list[BaseMessage], max_retries: int = 2) -> T:
    """
    高可靠结构化输出：
    1. 显式使用 function_calling 绕过兼容端点对 OpenAI json_schema 的解析报错
    2. 失败时自动重试，并支持从纯文本 JSON 块兜底解析
    """
    model = get_model(temperature=0.0)
    last_err: Exception | None = None

    # 优先用 function_calling（对 DeepSeek/Qwen 兼容性最好）
    fc_model = model.with_structured_output(schema, method="function_calling")
    for attempt in range(max_retries):
        try:
            res = await fc_model.ainvoke(messages)
            if isinstance(res, schema):
                return res
            if isinstance(res, dict):
                return schema.model_validate(res)
        except Exception as e:
            last_err = e

    # 兜底策略：让模型直接吐出纯 JSON 字符串再用 Pydantic 校验
    try:
        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        fallback_sys = SystemMessage(
            content=f"请严格只输出一个符合以下 JSON Schema 的合法 JSON 对象（不要用数组包裹，不要多余解释）：\n{schema_json}"
        )
        raw_resp = await model.ainvoke([fallback_sys] + messages)
        text = str(raw_resp.content).strip()
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return schema.model_validate_json(match.group(0))
    except Exception as e:
        last_err = e

    raise RuntimeError(f"结构化输出 [{schema.__name__}] 重试 {max_retries} 次及兜底均失败: {last_err}")