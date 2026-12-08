
import json


# 最终中文 Excel 输出字段
OUTPUT_COLUMNS = [
    "消息编号",
    "诉求序号",
    "原始消息",
    "诉求片段",
    "意图编码",
    "意图名称",
    "处理部门",
    "作品名称",
    "时间表达",
    "错误信息"
]


def parse_json_layer(value, field_name):
    """
    解析 JSON 字符串。
    如果已经是字典，则直接返回。
    """

    if isinstance(value, (dict, list)):
        return value

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name}不是有效的JSON字符串或对象"
        )

    try:
        return json.loads(value)

    except json.JSONDecodeError as e:
        raise ValueError(
            f"{field_name}解析失败：{e}"
        )


def get_text(value, field_name, allow_empty=False):
    """
    统一处理字符串和空实体。
    None 转换为空字符串，方便写入 Excel。
    """

    if value is None:
        return ""

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name}必须是字符串或null"
        )

    if not allow_empty and not value.strip():
        raise ValueError(
            f"{field_name}不能为空"
        )

    return value.strip()


def parse_coze_response(
    api_response,
    record_id,
    user_message
):
    """
    解析完整的 Coze API 返回结果。

    输入：
        api_response：Coze API 返回的完整 JSON
        record_id：原始消息编号
        user_message：作者原始消息

    输出：
        多条结构化诉求记录
    """

    # 1. 检查 API 返回结构
    if not isinstance(api_response, dict):
        raise ValueError("API 返回结果必须是 JSON 对象")

    if api_response.get("code") != 0:
        raise RuntimeError(
            f"Coze API 调用失败：{api_response.get('msg', '')}"
        )

    # 2. 解析第一层 data
    data = parse_json_layer(
        api_response.get("data"),
        "data"
    )

    if not isinstance(data, dict):
        raise ValueError("data 必须是 JSON 对象")

    # 3. 检查工作流执行结果
    if data.get("is_valid") is not True:
        raise ValueError(
            data.get("error_message") or "工作流数据校验失败"
        )

    if data.get("error_message"):
        raise ValueError(data["error_message"])

    # 4. 解析第二层 validated_result
    validated_result = parse_json_layer(
        data.get("validated_result"),
        "validated_result"
    )

    if not isinstance(validated_result, dict):
        raise ValueError("validated_result 必须是 JSON 对象")

    # 5. 获取意图数组
    intents = validated_result.get("intents")

    if not isinstance(intents, list) or not intents:
        raise ValueError("没有获取到有效的意图识别结果")

    # 6. 逐条展开意图
    records = []

    for index, item in enumerate(intents, start=1):

        if not isinstance(item, dict):
            raise ValueError(
                f"第{index}条意图不是 JSON 对象"
            )

        # 检查实体对象
        entities = item.get("entities")

        if not isinstance(entities, dict):
            raise ValueError(
                f"第{index}条意图的entities格式错误"
            )

        # 构建 Excel 记录
        record = {
            "消息编号": str(record_id),
            "诉求序号": index,
            "原始消息": str(user_message),

            "诉求片段": get_text(
                item.get("segment"),
                "segment"
            ),

            "意图编码": get_text(
                item.get("intent_code"),
                "intent_code"
            ),

            "意图名称": get_text(
                item.get("intent_name"),
                "intent_name"
            ),

            "处理部门": get_text(
                item.get("department"),
                "department"
            ),

            "作品名称": get_text(
                entities.get("work_title"),
                "work_title",
                allow_empty=True
            ),

            "时间表达": get_text(
                entities.get("time_expression"),
                "time_expression",
                allow_empty=True
            ),

            "错误信息": get_text(
                entities.get("error_message"),
                "entities.error_message",
                allow_empty=True
            )
        }

        records.append(record)

    return records
