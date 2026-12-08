
import streamlit as st
import pandas as pd
import hashlib

from io import BytesIO

from batch_processor import process_batch
from excel_exporter import export_results


# ==========================
# 1. 页面配置
# ==========================

st.set_page_config(
    page_title="作者意图识别平台",
    page_icon="📚",
    layout="wide"
)


# ==========================
# 2. 页面标题
# ==========================

st.title("📚 作者意图识别平台")

st.caption(
    "作者运营部门 · 批量意图识别与智能分流"
)

st.divider()


# ==========================
# 3. Session State 管理
# ==========================

def clear_batch_results():

    keys = [
        "batch_result_df",
        "batch_error_df",
        "batch_stats",
        "batch_excel_bytes"
    ]

    for key in keys:
        st.session_state.pop(key, None)


# ==========================
# 4. 文件上传
# ==========================

st.subheader("01 · 上传作者聊天记录")

st.markdown("""
请上传已经整理好的标准化 Excel 文件。

- 文件格式：xlsx
- 工作表名称：待识别数据
- 必需字段：消息编号、原始消息
- 每一行代表一条完整的作者消息。
""")

uploaded_file = st.file_uploader(
    "选择 Excel 文件",
    type=["xlsx"]
)


if uploaded_file is None:

    # 没有文件时清理上一次的处理结果
    if st.session_state.get("_uploaded_file_hash") is not None:

        clear_batch_results()

        st.session_state.pop(
            "_uploaded_file_hash",
            None
        )

    st.info("请先上传符合要求的 Excel 文件。")

    st.stop()


# ==========================
# 5. 读取 Excel
# ==========================

try:

    file_bytes = uploaded_file.getvalue()

    # 根据文件内容判断是否更换了文件
    current_file_hash = hashlib.sha256(
        file_bytes
    ).hexdigest()

    if st.session_state.get("_uploaded_file_hash") != current_file_hash:

        clear_batch_results()

        st.session_state["_uploaded_file_hash"] = (
            current_file_hash
        )

    # 检查工作表
    excel = pd.ExcelFile(
        BytesIO(file_bytes)
    )

    if "待识别数据" not in excel.sheet_names:

        st.error(
            "文件缺少「待识别数据」工作表。"
        )

        st.stop()

    # 读取 Excel
    raw_df = pd.read_excel(
        BytesIO(file_bytes),
        sheet_name="待识别数据",
        dtype=str,
        keep_default_na=False
    )

    # 清理字段名称首尾空格
    raw_df.columns = [
        str(col).strip()
        for col in raw_df.columns
    ]

except Exception as e:

    st.error(
        f"Excel 文件读取失败：{str(e)}"
    )

    st.stop()


# ==========================
# 6. 检查必要字段
# ==========================

required_columns = [
    "消息编号",
    "原始消息"
]

missing_columns = [
    col for col in required_columns
    if col not in raw_df.columns
]

if missing_columns:

    st.error(
        f"缺少必要字段：{missing_columns}"
    )

    st.stop()


# 只保留 MVP 所需字段
df = raw_df[required_columns].copy()

# 记录 Excel 原始行号，方便定位异常
df["Excel行号"] = range(
    2,
    len(df) + 2
)

# 清理数据
for col in required_columns:

    df[col] = (
        df[col]
        .fillna("")
        .astype(str)
        .str.strip()
    )


# 删除完全空白的行
df = df[
    ~(
        df["消息编号"].eq("")
        & df["原始消息"].eq("")
    )
].reset_index(drop=True)


# ==========================
# 7. 数据质量检查
# ==========================

st.divider()

st.subheader("02 · 数据校验与预览")


empty_id = df["消息编号"].eq("")

empty_message = df["原始消息"].eq("")

duplicate_id = (
    df["消息编号"].ne("")
    & df["消息编号"].duplicated(keep=False)
)

has_error = (
    empty_id.any()
    or empty_message.any()
    or duplicate_id.any()
)


# ==========================
# 8. 数据统计
# ==========================

col1, col2, col3 = st.columns(3)

col1.metric(
    "消息总数",
    len(df)
)

col2.metric(
    "空值异常",
    int(
        empty_id.sum()
        + empty_message.sum()
    )
)

col3.metric(
    "重复编号行数",
    int(duplicate_id.sum())
)


# ==========================
# 9. 异常信息展示
# ==========================

if has_error:

    st.error(
        "数据校验未通过，请修正异常后重新上传。"
    )

    errors = []

    for index, row in df.iterrows():

        excel_row = row["Excel行号"]

        if empty_id.iloc[index]:

            errors.append({
                "Excel行号": excel_row,
                "消息编号": row["消息编号"],
                "异常原因": "消息编号为空"
            })

        if empty_message.iloc[index]:

            errors.append({
                "Excel行号": excel_row,
                "消息编号": row["消息编号"],
                "异常原因": "原始消息为空"
            })

        if duplicate_id.iloc[index]:

            errors.append({
                "Excel行号": excel_row,
                "消息编号": row["消息编号"],
                "异常原因": "消息编号重复"
            })

    st.markdown("#### 异常记录")

    st.dataframe(
        pd.DataFrame(errors),
        use_container_width=True,
        hide_index=True
    )

elif len(df) == 0:

    st.warning(
        "Excel 中没有有效的消息数据。"
    )

else:

    st.success(
        "数据校验通过，可以进入下一步处理。"
    )


# ==========================
# 10. 原始数据预览
# ==========================

st.markdown("#### 作者消息数据预览")

st.dataframe(
    df[required_columns],
    use_container_width=True,
    hide_index=True
)

st.caption(
    f"当前共读取 {len(df)} 条作者消息。"
)


# ==========================
# 11. 批量识别
# ==========================

data_ready = (
    not has_error
    and len(df) > 0
)

if data_ready:

    st.divider()

    st.subheader("03 · 批量意图识别")

    st.markdown("""
    点击下方按钮，系统将逐条调用 Coze 意图识别工作流，
    自动拆分作者诉求并提取结构化信息。
    """)

    # 是否已经处理过当前文件
    already_processed = (
        "batch_stats" in st.session_state
    )

    if already_processed:

        button_label = "重新识别（将再次调用 Coze）"

        st.warning(
            "当前文件已经处理过。重新识别会再次产生 API 调用和费用。"
        )

    else:

        button_label = "开始批量识别"

    if st.button(
        button_label,
        type="primary",
        use_container_width=True
    ):

        # 创建进度条
        progress_bar = st.progress(
            0,
            text="准备开始处理..."
        )

        progress_text = st.empty()

        try:

            # 进度回调
            def update_progress(
                current,
                total,
                message
            ):

                progress = current / total

                progress_bar.progress(
                    progress,
                    text=f"处理进度：{current}/{total}"
                )

                progress_text.caption(message)

            # 只传递必要字段
            input_df = df[
                required_columns
            ].copy()

            # 执行批量处理
            result_df, error_df, stats = process_batch(
                input_df=input_df,
                progress_callback=update_progress
            )

            # 保存处理结果
            st.session_state["batch_result_df"] = (
                result_df
            )

            st.session_state["batch_error_df"] = (
                error_df
            )

            st.session_state["batch_stats"] = (
                stats
            )

            # 生成 Excel 文件
            try:

                excel_bytes = export_results(
                    result_df,
                    error_df
                )

                st.session_state["batch_excel_bytes"] = (
                    excel_bytes
                )

                st.success(
                    "批量识别完成，Excel 文件生成成功！"
                )

            except Exception as export_error:

                st.session_state["batch_excel_bytes"] = None

                st.error(
                    f"识别已经完成，但 Excel 导出失败：{export_error}"
                )

        except Exception as e:

            st.error(
                f"批量处理失败：{str(e)}"
            )


# ==========================
# 12. 识别结果展示
# ==========================

if "batch_stats" in st.session_state:

    st.divider()

    st.subheader("04 · 识别结果统计")

    result_df = st.session_state[
        "batch_result_df"
    ]

    error_df = st.session_state[
        "batch_error_df"
    ]

    stats = st.session_state[
        "batch_stats"
    ]

    # 计算处理部门数量
    department_count = (
        result_df["处理部门"].nunique()
        if not result_df.empty
        else 0
    )

    # 统计指标
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "成功处理消息",
        stats["成功消息数"]
    )

    col2.metric(
        "识别诉求数量",
        stats["识别诉求数"]
    )

    col3.metric(
        "失败消息数量",
        stats["失败消息数"]
    )

    col4.metric(
        "涉及处理部门",
        department_count
    )

    # ==========================
    # 13. 识别结果预览
    # ==========================

    st.markdown("#### 识别结果")

    if result_df.empty:

        st.info(
            "本次没有成功识别的诉求。"
        )

    else:

        st.dataframe(
            result_df,
            use_container_width=True,
            hide_index=True
        )

        st.caption(
            f"共识别出 {len(result_df)} 条独立诉求。"
        )

    # ==========================
    # 14. 异常记录预览
    # ==========================

    st.markdown("#### 异常记录")

    if error_df.empty:

        st.success(
            "本次处理没有异常记录。"
        )

    else:

        st.dataframe(
            error_df,
            use_container_width=True,
            hide_index=True
        )

        st.warning(
            f"共有 {len(error_df)} 条消息处理失败，"
            "请检查异常原因。"
        )

    # ==========================
    # 15. Excel 下载
    # ==========================

    st.divider()

    st.subheader("05 · 下载处理结果")

    excel_bytes = st.session_state.get(
        "batch_excel_bytes"
    )

    if excel_bytes is not None:

        st.success(
            "识别结果和异常记录已经整理完成。"
        )

        st.download_button(
            label="📥 下载识别结果 Excel",
            data=excel_bytes,
            file_name="作者意图识别结果.xlsx",
            mime=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
            use_container_width=True
        )

    else:

        st.warning(
            "Excel 文件尚未成功生成，请检查导出错误。"
        )


# ==========================
# 16. 数据未通过校验
# ==========================

elif not data_ready:

    st.info(
        "请先修正 Excel 中的数据异常，"
        "重新上传后再进行意图识别。"
    )
