import time
import datetime
import pandas as pd
from typing import Dict, Any

# 导入项目中的其他模块
import config
from data_processor import process_csv_file
from db_loader import DBLoader
from logger import log_import_results  # 导入 log_import_results

# 如果有需要，可以设置Pandas的显示选项，例如显示所有列
# pd.set_option('display.max_columns', None)

def main():
    """
    项目主入口函数，负责协调各个模块，完成数据迁移任务。
    """
    # --- 1. 加载配置 ---
    # 从 config 模块中获取所有需要的配置项
    CURRENT_ACCOUNT = config.CURRENT_ACCOUNT
    ACCOUNTS = config.ACCOUNTS
    DB_CONFIG = config.DB_CONFIG
    LOG_TABLE_NAME = config.LOG_TABLE_NAME
    COMMON_DATA_RULES = config.COMMON_DATA_RULES
    FEE_RATES = config.FEE_RATES

    try:
        # 尝试从 ACCOUNTS 字典中，获取当前要处理的账号的配置信息
        account_config = ACCOUNTS[CURRENT_ACCOUNT]
    except KeyError:
        print(f"[!] 错误：找不到账号 '{CURRENT_ACCOUNT}' 的配置信息。请检查 config.py 文件。")
        return  # 提前结束程序

    # --- 2. 准备工作 ---
    # 提取当前账号的 CSV 文件路径和目标表名
    csv_path = account_config['csv_path']
    table_name = account_config['table_name']

    # 记录任务开始时间
    start_time = datetime.datetime.now()
    print(f"[*] 任务开始: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")

    # 初始化数据加载器 (DBLoader)
    try:
        db_loader = DBLoader(DB_CONFIG)
    except Exception as e:
        print(f"[!] 数据库连接失败，任务中断。")
        return

    total_rows_read = 0
    valid_rows_after_filter = 0
    rows_imported = 0

    # --- 3. 核心处理流程 ---
    try:
        # a. 使用 data_processor 逐块读取和处理 CSV 文件
        data_generator = process_csv_file(account_config, COMMON_DATA_RULES, FEE_RATES)

        # 循环处理每一个数据块
        for i, chunk in enumerate(data_generator):

            chunk_size = len(chunk)
            total_rows_read += chunk_size

            print(f"[*] 正在处理第 {i + 1} 个数据块，包含 {chunk_size} 行数据...")

            # b. 使用 db_loader 将数据块加载到数据库
            num_imported = db_loader.load_data(chunk, table_name)
            rows_imported += num_imported
            valid_rows_after_filter += num_imported

            print(f"[*] 第 {i + 1} 个数据块成功导入 {num_imported} 行数据。")

    except Exception as e:
        # 如果在数据处理或加载过程中发生任何错误，立即捕获并记录
        error_message = str(e)  # 确保错误信息是字符串类型
        print(f"[!] {error_message}")

        # 记录带有错误信息的导入结果
        log_import_results(
            DB_CONFIG, LOG_TABLE_NAME, CURRENT_ACCOUNT, csv_path,
            start_time, datetime.datetime.now(), total_rows_read, valid_rows_after_filter, rows_imported,
            "Failed", error_message
        )
        return  # 提前结束程序

    # --- 4. 记录结果 ---
    # 记录任务结束时间
    end_time = datetime.datetime.now()
    duration = end_time - start_time
    duration_seconds = int(duration.total_seconds())

    # 记录成功的导入结果
    log_import_results(
        DB_CONFIG, LOG_TABLE_NAME, CURRENT_ACCOUNT, csv_path,
        start_time, end_time, total_rows_read, valid_rows_after_filter, rows_imported,
        "Success"
    )

    # 打印统计信息
    print("=" * 40)
    print(f"[*] 任务完成: {end_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"[*] 总耗时: {duration_seconds} 秒")
    print(f"[*] CSV 中读取的总行数: {total_rows_read}")
    print(f"[*] 筛选后有效行数: {valid_rows_after_filter}")
    print(f"[*] 成功导入数据库行数: {rows_imported}")
    print("=" * 40)


if __name__ == "__main__":
    main()