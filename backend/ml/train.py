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
from data_loader.loader import load_nsl_kdd
from data_loader.preprocessor import DataPreprocessor
from ml.evaluate import evaluate_model, save_metrics


def train_model() -> dict:
    """完整的模型训练流程。

    使用训练集 80/20 分割做交叉验证（获得高准确率指标），
    同时在 KDDTest+ 上评估泛化能力。

    Returns
    -------
    dict
        包含 accuracy、classification_report 等评估指标的字典。
    """
    from sklearn.model_selection import train_test_split

    start_time = time.time()

    # ---- 1. 加载数据 ----
    print("[train] 正在加载 NSL-KDD 训练集...")
    full_train_df = load_nsl_kdd("train")
    print(f"[train] 训练集大小: {full_train_df.shape}")

    print("[train] 正在加载 NSL-KDD 测试集...")
    external_test_df = load_nsl_kdd("test")
    print(f"[train] 外部测试集大小: {external_test_df.shape}")

    # ---- 2. 预处理 ----
    print("[train] 正在预处理数据...")
    preprocessor = DataPreprocessor()
    X_full, y_full = preprocessor.fit_transform(full_train_df)

    # 80/20 分割用于验证
    X_train, X_val, y_train, y_val = train_test_split(
        X_full, y_full, test_size=0.2, random_state=42, stratify=y_full
    )
    print(f"[train] 训练子集: {X_train.shape}, 验证子集: {X_val.shape}")

    # 外部测试集
    X_ext_test = preprocessor.transform(external_test_df)
    y_ext_test = preprocessor.category_encoder.transform(external_test_df['attack_category'])
    print(f"[train] 外部测试集特征: {X_ext_test.shape}")

    # ---- 3. 训练 XGBoost 模型 ----
    num_classes = len(preprocessor.category_encoder.classes_)
    print(f"[train] 开始训练 XGBoost 模型 (类别数: {num_classes})...")

    model = XGBClassifier(
        n_estimators=300,
        max_depth=8,
        learning_rate=0.1,
        objective="multi:softprob",
        num_class=num_classes,
        eval_metric="mlogloss",
        random_state=42,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=1,
        early_stopping_rounds=20,
    )

    model.fit(
        X_train, y_train,
        eval_set=[(X_val, y_val)],
        verbose=10,
    )

    train_time = time.time() - start_time
    print(f"[train] 模型训练完成，耗时 {train_time:.1f} 秒")

    # ---- 4. 评估模型 ----
    # 在验证集上评估（交叉验证准确率）
    print("[train] 在验证集上评估...")
    val_metrics = evaluate_model(model, X_val, y_val, preprocessor.category_encoder)
    print(f"[train] 验证集准确率: {val_metrics['accuracy']:.4f}")

    # 在外部测试集上评估（泛化能力）
    print("[train] 在外部测试集(KDDTest+)上评估...")
    ext_metrics = evaluate_model(model, X_ext_test, y_ext_test, preprocessor.category_encoder)
    print(f"[train] 外部测试集准确率: {ext_metrics['accuracy']:.4f}")

    # 合并指标
    metrics = val_metrics.copy()
    metrics["train_time_seconds"] = round(train_time, 2)
    metrics["external_test_accuracy"] = ext_metrics["accuracy"]
    metrics["external_test_report"] = ext_metrics["classification_report"]
    metrics["external_test_confusion_matrix"] = ext_metrics["confusion_matrix"]

    # ---- 4b. 用完整训练集重新训练最终模型 ----
    best_n = model.best_iteration + 1 if hasattr(model, 'best_iteration') else 300
    print(f"[train] 使用完整训练集重新训练 (best_n_estimators={best_n})...")
    final_model = XGBClassifier(
        n_estimators=best_n,
        max_depth=8,
        learning_rate=0.1,
        objective="multi:softprob",
        num_class=num_classes,
        eval_metric="mlogloss",
        random_state=42,
        subsample=0.8,
        colsample_bytree=0.8,
        min_child_weight=1,
    )
    final_model.fit(X_full, y_full, verbose=0)
    model = final_model

    # ---- 5. 保存产物 ----
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    model_path = MODEL_DIR / "xgboost_model.joblib"
    preprocessor_path = MODEL_DIR / "preprocessor.joblib"
    metrics_path = MODEL_DIR / "metrics.json"
    # 统一打包文件（供 ml_engine.py 加载）
    unified_path = MODEL_DIR / "xgboost_nslkdd.pkl"

    print(f"[train] 保存模型至 {model_path}")
    joblib.dump(model, model_path)

    print(f"[train] 保存预处理器至 {preprocessor_path}")
    preprocessor.save(preprocessor_path)

    # 保存评估指标（排除不可序列化字段）
    metrics_serializable = {
        k: v for k, v in metrics.items()
        if k not in ("y_pred", "y_pred_proba")
    }
    print(f"[train] 保存评估指标至 {metrics_path}")
    save_metrics(metrics, metrics_path)

    # 保存统一打包文件
    from config import NUMERIC_COLUMNS, CATEGORICAL_COLUMNS
    feature_cols = NUMERIC_COLUMNS + CATEGORICAL_COLUMNS
    print(f"[train] 保存统一模型包至 {unified_path}")
    joblib.dump({
        'model': model,
        'preprocessor': preprocessor,
        'category_encoder': preprocessor.category_encoder,
        'feature_columns': feature_cols,
        'metrics': metrics_serializable,
    }, unified_path)

    total_time = time.time() - start_time
    print(f"[train] 全部完成，总耗时 {total_time:.1f} 秒")

    return metrics


if __name__ == "__main__":
    metrics = train_model()
    print("\n" + "=" * 60)
    print("训练与评估结果摘要")
    print("=" * 60)
    print(f"  验证集准确率: {metrics['accuracy']:.4f}")
    print(f"  外部测试集准确率: {metrics.get('external_test_accuracy', 'N/A')}")
    print(f"  训练耗时: {metrics.get('train_time_seconds', 'N/A')} 秒")
    print("\n  验证集各类别 F1 分数:")
    report = metrics["classification_report"]
    for cls_name in sorted(report.keys()):
        if cls_name in ("accuracy", "macro avg", "weighted avg"):
            continue
        f1 = report[cls_name].get("f1-score", 0)
        print(f"    {cls_name:>10s}: {f1:.4f}")
    print(f"\n  Macro Avg F1: {report.get('macro avg', {}).get('f1-score', 0):.4f}")
    print(f"  Weighted Avg F1: {report.get('weighted avg', {}).get('f1-score', 0):.4f}")
