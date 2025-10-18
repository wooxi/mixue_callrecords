import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from typing import Dict, Any

class DBLoader:
    """
    一个负责连接数据库并安全加载数据的类。
    """
    def __init__(self, db_config: Dict[str, Any]):
        """
        初始化DBLoader，创建数据库连接引擎。
        """
        try:
            # 使用 SQLAlchemy 创建数据库连接URL对象
            db_url = URL.create(
                drivername="mysql+pymysql", # 指定使用 pymysql 驱动
                username=db_config['user'],
                password=db_config['password'],
                host=db_config['host'],
                port=db_config['port'],
                database=db_config['database'],
            )
            # 创建连接引擎，pool_recycle参数防止长时间连接断开
            self.engine = create_engine(db_url, pool_recycle=3600)
            print("[* 数据库连接引擎创建成功。")
        except Exception as e:
            print(f"[!] 数据库连接失败: {e}")
            raise  # 将异常向上抛出，中断程序

    def check_for_duplicates(self, data_chunk: pd.DataFrame, table_name: str):
        """
        在数据库中检查给定的数据块中是否存在重复的主键。
        需求5: 如果增量更新时有重复数据，就报错停止。
        """
        if 'call_id' not in data_chunk.columns or data_chunk.empty:
            return # 如果数据块没有call_id列或为空，则无需检查

        # 提取当前数据块中所有的 call_id
        ids_to_check = tuple(data_chunk['call_id'].unique())

        # 使用 with self.engine.connect() 确保连接被正确关闭
        with self.engine.connect() as connection:
            # 构造一个高效的查询语句来查找已存在的主键
            # 使用 text() 来防止SQL注入
            query = text(f"SELECT call_id FROM `{table_name}` WHERE call_id IN :ids")

            # 执行查询
            result = connection.execute(query, {"ids": ids_to_check})

            # 获取已存在的ID列表
            existing_ids = {row[0] for row in result}

        if existing_ids:
            # 如果找到了任何一个已存在的主键，立即构造错误信息并抛出异常
            duplicate_count = len(existing_ids)
            error_message = (
                f"错误：发现 {duplicate_count} 条重复数据（主键已存在于表 '{table_name}' 中）。\n"
                f"重复的通话ID示例: {list(existing_ids)[:5]}" # 最多显示5个例子
            )
            raise ValueError(error_message)

    def load_data(self, data_chunk: pd.DataFrame, table_name: str):
        """
        将一个 Pandas DataFrame 数据块加载到指定的数据库表中。
        """
        if data_chunk.empty:
            return 0  # 如果数据块为空，直接返回

        try:
            # 确保 'call_time' 列存在，并且为 datetime 类型
            if 'call_time' in data_chunk.columns and data_chunk['call_time'].dtype == 'datetime64[ns]':
                # 对数据块按 'call_time' 列降序排序
                data_chunk = data_chunk.sort_values(by='call_time', ascending=False)

            # 1. 首先，执行严格的重复数据检查
            self.check_for_duplicates(data_chunk, table_name)

            # 2. 使用 pandas.to_sql 将数据加载到数据库
            #    - 'append': 如果表已存在，则在末尾追加数据
            #    - index=False: 不将DataFrame的索引写入数据库
            #    - if_exists='append': 确保是追加模式
            #    - chunksize: 每次向数据库发送的行数，可以调整以优化性能
            data_chunk.to_sql(
                name=table_name,
                con=self.engine,
                if_exists='append',
                index=False,
                chunksize=5000
            )

            # 返回成功加载的行数
            return len(data_chunk)

        except ValueError as ve:  # 捕获我们自己抛出的重复数据异常
            raise ve  # 直接将详细错误信息向上抛出
        except Exception as e:
            # 捕获其他所有可能的数据库错误
            error_message = f"数据加载到表 '{table_name}' 时发生数据库错误: {e}"
            raise RuntimeError(error_message)
