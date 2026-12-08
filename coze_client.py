
import os
from pathlib import Path

import requests
from dotenv import load_dotenv


# 1. 读取环境变量
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


# 2. 获取 Coze 配置
COZE_API_TOKEN = os.getenv("COZE_API_TOKEN", "").strip()

COZE_WORKFLOW_ID = os.getenv("COZE_WORKFLOW_ID", "").strip()

COZE_API_URL = os.getenv(
    "COZE_API_URL",
    "https://api.coze.cn/v1/workflow/run"
).strip()


# 3. 封装工作流调用函数
def run_workflow(user_message: str) -> dict:

    # 检查输入
    if not isinstance(user_message, str) or not user_message.strip():
        raise ValueError("用户消息不能为空")

    # 检查配置
    if not COZE_API_TOKEN:
        raise ValueError("缺少 COZE_API_TOKEN")

    if not COZE_WORKFLOW_ID:
        raise ValueError("缺少 COZE_WORKFLOW_ID")

    if not COZE_API_URL:
        raise ValueError("缺少 COZE_API_URL")

    # 请求头
    headers = {
        "Authorization": f"Bearer {COZE_API_TOKEN}",
        "Content-Type": "application/json"
    }

    # 请求参数
    payload = {
        "workflow_id": COZE_WORKFLOW_ID,
        "parameters": {
            "user_message": user_message.strip()
        }
    }

    # 发送请求
    response = requests.post(
        COZE_API_URL,
        headers=headers,
        json=payload,
        timeout=(10, 90)
    )

    response.raise_for_status()

    # 解析 API 返回
    try:
        result = response.json()
    except ValueError:
        raise ValueError("Coze 返回内容不是合法 JSON")

    if not isinstance(result, dict):
        raise ValueError("Coze 返回结果必须是 JSON 对象")

    # 检查工作流执行状态
    if result.get("code") != 0:
        raise RuntimeError(
            f"Coze 工作流执行失败："
            f"{result.get('msg', '未知错误')}"
        )

    # 返回完整 API 结果
    return result
