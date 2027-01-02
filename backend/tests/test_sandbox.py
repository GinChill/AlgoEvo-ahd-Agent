import pytest

from app.agent.sandbox import run_tsp_heuristic
from app.problems.tsp import build_distance_matrix, generate_instance


@pytest.fixture
def sample_matrix():
    """给每个测试统一准备一份可复现的 10 城市距离矩阵。"""
    cities = generate_instance(num_cities=10, seed=42)
    return build_distance_matrix(cities)


def test_valid_nearest_neighbor(sample_matrix):
    """正常最近邻策略：应返回 ok=True、完整 10 城市路径和正数总距离。"""
    code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    return min(unvisited_cities, key=lambda city: distance_matrix[current_city][city])
"""
    res = run_tsp_heuristic(code, sample_matrix)
    assert res.ok is True
    assert res.error is None
    assert res.score is not None and res.score > 0
    assert res.tour is not None and len(res.tour) == 10
    assert set(res.tour) == set(range(10))


def test_timeout_infinite_loop(sample_matrix):
    """死循环代码：必须在超时后安全返回 ok=False，不能卡死。"""
    code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    while True:
        pass
"""
    res = run_tsp_heuristic(code, sample_matrix, timeout_s=0.5)
    assert res.ok is False
    assert res.error is not None and "超时" in res.error


def test_syntax_error(sample_matrix):
    """语法错误代码：应捕获报错并优雅返回 ok=False。"""
    code = "def select_next_node(broken syntax here"
    res = run_tsp_heuristic(code, sample_matrix)
    assert res.ok is False
    assert res.error is not None and "SyntaxError" in res.error


def test_missing_required_function(sample_matrix):
    """没按约定写 select_next_node 函数：应明确报错。"""
    code = """
def wrong_name(a, b, c):
    return b[0]
"""
    res = run_tsp_heuristic(code, sample_matrix)
    assert res.ok is False
    assert res.error is not None and "select_next_node" in res.error


def test_invalid_return_values(sample_matrix):
    """非法返回值：返回已访问城市或布尔值 True 都必须被拦住。"""
    already_visited = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    return current_city
"""
    res1 = run_tsp_heuristic(already_visited, sample_matrix)
    assert res1.ok is False

    bool_return = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    return True
"""
    res2 = run_tsp_heuristic(bool_return, sample_matrix)
    assert res2.ok is False


def test_print_spam_does_not_break_result_parsing(sample_matrix):
    """LLM 乱打 print() 时，依赖 RESULT_MARKER 依然能正确解析 JSON。"""
    code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    print("debug: 正在挑下一个城市...")
    return unvisited_cities[0]
"""
    res = run_tsp_heuristic(code, sample_matrix)
    assert res.ok is True
    assert res.score is not None and res.score > 0

def test_fake_marker_does_not_crash_parser(sample_matrix):
    """LLM 故意打印伪造暗号时，应跳过假暗号继续正常解析结果。"""
    code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    print("__ALGOEVO_RESULT__:bad")
    return unvisited_cities[0]
"""
    res = run_tsp_heuristic(code, sample_matrix)
    assert res.ok is True
    assert res.score is not None and res.score > 0

def test_mutating_distance_matrix_cannot_cheat_score(sample_matrix):
    """LLM 原地把距离矩阵全改成 0，主进程算出的真实分数仍不能为 0。"""
    cheat_code = """
def select_next_node(current_city, unvisited_cities, distance_matrix):
    for row in distance_matrix:
        for j in range(len(row)):
            row[j] = 0.0
    return unvisited_cities[0]
"""
    res = run_tsp_heuristic(cheat_code, sample_matrix)
    assert res.ok is True
    assert res.score is not None and res.score > 0