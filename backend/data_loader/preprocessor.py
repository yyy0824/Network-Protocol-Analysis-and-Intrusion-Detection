"""数据预处理模块 - 编码与缩放"""
import sys
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import joblib
from sklearn.preprocessing import LabelEncoder, StandardScaler
from config import CATEGORICAL_COLUMNS, NUMERIC_COLUMNS

logger = logging.getLogger(__name__)


class DataPreprocessor:
    """NSL-KDD 数据预处理器：分类编码 + 数值缩放"""

    def __init__(self):
        self.label_encoders: dict[str, LabelEncoder] = {}
        self.scaler: StandardScaler = StandardScaler()
        self.category_encoder: LabelEncoder = LabelEncoder()
        self._is_fitted: bool = False

    def fit_transform(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """拟合并转换数据

        Args:
            df: 包含特征列和 attack_category 列的 DataFrame

        Returns:
            (X, y) - 特征矩阵和标签数组
        """
        df_processed = df.copy()

        # 编码分类特征
        for col in CATEGORICAL_COLUMNS:
            le = LabelEncoder()
            df_processed[col] = le.fit_transform(df_processed[col].astype(str))
            self.label_encoders[col] = le

        # 缩放数值特征
        df_processed[NUMERIC_COLUMNS] = self.scaler.fit_transform(
            df_processed[NUMERIC_COLUMNS].astype(float)
        )

        # 编码标签
        y = self.category_encoder.fit_transform(df_processed['attack_category'])

        # 组合所有特征列
        feature_cols = NUMERIC_COLUMNS + CATEGORICAL_COLUMNS
        X = df_processed[feature_cols].values.astype(float)

        self._is_fitted = True
        return X, y

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        """使用已拟合的编码器转换数据

        Args:
            df: 包含特征列的 DataFrame

        Returns:
            特征矩阵
        """
        if not self._is_fitted:
            raise RuntimeError("预处理器尚未拟合，请先调用 fit_transform()")

        df_processed = df.copy()

        # 编码分类特征
        for col in CATEGORICAL_COLUMNS:
            le = self.label_encoders[col]
            known = set(le.classes_)
            unknown_mask = ~df_processed[col].astype(str).isin(known)
            n_unknown = unknown_mask.sum()
            if n_unknown > 0:
                logger.warning(
                    f"特征 '{col}' 中有 {n_unknown} 个未知类别值，"
                    f"将映射为 '{le.classes_[0]}'"
                )
            df_processed[col] = df_processed[col].astype(str).apply(
                lambda x: x if x in known else le.classes_[0]
            )
            df_processed[col] = le.transform(df_processed[col])

        # 缩放数值特征
        df_processed[NUMERIC_COLUMNS] = self.scaler.transform(
            df_processed[NUMERIC_COLUMNS].astype(float)
        )

        feature_cols = NUMERIC_COLUMNS + CATEGORICAL_COLUMNS
        return df_processed[feature_cols].values.astype(float)

    def save(self, path: Path) -> None:
        """保存预处理器到文件

        Args:
            path: 保存路径
        """
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({
            'label_encoders': self.label_encoders,
            'scaler': self.scaler,
            'category_encoder': self.category_encoder,
        }, path)

    def load(self, path: Path) -> None:
        """从文件加载预处理器

        Args:
            path: 文件路径
        """
        path = Path(path)
        data = joblib.load(path)
        self.label_encoders = data['label_encoders']
        self.scaler = data['scaler']
        self.category_encoder = data['category_encoder']
        self._is_fitted = True
