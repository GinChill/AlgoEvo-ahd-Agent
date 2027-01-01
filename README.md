
cat << 'EOF' > ~/algoevo-agent/README.md

# AlgoEvo Agent

基于 LLM 自动生成、评测与迭代启发式算法（AHD / EoH）的轻量级实验平台。

## 当前进度（阶段 1：TSP 与沙箱）

- [X] `backend/app/problems/tsp.py`：固定种子生成 TSP 算例、闭合回路距离评估、合法性校验与距离矩阵构建
- [X] `backend/app/agent/sandbox.py`：基于 `subprocess` + `timeout` 的进程级沙箱（方案 A：`select_next_node`）
- [X] `backend/tests/test_sandbox.py`：6 个 `pytest` 边界测试（正常路径、超时、语法错误、缺函数、非法返回、多余 `print`）
- [X] `backend/app/main.py`：FastAPI 接口（`GET /health`、`POST /api/evaluate`）
- [X] `docs/ipc_and_sandbox_note.md`：父子进程通信与沙箱隔离复习笔记
- [ ] 下一阶段：`agent/loop.py` 接入 LLM API，跑通自动迭代与自我修复闭环

## 目录结构

```text
algoevo-agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI 入口与路由
│   │   ├── agent/sandbox.py     # 子进程隔离沙箱
│   │   └── problems/tsp.py      # TSP 算例与评估器
│   ├── tests/
│   │   └── test_sandbox.py      # 沙箱单元测试
│   └── pyproject.toml           # 依赖与 pytest 配置
├── docs/
│   └── ipc_and_sandbox_note.md  # 可视化复习笔记
└── DEVLOG.md                    # 开发日志
```
