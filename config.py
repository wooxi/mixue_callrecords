# ==============================================================================
#  中央配置文件 (V2 - 优化版)
# ==============================================================================

# --- 1. 当前要处理的账号 (这是您唯一需要修改的地方) ---
# 只需修改这里的字符串，即可切换处理不同的账号
CURRENT_ACCOUNT = 'mxbc'


# --- 2. 数据库连接配置 ---
DB_CONFIG = {
    'host': '192.168.100.4',
    'port': 3306,
    'user': 'root',
    'password': 'ulikem00n',
    'database': 'callrecords',
}


# --- 3. 通用数据处理规则 (所有账号共享) ---
# 如果未来规则有变，只需修改这里一处即可
COMMON_DATA_RULES = {
    # 数据筛选条件
    'filter_conditions': {
        '呼叫类型': '外呼去电',
        '接听状态': '已接听'
    },

    # CSV列名 -> 数据库字段名 的映射关系
    'column_mapping': {
        '通话ID': 'call_id',
        '呼叫时间': 'call_time',
        '坐席通话时长': 'agent_duration_str', # 先读作字符串，后续处理
        '呼叫类型': 'call_type',
        '接听状态': 'status',
        '省': 'province',
        '市': 'city',
        '部门': 'department',
        '接听坐席': 'agent_name',
        '工号': 'agent_id',
    }
}


# --- 4. 费率计算标准 ---
FEE_RATES = {
    'default': 0.30,
    '河南省': {
        'default': 0.18,
        '开封市': 0.11,
        '郑州市': 0.11,
    }
}


# --- 5. 日志表配置 ---
LOG_TABLE_NAME = 'import_logs'


# --- 6. 各账号的个性化配置 ---
# 这里只存放每个账号不同的信息：CSV路径和目标表名
ACCOUNTS = {
    'mxbc': {
        'csv_path': r'C:\Users\王重阳\Desktop\mixue-callrecords\callrecords\202501-03_mxbc.csv',
        'table_name': 'mxbc_callrecords',
    },

    'xyk': {
        'csv_path': r'C:\path\to\your\xyk_data.csv', # <--- 待填充
        'table_name': 'xyk_callrecords',
    },

    # ... 未来新增的账号，只需在这里添加个性化配置即可 ...

}