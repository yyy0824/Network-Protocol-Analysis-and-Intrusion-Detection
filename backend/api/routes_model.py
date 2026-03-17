"""Model API - 模型评估指标"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import APIRouter, HTTPException
from config import MODEL_DIR, ATTACK_CATEGORIES
from ml.evaluate import load_metrics
from database import get_connection

router = APIRouter(prefix="/api/model", tags=["model"])


def _load_saved_metrics() -> dict:
    """加载保存的模型评估指标"""
    metrics_path = MODEL_DIR / "metrics.json"
    if not metrics_path.exists():
        raise HTTPException(status_code=404, detail="模型指标文件不存在，请先训练模型")
    return load_metrics(metrics_path)


@router.get("/metrics")
def get_model_metrics():
    """模型评估指标概要"""
    metrics = _load_saved_metrics()
    return {
        "accuracy": metrics.get("accuracy"),
        "external_test_accuracy": metrics.get("external_test_accuracy"),
        "train_time_seconds": metrics.get("train_time_seconds"),
        "classification_report": metrics.get("classification_report"),
    }


@router.get("/feature-importance")
def get_feature_importance():
    """特征重要性排名 (Top 15)"""
    metrics = _load_saved_metrics()
    importance = metrics.get("feature_importance", {})
    # 返回排序后的列表
    sorted_items = sorted(importance.items(), key=lambda x: x[1], reverse=True)
    return [
        {"feature": name, "importance": value}
        for name, value in sorted_items
    ]


@router.get("/confusion-matrix")
def get_confusion_matrix():
    """混淆矩阵数据"""
    metrics = _load_saved_metrics()
    cm = metrics.get("confusion_matrix", [])
    report = metrics.get("classification_report", {})
    # 获取类别名
    categories = [k for k in report if k not in ("accuracy", "macro avg", "weighted avg")]
    return {
        "categories": categories,
        "matrix": cm,
    }


@router.get("/roc-data")
def get_roc_data():
    """ROC 曲线数据"""
    metrics = _load_saved_metrics()
    roc_data = metrics.get("roc_data", {})
    return roc_data


@router.get("/comparison")
def get_method_comparison():
    """规则 vs ML vs 混合检测方式对比"""
    with get_connection() as conn:
        total = conn.execute(
            "SELECT COUNT(*) FROM detection_results"
        ).fetchone()[0]

        if total == 0:
            return {"message": "暂无检测结果，请先运行检测"}

        # 各来源的统计
        rows = conn.execute(
            "SELECT final_source, "
            "COUNT(*) as count, "
            "SUM(is_correct) as correct "
            "FROM detection_results "
            "GROUP BY final_source"
        ).fetchall()

        # 各攻击类别的统计
        category_rows = conn.execute(
            "SELECT actual_label, "
            "COUNT(*) as total, "
            "SUM(is_correct) as correct "
            "FROM detection_results "
            "GROUP BY actual_label"
        ).fetchall()

    source_stats = {}
    for r in rows:
        count = r["count"]
        correct = r["correct"] or 0
        source_stats[r["final_source"]] = {
            "count": count,
            "correct": correct,
            "accuracy": round(correct / count, 4) if count else 0,
        }

    category_stats = {}
    for r in category_rows:
        t = r["total"]
        c = r["correct"] or 0
        category_stats[r["actual_label"]] = {
            "total": t,
            "correct": c,
            "accuracy": round(c / t, 4) if t else 0,
        }

    overall_correct = sum(s["correct"] for s in source_stats.values())
    return {
        "total": total,
        "overall_accuracy": round(overall_correct / total, 4) if total else 0,
        "by_source": source_stats,
        "by_category": category_stats,
    }
