"""NSL-KDD 数据集加载模块"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
from config import DATA_DIR, ALL_COLUMNS, ATTACK_MAP
from database import get_connection


def load_nsl_kdd(dataset: str = 'train') -> pd.DataFrame:
    """加载 NSL-KDD 数据集

    Args:
        dataset: 'train' 或 'test'，对应 KDDTrain+.txt 或 KDDTest+.txt

    Returns:
        包含 41 个特征 + label + attack_category + difficulty 的 DataFrame
    """
    if dataset not in ('train', 'test'):
        raise ValueError(f"dataset must be 'train' or 'test', got '{dataset}'")
    filename = 'KDDTrain+.txt' if dataset == 'train' else 'KDDTest+.txt'
    filepath = DATA_DIR / filename

    df = pd.read_csv(filepath, header=None, names=ALL_COLUMNS)

    # 将具体攻击类型映射到 5 大类
    df['attack_category'] = df['label'].str.lower().map(ATTACK_MAP).fillna('Unknown')

    return df


def load_to_database(df: pd.DataFrame, dataset: str = 'train') -> None:
    """将 DataFrame 存入 SQLite connections 表

    Args:
        df: 包含 NSL-KDD 数据的 DataFrame
        dataset: 数据集标识 ('train' 或 'test')
    """
    df_to_store = df.copy()
    df_to_store['dataset'] = dataset

    with get_connection() as conn:
        df_to_store.to_sql('connections', conn, if_exists='append', index=False)
