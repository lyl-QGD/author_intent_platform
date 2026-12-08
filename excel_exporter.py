
from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
    Border,
    Side
)

from result_parser import OUTPUT_COLUMNS


# ==========================
# 1. 异常记录字段
# ==========================

ERROR_COLUMNS = [
    "消息编号",
    "原始消息",
    "异常类型",
    "异常原因"
]


# ==========================
# 2. 工作表样式
# ==========================

def format_worksheet(ws, column_widths):

    # 表头样式
    header_fill = PatternFill(
        "solid",
        fgColor="4472C4"
    )

    header_font = Font(
        name="微软雅黑",
        bold=True,
        color="FFFFFF",
        size=10
    )

    thin_border = Border(
        bottom=Side(
            style="thin",
            color="D9E1F2"
        )
    )

    # 设置表头
    for cell in ws[1]:

        cell.fill = header_fill
        cell.font = header_font

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True
        )

        cell.border = thin_border

    ws.row_dimensions[1].height = 30

    # 设置数据区域
    for row in ws.iter_rows(min_row=2):

        for cell in row:

            cell.font = Font(
                name="微软雅黑",
                size=10
            )

            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True
            )

            cell.border = thin_border

    # 设置列宽
    for column, width in column_widths.items():

        ws.column_dimensions[column].width = width

    # 冻结首行
    ws.freeze_panes = "A2"

    # 自动筛选
    ws.auto_filter.ref = ws.dimensions

    # 隐藏网格线
    ws.sheet_view.showGridLines = False


# ==========================
# 3. 写入 DataFrame
# ==========================


def write_dataframe(ws, df, columns):

    # 1. 检查字段
    missing = [
        col for col in columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"数据缺少必要字段：{missing}"
        )

    # 2. 先写入中文表头
    ws.append(columns)

    # 3. 再逐行写入数据
    for row in df[columns].itertuples(
        index=False,
        name=None
    ):

        values = []

        for value in row:

            if pd.isna(value):
                value = None

            elif hasattr(value, "item"):
                value = value.item()

            values.append(value)

        ws.append(values)



# ==========================
# 4. 导出 Excel
# ==========================

def export_results(result_df, error_df):
    """
    将识别结果和异常记录导出为 Excel。

    参数：
        result_df：识别结果 DataFrame
        error_df：异常记录 DataFrame

    返回：
        Excel 文件的二进制数据
    """

    if not isinstance(result_df, pd.DataFrame):
        raise ValueError("识别结果必须是 DataFrame")

    if not isinstance(error_df, pd.DataFrame):
        raise ValueError("异常记录必须是 DataFrame")

    # 创建工作簿
    wb = Workbook()

    # ==========================
    # 工作表一：识别结果
    # ==========================

    ws_result = wb.active
    ws_result.title = "识别结果"

    # 写入数据
    write_dataframe(
        ws_result,
        result_df,
        OUTPUT_COLUMNS
    )

    # 设置列宽
    result_widths = {
        "A": 16,
        "B": 12,
        "C": 52,
        "D": 48,
        "E": 14,
        "F": 24,
        "G": 20,
        "H": 20,
        "I": 25,
        "J": 40
    }

    format_worksheet(
        ws_result,
        result_widths
    )

    # ==========================
    # 工作表二：异常记录
    # ==========================

    ws_error = wb.create_sheet("异常记录")

    write_dataframe(
        ws_error,
        error_df,
        ERROR_COLUMNS
    )

    error_widths = {
        "A": 16,
        "B": 55,
        "C": 25,
        "D": 65
    }

    format_worksheet(
        ws_error,
        error_widths
    )

    # ==========================
    # 生成 Excel 二进制数据
    # ==========================

    output = BytesIO()

    wb.save(output)

    output.seek(0)

    return output.getvalue()
