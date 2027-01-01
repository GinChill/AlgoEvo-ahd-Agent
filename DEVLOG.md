# AlgoEvo Agent 开发日志

## 2027-01-01 | 阶段 1：TSP 算例、子进程沙箱与 FastAPI 骨架

### 完成内容

- `backend/app/problems/tsp.py`：用独立 `random.Random(seed)` 生成可复现 TSP 算例；实现闭合回路距离评估、合法性校验（`ValueError`）和对称距离矩阵 `build_distance_matrix`。
- `backend/app/agent/sandbox.py`：基于 `subprocess.run` + `timeout` 实现进程级沙箱，采用方案 A（`select_next_node`）逐步构造路径并拦截非法返回。
- `backend/tests/test_sandbox.py`：编写 6 个 `pytest` 边界测试（正常最近邻、死循环超时、语法错误、缺少函数、非法返回、多余 `print` 输出），使用 `python -m pytest -v` 验证通过。
- `backend/app/main.py`：暴露 `GET /health` 与 `POST /api/evaluate` 接口，完成首次 Git 提交并推送到 GitHub。

### 这阶段真搞懂的 3 件事

1. **沙箱的真实安全边界（`subprocess` vs Docker vs 微虚拟机）**

   - 直接在 FastAPI 里 `exec(code)` 一旦遇到 `while True`，会卡住整个主进程导致所有请求无响应。
   - 改用 `subprocess.run` 后，每次执行 LLM 代码都开一个临时子进程，超时就强杀，属于**进程级隔离**；但子进程仍拥有当前系统权限，**拦不住 `os.remove` 这类恶意操作**（prompt injection 诱发任意代码执行）。
   - 如果后续开放给公网多租户使用，必须升级到 **Docker**（断网、只读文件系统、限 CPU/内存）；如果还要防 Linux 内核漏洞逃逸，则需要 **Firecracker / gVisor** 微虚拟机。
2. **父子进程通信与 `RESULT_MARKER` 防污染**

   - 父子进程内存不共享，靠两条通道传字符串：`input=payload` 把 JSON 写进子进程的 `stdin`（相当于替子进程敲键盘），子进程 `print()` 写到 `stdout`（被父进程 `capture_output=True` 拦进 `proc.stdout`）。
   - 子进程如果混入了调试用的 `print()`，直接 `json.loads(proc.stdout)` 会报错；加一个自定义前缀暗号 `__ALGOEVO_RESULT__:`，父进程倒着找到那一行并切掉前缀再解析，就能稳稳拿到结构化结果。
3. **工程踩坑：测试路径与 Git `add/add` 冲突**

   - 在 `backend/` 下直接跑 `pytest` 会报 `ModuleNotFoundError: No module named 'app'`，换成 `python -m pytest -v` 才会把当前目录加入搜索路径（后续可写进 `pyproject.toml`）。
   - 首次推送到 GitHub 时，因为远程和本地各自新建了 `.gitignore` 且内容不同，合并时触发 `CONFLICT (add/add)`；用 `git checkout --ours .gitignore` 保留本地版本后重新提交并推送解决。

### 关键设计取舍

- **MVP 先选方案 A（`select_next_node`）而非自由求解 `solve_tsp`**：外层构造框架由后端掌控，LLM 只需专注于“下一步去哪”的打分直觉，大幅降低前期调试成本，也更贴合 EoH / AHD 的经典设定。
- **小规模直接传距离矩阵**：MVP 规模为 `N = 20~50`，对称矩阵占用极小，既方便贪心/启发式算法频繁查距离，又能保持代码简洁。

### 下一步

- 补上 `backend/pyproject.toml`（记录依赖并配置 `pythonpath = ["."]`）和基础 `README.md`。
- 开启下一阶段：`agent/loop.py`（接入 LLM API，跑通“生成 → 评测 → 反思迭代”闭环）。
