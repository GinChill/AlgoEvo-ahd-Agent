import math
import random

# 用类型别名让代码一眼看懂：一个城市就是一个 (x, y) 坐标
Point = tuple[float, float]


def euclidean_distance(a: Point, b: Point) -> float:
    """计算两个二维坐标之间的欧氏距离。"""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def generate_instance(
    num_cities: int,
    seed: int = 42,
    coord_range: float = 100.0,
) -> list[Point]:
    """用独立随机种子生成一组可复现的 TSP 城市坐标。"""
    if num_cities < 3:
        raise ValueError(f"TSP 至少需要 3 个城市，当前收到: {num_cities}")

    # 使用独立的 Random 实例，避免污染全局随机状态
    rng = random.Random(seed)
    return [
        (rng.uniform(0, coord_range), rng.uniform(0, coord_range))
        for _ in range(num_cities)
    ]


def validate_tour(tour: list[int], num_cities: int) -> None:
    """检查路径是否为合法的 TSP 访问顺序，不合法则抛 ValueError。"""
    if not isinstance(tour, list):
        raise ValueError(f"路径必须是 list，当前是: {type(tour).__name__}")

    if len(tour) != num_cities:
        raise ValueError(f"路径长度必须为 {num_cities}，当前为 {len(tour)}")

    # 在 Python 中 bool 是 int 的子类，所以要额外排除 True/False
    if any(isinstance(i, bool) or not isinstance(i, int) for i in tour):
        raise ValueError("路径中的每个元素都必须是整数城市编号")

    # 一次性检查：有没有重复城市、有没有漏掉城市、有没有编号越界
    if set(tour) != set(range(num_cities)):
        raise ValueError("路径必须恰好包含 0 到 num_cities-1 的每个城市各一次")


def evaluate_tour(cities: list[Point], tour: list[int]) -> float:
    """校验路径合法性，并计算闭合回路的总长度。"""
    n = len(cities)
    if n < 3:
        raise ValueError(f"城市列表至少需要 3 个城市，当前收到: {n}")

    validate_tour(tour, n)

    total = 0.0
    for i in range(n):
        current_city = cities[tour[i]]
        next_city = cities[tour[(i + 1) % n]]  # 最后一个城市自动连回起点
        total += euclidean_distance(current_city, next_city)
    return total

def build_distance_matrix(cities: list[Point]) -> list[list[float]]:
    """预先计算 N x N 的对称距离矩阵（适合 MVP 规模：N <= 1000）。"""
    n = len(cities)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            d = euclidean_distance(cities[i], cities[j])
            matrix[i][j] = d
            matrix[j][i] = d
    return matrix

if __name__ == "__main__":
    cities = generate_instance(num_cities=5, seed=42)
    sample_tour = [0, 1, 2, 3, 4]
    print("城市坐标:", [(round(x, 1), round(y, 1)) for x, y in cities])
    print("顺序路径长度:", round(evaluate_tour(cities, sample_tour), 2))