"""ML 检测引擎 - 加载训练好的 XGBoost 模型进行推理"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import joblib

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import MODEL_DIR, FEATURE_COLUMNS


class MLEngine:
    """ML 检测引擎

    支持按数据集源加载不同模型（nsl-kdd / unsw-nb15）。
    """

    # 数据集 → 模型文件名
    _MODEL_FILES = {
        "nsl-kdd": "xgboost_nslkdd.pkl",
        "unsw-nb15": "xgboost_unsw.pkl",
    }

    def __init__(self, source: str = "nsl-kdd"):
        self.source = source
        self.model = None
        self.preprocessor = None
        self.category_encoder = None
        self.feature_columns = None
        self.metrics = None
        self._loaded = False

    def load(self) -> bool:
        """加载训练好的模型"""
        filename = self._MODEL_FILES.get(self.source, "xgboost_nslkdd.pkl")
        model_path = MODEL_DIR / filename
        if not model_path.exists():
            print(f"[MLEngine:{self.source}] 模型文件不存在: {model_path}")
            return False

        try:
            data = joblib.load(model_path)
            self.model = data['model']
            self.preprocessor = data['preprocessor']
            self.category_encoder = data['category_encoder']
            self.feature_columns = data['feature_columns']
            self.metrics = data.get('metrics', {})
            self._loaded = True
            print(f"[MLEngine:{self.source}] 模型加载成功，准确率: {self.metrics.get('accuracy', 'N/A')}")
            return True
        except Exception as e:
            print(f"[MLEngine:{self.source}] 模型加载失败: {e}")
            return False

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def predict(self, record: dict) -> dict:
        """对单条记录进行预测"""
        if not self._loaded:
            return {'predicted': None, 'confidence': 0.0, 'probabilities': {}}

        feature_cols = self.feature_columns or FEATURE_COLUMNS
        df = pd.DataFrame([record]).reindex(columns=feature_cols, fill_value=0)

        # 使用预处理器转换
        X = self.preprocessor.transform(df)

        # 预测
        pred_idx = int(self.model.predict(X)[0])
        pred_proba = self.model.predict_proba(X)[0]

        predicted_class = self.category_encoder.inverse_transform([pred_idx])[0]
        confidence = float(pred_proba.max())

        categories = self.category_encoder.classes_
        probabilities = {cat: float(prob) for cat, prob in zip(categories, pred_proba)}

        return {
            'predicted': predicted_class,
            'confidence': confidence,
            'probabilities': probabilities,
        }

    def predict_batch(self, records: list[dict]) -> list[dict]:
        """批量预测"""
        if not self._loaded:
            return [{'predicted': None, 'confidence': 0.0, 'probabilities': {}} for _ in records]

        feature_cols = self.feature_columns or FEATURE_COLUMNS
        df = pd.DataFrame(records).reindex(columns=feature_cols, fill_value=0)
        X = self.preprocessor.transform(df)

        pred_indices = self.model.predict(X)
        pred_probas = self.model.predict_proba(X)

        categories = self.category_encoder.classes_
        results = []
        for idx, proba in zip(pred_indices, pred_probas):
            predicted_class = self.category_encoder.inverse_transform([int(idx)])[0]
            results.append({
                'predicted': predicted_class,
                'confidence': float(proba.max()),
                'probabilities': {cat: float(p) for cat, p in zip(categories, proba)},
            })
        return results

    def get_model_info(self) -> dict:
        """获取模型信息"""
        if not self._loaded:
            return {'loaded': False}
        return {
            'loaded': True,
            'accuracy': self.metrics.get('accuracy'),
            'feature_count': len(self.feature_columns) if self.feature_columns else 0,
            'categories': list(self.category_encoder.classes_) if self.category_encoder else [],
        }
