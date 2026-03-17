"""System API - 系统管理与数据集信息"""
import sys
import logging
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import APIRouter, HTTPException, Query
from config import DATA_DIR, MODEL_DIR
from database import get_connection, get_table_count, clear_table, ALLOWED_TABLES

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/system", tags=["system"])

# 训练锁：防止并发训练
_train_lock = threading.Lock()
_training_in_progress = False

# 缓存数据集文件行数（文件内容不变）
_record_count_cache: dict[str, int] = {}


def _count_file_lines(filepath: Path) -> int:
    """缓存文件行数，避免每次请求都遍历文件"""
    key = str(filepath)
    if key not in _record_count_cache:
        with open(filepath, "r") as f:
            _record_count_cache[key] = sum(1 for _ in f)
    return _record_count_cache[key]


@router.get("/dataset-info")
def get_dataset_info():
    """数据集基本信息"""
    train_file = DATA_DIR / "KDDTrain+.txt"
    test_file = DATA_DIR / "KDDTest+.txt"

    info = {
        "train_file": str(train_file),
        "train_exists": train_file.exists(),
        "test_file": str(test_file),
        "test_exists": test_file.exists(),
    }

    if train_file.exists():
        info["train_records"] = _count_file_lines(train_file)
    if test_file.exists():
        info["test_records"] = _count_file_lines(test_file)

    # 数据库中的记录数
    info["db_connections"] = get_table_count("connections")
    info["db_detection_results"] = get_table_count("detection_results")
    info["db_alerts"] = get_table_count("alerts")

    # 模型是否存在
    model_path = MODEL_DIR / "xgboost_nslkdd.pkl"
    info["model_exists"] = model_path.exists()
    metrics_path = MODEL_DIR / "metrics.json"
    info["metrics_exists"] = metrics_path.exists()

    return info


@router.post("/train")
def trigger_training():
    """触发模型重新训练（后台执行）"""
    global _training_in_progress

    with _train_lock:
        if _training_in_progress:
            raise HTTPException(status_code=409, detail="模型训练正在进行中，请稍后再试")
        _training_in_progress = True

    def _train():
        global _training_in_progress
        try:
            from ml.train import train_model
            train_model()
        except Exception:
            logger.exception("模型训练过程中发生异常")
        finally:
            with _train_lock:
                _training_in_progress = False

    thread = threading.Thread(target=_train, daemon=True)
    thread.start()

    return {
        "message": "模型训练已在后台启动",
        "note": "训练过程约需 1-3 分钟，请稍后查看 /api/system/dataset-info 确认模型文件已更新",
    }


@router.post("/load-data")
def load_dataset(dataset: str = Query("test", description="'train' 或 'test'")):
    """将 NSL-KDD 数据集加载到数据库"""
    from data_loader.loader import load_nsl_kdd, load_to_database

    # 检查是否已加载
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT COUNT(*) FROM connections WHERE dataset = ?", (dataset,)
        ).fetchone()[0]

    if existing > 0:
        return {
            "message": f"数据集 '{dataset}' 已存在 {existing} 条记录",
            "loaded": False,
        }

    df = load_nsl_kdd(dataset)
    load_to_database(df, dataset)

    return {
        "message": f"已加载 {len(df)} 条 {dataset} 数据",
        "loaded": True,
        "count": len(df),
    }


@router.delete("/clear-data")
def clear_data(table: str = Query(..., description="要清空的表名")):
    """清空指定表的数据"""
    if table not in ALLOWED_TABLES:
        raise HTTPException(
            status_code=400,
            detail=f"无效的表名: '{table}'，允许的表: {', '.join(sorted(ALLOWED_TABLES))}",
        )
    clear_table(table)
    return {"message": f"表 '{table}' 已清空"}
