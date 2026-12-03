"""统一大模型初始化模块"""
import os
from dotenv import load_dotenv
from langchain.chat_models import init_chat_model

load_dotenv()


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