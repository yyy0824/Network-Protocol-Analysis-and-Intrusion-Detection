# 网络协议分析与入侵检测系统

基于 **NSL-KDD / UNSW-NB15** 数据集的离线混合入侵检测系统。结合规则引擎与 XGBoost 机器学习模型进行多分类攻击检测，提供 FastAPI 后端 API 与 Vue3 可视化 Dashboard。

---

## 目录

- [系统概览](#系统概览)
- [环境要求](#环境要求)
- [快速开始](#快速开始)
- [数据集准备](#数据集准备)
- [模型训练](#模型训练)
- [启动服务](#启动服务)
- [前端使用指南](#前端使用指南)
- [API 接口参考](#api-接口参考)
- [运行测试](#运行测试)
- [项目结构](#项目结构)
- [检测机制说明](#检测机制说明)
- [常见问题](#常见问题)

---

## 系统概览

| 组件 | 技术栈 | 说明 |
|---|---|---|
| 后端 API | FastAPI + uvicorn | 29 个 REST 端点，5 个路由模块 |
| 检测引擎 | XGBoost + 规则引擎 | 混合决策：规则优先，ML 补充 |
| 前端 Dashboard | Vue3 + Element Plus + ECharts | 3 个页面，11 个可视化组件 |
| 数据库 | SQLite | 连接记录、检测结果、告警存储 |
| 数据集 | NSL-KDD, UNSW-NB15 | 离线 CSV 文件，不依赖实时抓包 |

### 支持的攻击类别

**NSL-KDD**：Normal · DoS · Probe · R2L · U2R

**UNSW-NB15**：Normal · Fuzzers · Analysis · Backdoor · DoS · Exploits · Generic · Reconnaissance · Shellcode · Worms

---

## 环境要求

| 依赖 | 版本要求 |
|---|---|
| Python | 3.10+ |
| Node.js | 18+ |
| Conda（推荐） | 任意版本 |

### 创建 Conda 环境（推荐）

```bash
conda create -n network-ids python=3.11
conda activate network-ids
pip install -r backend/requirements.txt
```

---

## 快速开始

### Windows 一键启动

双击项目根目录的 `start.bat`，脚本会自动：

1. 检查 Python / Node.js 环境
2. 安装后端 Python 依赖
3. 安装前端 npm 依赖（首次运行）
4. 在独立窗口启动后端（端口 8000）
5. 在独立窗口启动前端（端口 5173）

启动后访问：
- **前端界面**：http://localhost:5173
- **后端 API 文档**：http://localhost:8000/docs

### 手动启动

```bash
# 后端（在 backend/ 目录下）
cd backend
conda activate network-ids
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# 前端（在 frontend/ 目录下，另开终端）
cd frontend
npm install      # 首次运行
npx vite
```

---

## 数据集准备

系统需要将数据集文件放置到指定目录，**不包含在代码仓库中**，需手动下载。

### NSL-KDD

1. 从 [UNB 官网](https://www.unb.ca/cic/datasets/nsl.html) 下载 `KDDTrain+.txt` 和 `KDDTest+.txt`
2. 放置到：

```
data/nsl-kdd/
├── KDDTrain+.txt
└── KDDTest+.txt
```

### UNSW-NB15

1. 从 [UNSW 官网](https://research.unsw.edu.au/projects/unsw-nb15-dataset) 下载 CSV 格式
2. 放置到：

```
data/unsw-nb15/
├── UNSW_NB15_training-set.csv
└── UNSW_NB15_testing-set.csv
```

---

## 模型训练

数据集就绪后，需先训练模型才能运行检测。

### 方式一：通过脚本训练（命令行）

```bash
cd backend
conda activate network-ids

# 训练 NSL-KDD 模型
python ml/train.py --source nsl-kdd

# 训练 UNSW-NB15 模型
python ml/train.py --source unsw-nb15
```

训练完成后，以下文件会保存到 `backend/ml/models/`：

| 文件 | 说明 |
|---|---|
| `xgboost_nslkdd.pkl` | NSL-KDD 模型（含预处理器） |
| `xgboost_unsw.pkl` | UNSW-NB15 模型（含预处理器） |
| `nslkdd_metrics.json` | NSL-KDD 评估指标 |
| `unsw_metrics.json` | UNSW-NB15 评估指标 |

### 方式二：通过 API 触发训练

后端启动后，可通过 API 在后台异步训练：

```bash
# 训练 NSL-KDD
curl -X POST "http://localhost:8000/api/system/train?source=nsl-kdd"

# 训练 UNSW-NB15
curl -X POST "http://localhost:8000/api/system/train?source=unsw-nb15"
```

> **注意**：训练过程在后台线程中运行，NSL-KDD 约需 2-5 分钟，UNSW-NB15 约需 5-10 分钟。

---

## 启动服务

### 生产部署（单进程模式）

前端构建后，后端可直接提供前端静态文件，只需启动一个服务：

```bash
# 1. 构建前端
cd frontend
npm run build   # 产物输出到 frontend/dist/

# 2. 仅启动后端
cd ../backend
conda activate network-ids
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

访问 http://localhost:8000 即可使用完整系统。

---

## 前端使用指南

### 页面一：概览 Dashboard（`/`）

**功能**：
- 顶部选择数据集（NSL-KDD / UNSW-NB15）
- 点击「运行检测」触发指定数据集的完整检测流程
- 可选择检测测试集或训练集，可限制记录数（0 = 全部）

**统计卡片**：
- 总连接数 / 攻击连接数 / 检测准确率 / 高危告警数

**图表**：
- 攻击类型分布饼图
- 检测来源分布（规则/ML/混合）
- 最新告警列表（按严重级别排序）

**操作流程**：
1. 顶部选择数据集
2. 选择检测数据子集（测试集推荐）
3. 可选填入记录数上限（首次建议 1000）
4. 点击「运行检测」，等待结果刷新

### 页面二：模型评估（`/model`）

**功能**：
- 查看已训练模型的各项评估指标
- 混淆矩阵可视化
- ROC 曲线（各攻击类别 One-vs-Rest）
- 特征重要性 Top 15 排名
- 分类报告（精确率 / 召回率 / F1）
- 规则 vs ML vs 混合方法准确率对比

> 需先完成模型训练，否则页面显示"模型指标文件不存在"。

### 页面三：连接查询（`/connections`）

**功能**：
- 分页浏览所有连接记录
- 多维度过滤：协议类型 / 服务 / 攻击类别 / 标志 / 数据集
- 点击任意记录查看详情（含检测结果、ML 概率分布）

---

## API 接口参考

完整交互式文档见 http://localhost:8000/docs

### Dashboard

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/dashboard/stats` | 概览统计（连接数、准确率、告警数） |

参数：`source` (nsl-kdd / unsw-nb15)，`dataset` (精确标识如 nsl-test)

### 检测

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/detection/run` | 触发检测（加载数据 → 规则+ML → 存储结果） |
| GET | `/api/detection/results` | 检测结果列表（分页+过滤） |
| GET | `/api/connections` | 连接记录列表（分页+过滤） |
| GET | `/api/connections/{id}` | 单条连接详情（含检测结果） |
| GET | `/api/alerts` | 告警列表（分页，按严重级别降序） |
| PUT | `/api/alerts/{id}/read` | 标记告警已读 |

`/api/detection/run` 参数：

```
source: nsl-kdd | unsw-nb15   (默认 nsl-kdd)
dataset: train | test          (默认 test)
limit: 0..N                    (默认 0 = 全部)
```

### 模型评估

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/model/metrics` | 指标概要（准确率、训练时间等） |
| GET | `/api/model/feature-importance` | 特征重要性 Top 15 |
| GET | `/api/model/confusion-matrix` | 混淆矩阵 |
| GET | `/api/model/roc-data` | ROC 曲线数据 |
| GET | `/api/model/comparison` | 规则/ML/混合方法准确率对比 |

参数均支持 `source=nsl-kdd` 或 `source=unsw-nb15`

### 分析

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/analysis/protocol-distribution` | 协议类型分布 |
| GET | `/api/analysis/service-distribution` | 服务类型分布（Top N） |
| GET | `/api/analysis/attack-distribution` | 攻击类型分布 |
| GET | `/api/analysis/flag-distribution` | 连接标志分布 |
| GET | `/api/analysis/feature-stats` | 流量特征统计 |
| GET | `/api/analysis/feature-comparison` | 攻击 vs 正常流量特征对比 |
| GET | `/api/analysis/feature-by-attack` | 指定特征在各攻击类型中的统计 |
| GET | `/api/analysis/correlation-matrix` | 特征相关性矩阵 |
| GET | `/api/analysis/attack-protocol-cross` | 攻击类型 × 协议交叉统计 |

### 系统管理

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/system/dataset-info` | 数据集文件与模型状态 |
| POST | `/api/system/train` | 触发后台模型训练 |
| POST | `/api/system/load-data` | 将数据集加载到数据库 |
| DELETE | `/api/system/clear-data` | 清空指定表（connections / detection_results / alerts） |

---

## 运行测试

```bash
cd backend
conda activate network-ids

# 运行全部测试（40 个）
python -m pytest tests/ -v

# 只运行某类测试
python -m pytest tests/test_rule_engine.py -v
python -m pytest tests/test_ml_engine.py -v
python -m pytest tests/test_hybrid_engine.py -v
python -m pytest tests/test_api.py -v
```

### 端到端验证脚本

```bash
cd backend
conda activate network-ids
python test_e2e.py
```

该脚本依次验证：数据库初始化 → 数据加载 → 规则引擎 → ML 引擎 → 混合检测 → 批量检测 → 告警生成。

---

## 项目结构

```
network-ids/
├── start.bat                    # Windows 一键启动脚本
├── data/
│   ├── nsl-kdd/                 # NSL-KDD 数据集（需手动放置）
│   │   ├── KDDTrain+.txt
│   │   └── KDDTest+.txt
│   └── unsw-nb15/               # UNSW-NB15 数据集（需手动放置）
│       ├── UNSW_NB15_training-set.csv
│       └── UNSW_NB15_testing-set.csv
├── backend/
│   ├── main.py                  # FastAPI 应用入口（引擎初始化、路由注册）
│   ├── config.py                # 全局配置（路径、特征列、攻击映射）
│   ├── database.py              # SQLite 数据库操作
│   ├── requirements.txt         # Python 依赖
│   ├── test_e2e.py              # 端到端验证脚本
│   ├── api/                     # API 路由模块
│   │   ├── routes_dashboard.py  # 概览统计
│   │   ├── routes_detection.py  # 检测流程与结果查询
│   │   ├── routes_model.py      # 模型评估指标
│   │   ├── routes_analysis.py   # 协议与特征分析
│   │   └── routes_system.py     # 系统管理（训练、数据加载）
│   ├── detection/               # 检测引擎
│   │   ├── rule_engine.py       # 规则引擎（YAML 规则解析与匹配）
│   │   ├── ml_engine.py         # ML 引擎（XGBoost 推理）
│   │   └── hybrid_engine.py     # 混合决策引擎
│   ├── ml/                      # 模型训练与评估
│   │   ├── train.py             # 训练脚本（NSL-KDD / UNSW-NB15）
│   │   ├── evaluate.py          # 评估指标计算（混淆矩阵、ROC、特征重要性）
│   │   └── models/              # 训练产物（.pkl、metrics.json）
│   ├── data_loader/             # 数据加载与预处理
│   │   ├── loader.py            # CSV 加载（NSL-KDD / UNSW-NB15）
│   │   └── preprocessor.py      # 编码 + 标准化
│   ├── rules/                   # 规则文件（YAML）
│   │   ├── dos_rules.yaml       # DoS 攻击规则（4 条）
│   │   ├── probe_rules.yaml     # Probe 探测规则
│   │   ├── r2l_rules.yaml       # R2L 远程访问规则
│   │   ├── u2r_rules.yaml       # U2R 提权规则
│   │   └── anomaly_rules.yaml   # 通用异常规则
│   └── tests/                   # 自动化测试
│       ├── conftest.py          # 共享 fixtures
│       ├── test_rule_engine.py
│       ├── test_ml_engine.py
│       ├── test_hybrid_engine.py
│       └── test_api.py
└── frontend/
    ├── vite.config.js           # Vite 配置（代理、构建分包）
    ├── package.json
    └── src/
        ├── main.js
        ├── App.vue
        ├── router/index.js      # 路由：/ /model /connections
        ├── utils/api.js         # axios 封装（统一 baseURL）
        ├── views/
        │   ├── DashboardView.vue    # 概览页
        │   ├── ModelView.vue        # 模型评估页
        │   └── ConnectionsView.vue  # 连接查询页
        └── components/
            ├── AlertList.vue        # 告警列表
            ├── AttackPieChart.vue   # 攻击分布饼图
            ├── MethodPieChart.vue   # 检测来源饼图
            ├── MethodComparison.vue # 方法对比柱状图
            ├── ConfusionMatrix.vue  # 混淆矩阵热力图
            ├── RocCurve.vue         # ROC 曲线
            ├── FeatureImportance.vue# 特征重要性条形图
            ├── ClassificationReport.vue # 分类报告表格
            ├── ConnectionDetail.vue # 连接详情面板
            └── ProtocolPieChart.vue # 协议分布饼图
```

---

## 检测机制说明

### 混合决策逻辑

系统对每条连接记录同时运行规则引擎和 ML 引擎，按以下优先级决策：

| 场景 | 规则结果 | ML 结果 | 最终判定 | 来源标识 |
|---|---|---|---|---|
| 两者均检测到攻击 | 攻击 | 攻击（置信度 > 0.7） | 以 ML 类别为准 | `HYBRID` |
| 仅规则命中 | 攻击 | 正常或低置信度 | 规则预测类别 | `RULE` |
| 仅 ML 命中 | 未命中 | 攻击（置信度 > 0.7） | ML 预测类别 | `ML` |
| 两者均未命中 | 未命中 | 正常 | Normal | `NONE` |

ML 置信度阈值默认为 **0.7**，可在 `backend/config.py` 的 `ML_CONFIDENCE_THRESHOLD` 修改。

### 规则格式

规则文件位于 `backend/rules/`，使用 YAML 格式，支持等值匹配、比较运算符和列表匹配：

```yaml
- id: RULE-001
  name: "SYN Flood 检测"
  description: "大量 S0 状态的 TCP 连接"
  conditions:
    protocol_type: "tcp"          # 等值匹配
    flag: "S0"
    serror_rate:
      ">": 0.5                    # 比较运算符：> < >= <= != ==
    service: ["http", "ftp"]      # 列表 in 匹配
  severity: "HIGH"                # LOW / MEDIUM / HIGH / CRITICAL
  attack_category: "DoS"
```

### 告警严重级别

| 级别 | 触发条件 |
|---|---|
| CRITICAL | 规则+ML 均命中，且规则为 HIGH/CRITICAL |
| HIGH | 规则+ML 均命中（其他情况） |
| MEDIUM | 仅规则命中，或 ML 置信度 > 0.9 |
| LOW | 仅 ML 命中，置信度 ≤ 0.9 |

---

## 常见问题

**Q: 启动后端提示"模型不存在，跳过"**

需要先训练模型。运行 `python ml/train.py --source nsl-kdd` 或通过 API `POST /api/system/train`。

**Q: 运行检测时提示"检测引擎未初始化"**

模型文件不存在或加载失败。检查 `backend/ml/models/` 目录下是否有对应的 `.pkl` 文件。

**Q: 前端页面显示"暂无数据"**

需要先在 Dashboard 页面点击「运行检测」，系统会自动加载数据集、执行检测并将结果存入数据库。

**Q: 训练完成后 API 返回旧模型指标**

重启后端服务，使其重新加载新训练的模型文件。

**Q: 数据库迁移报错**

若使用的是第一周生成的旧版 `database.db`，`init_db()` 会自动迁移补充 `dataset_source` 列。若迁移失败，可删除 `backend/database.db` 文件后重新启动（数据库会自动重建，历史数据会丢失）。

**Q: 前端构建产物过大**

已通过 `vite.config.js` 的 `manualChunks` 将 element-plus、echarts、vue-vendor 拆分为独立 chunk，构建警告阈值设为 1200 kB。
