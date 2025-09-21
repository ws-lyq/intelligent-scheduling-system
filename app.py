import streamlit as st
import pandas as pd
import numpy as np
from collections import defaultdict
import random
import re
from typing import List, Set
import io

st.set_page_config(page_title="智能排班系统", page_icon="📅", layout="wide")


def extract_employee_names(text: str) -> List[str]:
    """从文本中提取员工姓名"""
    if pd.isna(text) or text == '':
        return []

    text = str(text).strip()
    name_pattern = r'[\u4e00-\u9fa5]{2,4}'
    names = re.findall(name_pattern, text)
    return names


def read_availability_from_excel(uploaded_file):
    """从上传的Excel文件读取数据"""
    try:
        df = pd.read_excel(uploaded_file, header=None)

        days = []
        day_columns = {}

        # 获取星期几
        for col in range(1, df.shape[1]):
            cell_value = df.iloc[0, col]
            if pd.notna(cell_value) and cell_value != '':
                day_name = str(cell_value).strip()
                days.append(day_name)
                day_columns[day_name] = col

        # 构建可用性字典
        availability = {}
        shifts = []
        all_extracted_names = set()

        # 处理班次数据
        for row in range(1, df.shape[0]):
            shift = df.iloc[row, 0]
            if pd.isna(shift) or shift == '':
                continue

            shift = str(shift).strip()
            shifts.append(shift)

            for day in days:
                col_idx = day_columns[day]
                cell_value = df.iloc[row, col_idx]
                employees = extract_employee_names(cell_value)

                if employees:
                    availability[(shift, day)] = employees
                    all_extracted_names.update(employees)

        return availability, shifts, days, sorted(all_extracted_names)

    except Exception as e:
        st.error(f"读取文件失败: {str(e)}")
        return {}, [], [], []


def generate_schedule(availability, shifts, days):
    """生成排班表"""
    all_employees = set()
    for employees in availability.values():
        all_employees.update(employees)
    all_employees = list(all_employees)

    employee_shifts = {emp: 0 for emp in all_employees}
    schedule = {}

    # 按可用员工数排序班次
    sorted_slots = sorted(availability.keys(),
                          key=lambda x: len(availability[x]) if availability[x] else float('inf'))

    for slot in sorted_slots:
        available_employees = availability.get(slot, [])
        if not available_employees:
            schedule[slot] = "无人可用"
            continue

        min_count = min(employee_shifts[emp] for emp in available_employees)
        candidates = [emp for emp in available_employees if employee_shifts[emp] == min_count]
        chosen = random.choice(candidates)
        schedule[slot] = chosen
        employee_shifts[chosen] += 1

    return schedule, employee_shifts


def create_schedule_dataframe(schedule, shifts, days):
    """创建排班结果DataFrame"""
    schedule_data = []
    for shift in shifts:
        row = [shift]
        for day in days:
            slot = (shift, day)
            row.append(schedule.get(slot, ''))
        schedule_data.append(row)

    header = ['班次'] + days
    return pd.DataFrame(schedule_data, columns=header)


def main():
    st.title("📅 助你轻松排班！")
    st.markdown("上传Excel无课表文件，自动生成平均分配的排班表")

    # 文件上传
    uploaded_file = st.file_uploader(
        "导入无课表",
        type=['xlsx', 'xls'],
        help="第一行：日期，第一列：班次，单元格：可用员工姓名"
    )

    if uploaded_file is not None:
        # 显示文件信息
        st.success("文件上传成功！")

        # 读取数据
        with st.spinner("正在读取文件..."):
            availability, shifts, days, all_employees = read_availability_from_excel(uploaded_file)

        if shifts and days:
            st.subheader("📊 文件解析结果")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("日班次数量", len(shifts))
            with col2:
                st.metric("排班天数", len(days))
            with col3:
                st.metric("助理数量", len(all_employees))

            st.write("**班次:**", ", ".join(shifts))
            st.write("**日期:**", ", ".join(days))
            st.write("**助理:**", ", ".join(all_employees))

            # 生成排班
            if st.button("🚀 生成排班表", type="primary"):
                with st.spinner("正在生成排班表..."):
                    schedule, employee_shifts = generate_schedule(availability, shifts, days)
                    df_result = create_schedule_dataframe(schedule, shifts, days)

                st.subheader("✅ 排班结果")

                # 显示排班表
                st.dataframe(df_result, use_container_width=True)

                # 显示统计信息
                st.subheader("📈 值班统计")
                stats_df = pd.DataFrame({
                    '员工': list(employee_shifts.keys()),
                    '值班次数': list(employee_shifts.values())
                }).sort_values('值班次数', ascending=False)

                col1, col2 = st.columns([1, 1])
                with col1:
                    st.dataframe(stats_df, use_container_width=True)
                with col2:
                    st.metric("总值班次数", sum(employee_shifts.values()))
                    st.metric("平均值班次数", round(sum(employee_shifts.values()) / len(employee_shifts), 1))

                # 下载按钮
                excel_buffer = io.BytesIO()
                df_result.to_excel(excel_buffer, index=False)
                excel_buffer.seek(0)

                st.download_button(
                    label="📥 下载排班结果Excel",
                    data=excel_buffer,
                    file_name="排班结果.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )

        else:
            st.error("无法解析文件，请检查格式是否正确")

    # 使用说明
    with st.expander("📖 使用说明"):
        st.markdown("""
        ### Excel文件格式要求：
        1. **第一行**: 日期（如：周一、周二、周三...）
        2. **第一列**: 班次名称（如：早班、中班、晚班）
        3. **单元格**: 可用助理姓名，支持多种格式：
           - 张三，李四、王五 老六
           - 1-19张三1-19李四、王五
        4. **单元格内容要求**:姓名不能连在一起，无法整个学期都值该班的姓名需删除

        ### 示例格式：
        |       | 周一       | 周二       | 周三       |
        |-------|-----------|-----------|-----------|
        | 早班  | 张三 李四  | 1-19张三1-19李四  | 张三,王五  |
        | 中班  | 李四、王五  | 张三,赵六  | 李四,赵六  |
        | 晚班  | 王五,赵六  | 李四、王五  | 张三 李四  |
        
        ### 示例错误格式：
        |       | 周一       | 周二       | 周三       |
        |-------|-----------|-----------|-----------|
        | 早班  | 张三李四  | 1-8张三,李四  | 10-18张三,王五  |
        
        ### 排班结果说明：
        1. *空格单元格是无法由一人完成的班，需在结果的基础上手动排班*
        2. *如对结果不满意，可点击“生成排班表按钮”重新生成*
        """)


if __name__ == "__main__":
    main()