"""FastAPI 应用入口"""
import sys
from pathlib import Path
from contextlib import asynccontextmanager

# 确保 backend 目录在 sys.path 中
_BACKEND_DIR = str(Path(__file__).resolve().parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import API_HOST, API_PORT, RULES_DIR
from database import init_db
from detection.rule_engine import RuleEngine
from detection.ml_engine import MLEngine
from detection.hybrid_engine import HybridEngine
from api.routes_dashboard import router as dashboard_router
from api.routes_analysis import router as analysis_router
from api.routes_detection import router as detection_router
from api.routes_model import router as model_router
from api.routes_system import router as system_router


# 全局引擎实例
rule_engine: RuleEngine | None = None
ml_engine: MLEngine | None = None
hybrid_engine: HybridEngine | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化数据库和引擎"""
    global rule_engine, ml_engine, hybrid_engine

    # 初始化数据库
    print("[main] 初始化数据库...")
    init_db()

    # 初始化规则引擎
    print("[main] 加载规则引擎...")
    rule_engine = RuleEngine(RULES_DIR)

    # 初始化 ML 引擎
    print("[main] 加载 ML 引擎...")
    ml_engine = MLEngine()
    ml_engine.load()

    # 初始化混合引擎
    hybrid_engine = HybridEngine(rule_engine, ml_engine)
    print("[main] 所有引擎初始化完成")

    yield

    print("[main] 应用关闭")


app = FastAPI(
    title="网络协议分析与入侵检测系统",
    description="基于 NSL-KDD 数据集的混合入侵检测系统 API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(dashboard_router)
app.include_router(analysis_router)
app.include_router(detection_router)
app.include_router(model_router)
app.include_router(system_router)


def get_engines():
    """获取全局引擎实例（供 API 路由使用）"""
    return rule_engine, ml_engine, hybrid_engine


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=API_HOST, port=API_PORT, reload=True)
