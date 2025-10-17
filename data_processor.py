import pandas as pd
from typing import Dict, Any, Generator
import math

# --- 私有辅助函数 (Private Helper Functions) ---
# 这些函数专门用于处理一项具体的计算或清洗任务

def _calculate_billing_duration(duration_str: str) -> int:
    """
    根据坐席通话时长字符串（HH:MM:SS格式）计算计费时长（分钟）。
    需求3: 1小时按60分钟，秒数位大于零则按1分钟计费。
    例如 '01:01:12' -> 60 + 1 + 1 = 62分钟。
    """
    if not isinstance(duration_str, str) or not duration_str:
        return 0

    try:
        parts = list(map(int, duration_str.split(':')))
        while len(parts) < 3:
            parts.insert(0, 0) # 补全时、分、秒，如 1:12 -> 00:01:12

        hours, minutes, seconds = parts

        billing_minutes = (hours * 60) + minutes
        if seconds > 0:
            billing_minutes += 1

        return billing_minutes
    except (ValueError, TypeError):
        # 如果格式不正确或无法转换，返回0
        return 0

def _calculate_fee_rate(row: pd.Series, fee_rates_config: Dict) -> float:
    """
    根据行数据中的省市和费率配置，计算费率。
    需求3: 实现分级费率查找。
    """
    province = row.get('province')
    city = row.get('city')

    # 1. 尝试查找省份的特定配置
    if province in fee_rates_config:
        province_rates = fee_rates_config[province]
        # 2. 尝试在省份配置中查找城市的特定费率
        if city in province_rates:
            return province_rates[city]
        # 3. 如果城市没找到，使用该省的默认费率
        return province_rates.get('default', fee_rates_config['default'])

    # 4. 如果省份都没找到，使用全局默认费率
    return fee_rates_config['default']

# --- 公开主函数 (Public Main Function) ---

def process_csv_file(
    account_config: Dict[str, Any],
    common_rules: Dict[str, Any],
    fee_rates: Dict[str, Any]
) -> Generator[pd.DataFrame, None, None]:
    """
    一个生成器函数，分块读取、处理CSV文件，并逐块返回处理干净的DataFrame。

    Args:
        account_config: 当前账号的个性化配置 (来自config.ACCOUNTS)。
        common_rules: 所有账号通用的数据处理规则 (来自config.COMMON_DATA_RULES)。
        fee_rates: 费率配置 (来自config.FEE_RATES)。

    Yields:
        处理干净的 Pandas DataFrame 数据块。
    """

    # 从配置中提取所需信息
    csv_path = account_config['csv_path']
    filter_conditions = common_rules['filter_conditions']
    column_mapping = common_rules['column_mapping']

    # 定义每次从CSV读取的行数，可根据内存大小调整
    CHUNK_SIZE = 10000

    print(f"[*] 开始处理文件: {csv_path}")

    # 使用 Pandas 分块读取 CSV
    # try-except 块用于捕获文件不存在等IO错误
    try:
        reader = pd.read_csv(csv_path, chunksize=CHUNK_SIZE, low_memory=False)
    except FileNotFoundError:
        raise FileNotFoundError(f"错误：文件未找到 -> {csv_path}")
    except Exception as e:
        raise IOError(f"读取CSV文件时发生错误: {e}")

    # 循环处理每个数据块
    for chunk in reader:

        # --- 1. 筛选 (需求 2) ---
        # 动态构建筛选条件
        query_parts = []
        for col, value in filter_conditions.items():
            # 确保列存在于数据块中，避免因CSV列名变化导致报错
            if col in chunk.columns:
                query_parts.append(f"`{col}` == '{value}'")

        if not query_parts:
            # 如果筛选条件中的列都不存在，可以跳过或报错
            # 这里我们选择跳过筛选，处理整个数据块
            processed_chunk = chunk
        else:
            processed_chunk = chunk.query(" and ".join(query_parts))

        # 如果筛选后当前块为空，则跳至下一个块
        if processed_chunk.empty:
            continue

        # --- 2. 选取与重命名 (需求 2) ---
        # 提取出我们需要保留的原始列名
        source_columns = list(column_mapping.keys())
        # 过滤掉源CSV中不存在的列，增强脚本健壮性
        columns_to_keep = [col for col in source_columns if col in processed_chunk.columns]
        processed_chunk = processed_chunk[columns_to_keep]

        # 重命名列
        processed_chunk = processed_chunk.rename(columns=column_mapping)

        # --- 3. 衍生字段计算 (需求 3) ---
        # 计算计费时长
        processed_chunk['billing_duration'] = processed_chunk['agent_duration_str'].apply(_calculate_billing_duration)

        # 计算费率
        processed_chunk['fee_rate'] = processed_chunk.apply(_calculate_fee_rate, axis=1, fee_rates_config=fee_rates)

        # 计算费用
        processed_chunk['cost'] = processed_chunk['billing_duration'] * processed_chunk['fee_rate']

        # --- 4. 清洗与格式化 ---
        # 转换'call_time'为datetime对象，如果转换失败则设为NaT(空值)
        processed_chunk['call_time'] = pd.to_datetime(processed_chunk['call_time'], errors='coerce')

        # 准备最终要导入数据库的列
        db_columns = [
            'call_id', 'call_time', 'agent_duration_str', 'call_type', 'status',
            'province', 'city', 'department', 'agent_name', 'agent_id',
            'billing_duration', 'fee_rate', 'cost'
        ]

        # 为了与数据库字段'agent_duration'对齐，我们需要转换时长为秒
        # 这里我们假设 agent_duration_str 是 HH:MM:SS 格式
        def duration_to_seconds(duration_str):
            if not isinstance(duration_str, str): return 0
            try:
                h, m, s = map(int, duration_str.split(':'))
                return h * 3600 + m * 60 + s
            except:
                return 0

        processed_chunk['agent_duration'] = processed_chunk['agent_duration_str'].apply(duration_to_seconds)

        # 移除临时的'agent_duration_str'列
        processed_chunk = processed_chunk.drop(columns=['agent_duration_str'])

        # 确保最终DataFrame的列顺序与数据库表一致 (可选但推荐)
        final_db_columns = [col for col in db_columns if col in processed_chunk.columns and col != 'agent_duration_str']
        final_db_columns.append('agent_duration')
        processed_chunk = processed_chunk[final_db_columns]

        # 使用 yield 返回处理好的数据块
        yield processed_chunk
