
import pandas as pd
import requests

from coze_client import run_workflow
from result_parser import parse_coze_response, OUTPUT_COLUMNS


# ==========================
# 1. 定义异常记录字段
# ==========================

ERROR_COLUMNS = [
    "消息编号",
    "原始消息",
    "异常类型",
    "异常原因"
]


# ==========================
# 2. 分类异常类型
# ==========================

def classify_error(error):

    if isinstance(error, requests.exceptions.Timeout):
        return "请求超时"

    if isinstance(error, requests.exceptions.HTTPError):
        return "HTTP请求失败"

    if isinstance(error, requests.exceptions.RequestException):
        return "网络请求异常"

    if isinstance(error, RuntimeError):
        return "工作流执行失败"

    if isinstance(error, ValueError):
        return "结果解析失败"

    return "未知异常"


# ==========================
# 3. 清理 Excel 单元格
# ==========================

def clean_cell(value):

    if pd.isna(value):
        return ""

    return str(value).strip()


# ==========================
# 4. 批量处理主函数
# ==========================

def process_batch(input_df, progress_callback=None):
    """
    批量处理作者消息。

    参数：
        input_df:
            包含消息编号、原始消息的 DataFrame

        progress_callback:
            可选进度回调函数
            参数为 current, total, message

    返回：
        result_df: 识别结果
        error_df: 异常记录
        stats: 批量处理统计信息
    """

    # 4.1 检查输入
    if not isinstance(input_df, pd.DataFrame):
        raise ValueError("输入数据必须是 DataFrame")

    required_columns = ["消息编号", "原始消息"]

    missing_columns = [
        col for col in required_columns
        if col not in input_df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"输入数据缺少字段：{missing_columns}"
        )

    # 4.2 只保留必要字段
    df = input_df[required_columns].copy()

    # 4.3 清理数据
    for col in required_columns:
        df[col] = df[col].apply(clean_cell)

    # 删除完全空白的行
    df = df[
        ~(
            df["消息编号"].eq("")
            & df["原始消息"].eq("")
        )
    ].reset_index(drop=True)

    # 4.4 检查数据
    if df.empty:
        raise ValueError("没有可处理的作者消息")

    if df["消息编号"].eq("").any():
        raise ValueError("存在消息编号为空的数据")

    if df["原始消息"].eq("").any():
        raise ValueError("存在原始消息为空的数据")

    if df["消息编号"].duplicated().any():
        raise ValueError("存在重复消息编号，请先修正")

    # 4.5 初始化结果
    result_records = []
    error_records = []

    total = len(df)
    success_count = 0

    # ==========================
    # 5. 逐条调用 Coze
    # ==========================

    for current, row in enumerate(
        df.itertuples(index=False),
        start=1
    ):

        record_id = row[0]
        user_message = row[1]

        try:

            # 5.1 调用 Coze Workflow
            api_result = run_workflow(user_message)

            # 5.2 解析 Coze 返回结果
            records = parse_coze_response(
                api_response=api_result,
                record_id=record_id,
                user_message=user_message
            )

            # 5.3 汇总识别结果
            result_records.extend(records)

            success_count += 1

        except Exception as e:

            # 5.4 单条失败，记录异常并继续处理
            error_records.append({
                "消息编号": record_id,
                "原始消息": user_message,
                "异常类型": classify_error(e),
                "异常原因": str(e)
            })

        finally:

            # 5.5 更新处理进度
            if progress_callback is not None:

                progress_callback(
                    current,
                    total,
                    f"正在处理第 {current}/{total} 条消息"
                )

    # ==========================
    # 6. 转换为 DataFrame
    # ==========================

    result_df = pd.DataFrame(
        result_records,
        columns=OUTPUT_COLUMNS
    )

    error_df = pd.DataFrame(
        error_records,
        columns=ERROR_COLUMNS
    )

    # ==========================
    # 7. 生成统计信息
    # ==========================

    stats = {
        "消息总数": total,
        "成功消息数": success_count,
        "失败消息数": len(error_records),
        "识别诉求数": len(result_records)
    }

    return result_df, error_df, stats
