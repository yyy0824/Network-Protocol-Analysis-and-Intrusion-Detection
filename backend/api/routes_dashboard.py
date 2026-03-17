"""Dashboard API - 概览统计"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import APIRouter, Query
from database import get_connection

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
def get_dashboard_stats(dataset: str | None = Query(None)):
    """概览统计：总连接数、攻击数、检测准确率、高危告警数"""
    where = "WHERE dataset = ?" if dataset else ""
    params = (dataset,) if dataset else ()

    with get_connection() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM connections {where}", params
        ).fetchone()[0]

        attack_count = conn.execute(
            f"SELECT COUNT(*) FROM connections {where} "
            f"{'AND' if dataset else 'WHERE'} attack_category != 'Normal'",
            params,
        ).fetchone()[0]

        normal_count = total - attack_count

        # 检测结果统计
        det_total = conn.execute(
            "SELECT COUNT(*) FROM detection_results"
        ).fetchone()[0]
        det_correct = conn.execute(
            "SELECT COUNT(*) FROM detection_results WHERE is_correct = 1"
        ).fetchone()[0]
        accuracy = round(det_correct / det_total, 4) if det_total > 0 else None

        # 告警统计
        alert_total = conn.execute(
            "SELECT COUNT(*) FROM alerts"
        ).fetchone()[0]
        alert_high = conn.execute(
            "SELECT COUNT(*) FROM alerts WHERE severity IN ('HIGH', 'CRITICAL')"
        ).fetchone()[0]
        alert_unread = conn.execute(
            "SELECT COUNT(*) FROM alerts WHERE is_read = 0"
        ).fetchone()[0]

    return {
        "total_connections": total,
        "attack_connections": attack_count,
        "normal_connections": normal_count,
        "detection_accuracy": accuracy,
        "detection_count": det_total,
        "alert_total": alert_total,
        "alert_high": alert_high,
        "alert_unread": alert_unread,
    }
