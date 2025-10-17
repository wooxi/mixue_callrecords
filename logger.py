import datetime
from typing import Dict, Any
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

def log_import_results(
    db_config: Dict[str, Any],
    log_table_name: str,
    account_name: str,
    source_file: str,
    start_time: datetime.datetime,
    end_time: datetime.datetime,
    total_rows_read: int,
    valid_rows_after_filter: int,
    rows_imported: int,
    status: str,
    error_message: str = None,
):
    """
    将数据导入的结果记录到数据库的日志表中。
    """
    try:
        # 1. 创建数据库连接引擎 (与DBLoader相同)
        db_url = URL.create(
            drivername="mysql+pymysql",
            username=db_config['user'],
            password=db_config['password'],
            host=db_config['host'],
            port=db_config['port'],
            database=db_config['database'],
        )
        engine = create_engine(db_url, pool_recycle=3600)

        # 2. 构造要插入的数据
        log_data = {
            'account_name': account_name,
            'table_name': source_file, # !! 这是一个临时方案，需要修改
            'source_file': source_file,
            'start_time': start_time,
            'end_time': end_time,
            'duration_seconds': int((end_time - start_time).total_seconds()),
            'total_rows_read': total_rows_read,
            'valid_rows_after_filter': valid_rows_after_filter,
            'rows_imported': rows_imported,
            'status': status,
            'error_message': error_message,
        }

        # 3. 构造 INSERT 语句
        column_names = ', '.join(log_data.keys())
        placeholders = ', '.join([':' + k for k in log_data.keys()])  # SQLAlchemy 命名参数

        insert_sql = text(f"""
            INSERT INTO `{log_table_name}` ({column_names})
            VALUES ({placeholders})
        """)

        # 4. 执行插入操作
        with engine.connect() as connection:
            connection.execute(insert_sql, log_data)
            connection.commit() # 提交事务

        print("[*] 导入结果已记录到日志表。")

    except Exception as e:
        print(f"[!] 记录导入结果到日志表时出错: {e}")