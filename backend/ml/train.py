"""模型训练模块 - 使用 XGBoost 训练网络入侵检测分类器"""

import sys
import time
from pathlib import Path

import joblib
import numpy as np
from xgboost import XGBClassifier

# 确保 backend 目录在 sys.path 中
_BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from config import MODEL_DIR, FEATURE_COLUMNS
from data_loader.loader import load_nsl_kdd, load_unsw_nb15
from data_loader.preprocessor import DataPreprocessor
from ml.evaluate import evaluate_model, save_metrics


def train_model(source: str = "nsl-kdd") -> dict:
    """训练入口：按数据集源分派到对应训练流程。

    Args:
        source: 'nsl-kdd' 或 'unsw-nb15'

    Returns:
        评估指标字典
    """
    if source == "nsl-kdd":
        return _train_nsl_kdd()
    elif source == "unsw-nb15":
        return _train_unsw_nb15()
    else:
        raise ValueError(f"Unknown source: {source}, expected 'nsl-kdd' or 'unsw-nb15'")


def _train_nsl_kdd() -> dict:
    """NSL-KDD 训练流程（原有逻辑）"""
    from sklearn.model_selection import train_test_split

    start_time = time.time()

    # ---- 1. 加载数据 ----
    print("[train:nsl-kdd] 正在加载训练集...")
    full_train_df = load_nsl_kdd("train")
    print(f"[train:nsl-kdd] 训练集大小: {full_train_df.shape}")

    print("[train:nsl-kdd] 正在加载测试集...")
    external_test_df = load_nsl_kdd("test")
    print(f"[train:nsl-kdd] 外部测试集大小: {external_test_df.shape}")

    # ---- 2. 预处理 ----
    print("[train:nsl-kdd] 正在预处理数据...")
    preprocessor = DataPreprocessor()
    X_full, y_full = preprocessor.fit_transform(full_train_df)

    X_train, X_val, y_train, y_val = train_test_split(
        X_full, y_full, test_size=0.2, random_state=42, stratify=y_full
    )
    print(f"[train:nsl-kdd] 训练子集: {X_train.shape}, 验证子集: {X_val.shape}")

    X_ext_test = preprocessor.transform(external_test_df)
    y_ext_test = preprocessor.category_encoder.transform(external_test_df['attack_category'])

    # ---- 3. 训练 ----
    num_classes = len(preprocessor.category_encoder.classes_)
    print(f"[train:nsl-kdd] 开始训练 XGBoost (类别数: {num_classes})...")

    model = XGBClassifier(
        n_estimators=300, max_depth=8, learning_rate=0.1,
        objective="multi:softprob", num_class=num_classes,
        eval_metric="mlogloss", random_state=42,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=1,
        early_stopping_rounds=20,
    )
    model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=10)

    train_time = time.time() - start_time

    # ---- 4. 评估 ----
    val_metrics = evaluate_model(model, X_val, y_val, preprocessor.category_encoder)
    print(f"[train:nsl-kdd] 验证集准确率: {val_metrics['accuracy']:.4f}")

    ext_metrics = evaluate_model(model, X_ext_test, y_ext_test, preprocessor.category_encoder)
    print(f"[train:nsl-kdd] 外部测试集准确率: {ext_metrics['accuracy']:.4f}")

    metrics = val_metrics.copy()
    metrics["train_time_seconds"] = round(train_time, 2)
    metrics["external_test_accuracy"] = ext_metrics["accuracy"]
    metrics["external_test_report"] = ext_metrics["classification_report"]
    metrics["external_test_confusion_matrix"] = ext_metrics["confusion_matrix"]

    # ---- 4b. 全量重训 ----
    best_n = model.best_iteration + 1 if hasattr(model, 'best_iteration') else 300
    final_model = XGBClassifier(
        n_estimators=best_n, max_depth=8, learning_rate=0.1,
        objective="multi:softprob", num_class=num_classes,
        eval_metric="mlogloss", random_state=42,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=1,
    )
    final_model.fit(X_full, y_full, verbose=0)
    model = final_model

    # ---- 5. 保存 ----
    _save_model_artifacts(model, preprocessor, metrics, "nslkdd")

    total_time = time.time() - start_time
    print(f"[train:nsl-kdd] 全部完成，总耗时 {total_time:.1f} 秒")
    return metrics


def _train_unsw_nb15() -> dict:
    """UNSW-NB15 训练流程"""
    from sklearn.model_selection import train_test_split
    from config import UNSW_CATEGORICAL_COLUMNS, UNSW_NUMERIC_COLUMNS

    start_time = time.time()

    # ---- 1. 加载数据 ----
    print("[train:unsw] 正在加载 UNSW-NB15 训练集...")
    full_train_df = load_unsw_nb15("train")
    print(f"[train:unsw] 训练集大小: {full_train_df.shape}")

    print("[train:unsw] 正在加载 UNSW-NB15 测试集...")
    external_test_df = load_unsw_nb15("test")
    print(f"[train:unsw] 外部测试集大小: {external_test_df.shape}")

    # ---- 2. 预处理 ----
    print("[train:unsw] 正在预处理数据...")
    preprocessor = DataPreprocessor(
        categorical_columns=UNSW_CATEGORICAL_COLUMNS,
        numeric_columns=UNSW_NUMERIC_COLUMNS,
    )
    X_full, y_full = preprocessor.fit_transform(full_train_df)

    X_train, X_val, y_train, y_val = train_test_split(
        X_full, y_full, test_size=0.2, random_state=42, stratify=y_full
    )
    print(f"[train:unsw] 训练子集: {X_train.shape}, 验证子集: {X_val.shape}")

    X_ext_test = preprocessor.transform(external_test_df)
    # 对测试集中未出现的类别做安全映射
    known_cats = set(preprocessor.category_encoder.classes_)
    test_cats = external_test_df['attack_category'].apply(
        lambda x: x if x in known_cats else preprocessor.category_encoder.classes_[0]
    )
    y_ext_test = preprocessor.category_encoder.transform(test_cats)

    # ---- 3. 训练 ----
    num_classes = len(preprocessor.category_encoder.classes_)
    print(f"[train:unsw] 开始训练 XGBoost (类别数: {num_classes})...")

    model = XGBClassifier(
        n_estimators=300, max_depth=8, learning_rate=0.1,
        objective="multi:softprob", num_class=num_classes,
        eval_metric="mlogloss", random_state=42,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=1,
        early_stopping_rounds=20,
    )
    model.fit(X_train, y_train, eval_set=[(X_val, y_val)], verbose=10)

    train_time = time.time() - start_time

    # ---- 4. 评估 ----
    val_metrics = evaluate_model(model, X_val, y_val, preprocessor.category_encoder)
    print(f"[train:unsw] 验证集准确率: {val_metrics['accuracy']:.4f}")

    ext_metrics = evaluate_model(model, X_ext_test, y_ext_test, preprocessor.category_encoder)
    print(f"[train:unsw] 外部测试集准确率: {ext_metrics['accuracy']:.4f}")

    metrics = val_metrics.copy()
    metrics["train_time_seconds"] = round(train_time, 2)
    metrics["external_test_accuracy"] = ext_metrics["accuracy"]
    metrics["external_test_report"] = ext_metrics["classification_report"]
    metrics["external_test_confusion_matrix"] = ext_metrics["confusion_matrix"]

    # ---- 4b. 全量重训 ----
    best_n = model.best_iteration + 1 if hasattr(model, 'best_iteration') else 300
    final_model = XGBClassifier(
        n_estimators=best_n, max_depth=8, learning_rate=0.1,
        objective="multi:softprob", num_class=num_classes,
        eval_metric="mlogloss", random_state=42,
        subsample=0.8, colsample_bytree=0.8, min_child_weight=1,
    )
    final_model.fit(X_full, y_full, verbose=0)
    model = final_model

    # ---- 5. 保存 ----
    _save_model_artifacts(model, preprocessor, metrics, "unsw")

    total_time = time.time() - start_time
    print(f"[train:unsw] 全部完成，总耗时 {total_time:.1f} 秒")
    return metrics


def _save_model_artifacts(model, preprocessor, metrics, prefix: str):
    """保存模型产物到 MODEL_DIR"""
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    model_path = MODEL_DIR / f"xgboost_{prefix}_model.joblib"
    preprocessor_path = MODEL_DIR / f"{prefix}_preprocessor.joblib"
    metrics_path = MODEL_DIR / f"{prefix}_metrics.json"
    unified_path = MODEL_DIR / f"xgboost_{prefix}.pkl"

    joblib.dump(model, model_path)
    preprocessor.save(preprocessor_path)

    metrics_serializable = {
        k: v for k, v in metrics.items()
        if k not in ("y_pred", "y_pred_proba")
    }
    save_metrics(metrics, metrics_path)

    feature_cols = preprocessor._numeric_columns + preprocessor._categorical_columns
    joblib.dump({
        'model': model,
        'preprocessor': preprocessor,
        'category_encoder': preprocessor.category_encoder,
        'feature_columns': feature_cols,
        'metrics': metrics_serializable,
    }, unified_path)
    print(f"[train] 已保存模型至 {unified_path}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="nsl-kdd", choices=["nsl-kdd", "unsw-nb15"])
    args = parser.parse_args()

    metrics = train_model(args.source)
    print("\n" + "=" * 60)
    print(f"训练与评估结果摘要 ({args.source})")
    print("=" * 60)
    print(f"  验证集准确率: {metrics['accuracy']:.4f}")
    print(f"  外部测试集准确率: {metrics.get('external_test_accuracy', 'N/A')}")
    print(f"  训练耗时: {metrics.get('train_time_seconds', 'N/A')} 秒")
