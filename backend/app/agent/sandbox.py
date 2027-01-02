from dataclasses import dataclass
import json
import subprocess
import sys
import time
from app.problems.tsp import validate_tour

# 用特殊前缀标记最终结果行，防止 LLM 代码里的 print() 干扰 JSON 解析
RESULT_MARKER = "__ALGOEVO_RESULT__:"

# 这段脚本会在独立的子进程里运行
_RUNNER_SCRIPT = f"""
import json
import sys
import traceback

MARKER = {RESULT_MARKER!r}

def main():
    payload = json.loads(sys.stdin.read())
    code = payload["code"]
    dist_matrix = payload["distance_matrix"]
    start_city = payload.get("start_city", 0)
    n = len(dist_matrix)

    namespace = {{}}
    exec(code, namespace)

    fn = namespace.get("select_next_node")
    if not callable(fn):
        raise ValueError("代码中必须定义可调用函数 select_next_node(current_city, unvisited_cities, distance_matrix)")

    # 外层构造框架由我们掌控（方案 A）
    unvisited = [i for i in range(n) if i != start_city]
    tour = [start_city]
    current = start_city

    while unvisited:
        next_city = fn(current, list(unvisited), dist_matrix)
        if isinstance(next_city, bool) or not isinstance(next_city, int):
            raise ValueError(f"select_next_node 必须返回整数城市编号，当前返回: {{next_city!r}}")
        if next_city not in unvisited:
            raise ValueError(f"返回的下一个城市 {{next_city}} 不在未访问列表 {{unvisited}} 中")
        tour.append(next_city)
        unvisited.remove(next_city)
        current = next_city



    print(MARKER + json.dumps({{"ok": True, "tour": tour}}))

try:
    main()
except Exception as e:
    err_msg = f"{{type(e).__name__}}: {{e}}"
    print(MARKER + json.dumps({{"ok": False, "error": err_msg, "traceback": traceback.format_exc(limit=3)}}))
"""


@dataclass
class SandboxResult:
    ok: bool
    score: float | None = None
    tour: list[int] | None = None
    runtime_ms: float = 0.0
    error: str | None = None
    traceback: str | None = None


def run_tsp_heuristic(
    code: str,
    distance_matrix: list[list[float]],
    timeout_s: float = 2.0,
    start_city: int = 0,
) -> SandboxResult:
    """在独立子进程中安全执行 LLM 生成的 select_next_node 函数。"""
    payload = json.dumps(
        {
            "code": code,
            "distance_matrix": distance_matrix,
            "start_city": start_city,
        }
    )

    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            # -I 表示隔离模式，忽略环境变量和用户 site-packages 干扰
            [sys.executable, "-I", "-c", _RUNNER_SCRIPT],
            input=payload,
            text=True,
            capture_output=True,
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        elapsed = (time.perf_counter() - t0) * 1000
        return SandboxResult(
            ok=False,
            runtime_ms=round(elapsed, 2),
            error=f"执行超时（超过 {timeout_s} 秒），可能存在死循环或复杂度过高",
        )

    elapsed = round((time.perf_counter() - t0) * 1000, 2)

    # 从最后一行开始找标记，忽略 LLM 自己打印的调试信息
    for line in reversed(proc.stdout.splitlines()):
        if line.startswith(RESULT_MARKER):
            try:
                data = json.loads(line[len(RESULT_MARKER) :])
            except json.JSONDecodeError:
                continue
            if not isinstance(data, dict) or "ok" not in data:
                continue
            if data["ok"]:
                tour = data.get("tour")
                try:
                    validate_tour(tour, len(distance_matrix))
                except ValueError as e:
                    return SandboxResult(
                        ok=False,
                        runtime_ms=elapsed,
                        error=f"非法路径: {e}",
                    )
                n = len(distance_matrix)
                score = sum(
                    distance_matrix[tour[i]][tour[(i + 1) % n]]
                    for i in range(n)
                )
                return SandboxResult(
                    ok=True,
                    score=score,
                    tour=tour,
                    runtime_ms=elapsed,
                )
            return SandboxResult(
                ok=False,
                runtime_ms=elapsed,
                error=data.get("error"),
                traceback=data.get("traceback"),
            )
    
    # 如果子进程崩溃到连 try/except 都没来得及跑（比如语法级/底层错误）
    stderr = proc.stderr.strip() or "子进程未返回有效结果"
    return SandboxResult(ok=False, runtime_ms=elapsed, error=stderr)


if __name__ == "__main__":
    from app.problems.tsp import build_distance_matrix, generate_instance
    

    cities = generate_instance(num_cities=10, seed=42)
    matrix = build_distance_matrix(cities)
    good_code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    # 最经典的“最近邻”贪心策略
    return min(unvisited_cities, key=lambda city: distance_matrix[current_city][city])
"""
    loop_code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    while True:
        pass
"""
    bad_return_code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    return current_city  # 故意作弊：返回自己
"""


    print("1. 正常最近邻:", run_tsp_heuristic(good_code, matrix))
    print("2. 死循环测试:", run_tsp_heuristic(loop_code, matrix, timeout_s=1.0))
    print("3. 非法返回测试:", run_tsp_heuristic(bad_return_code, matrix))