from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agent.sandbox import run_tsp_heuristic
from app.problems.tsp import build_distance_matrix, generate_instance

app = FastAPI(title="AlgoEvo Agent API", version="0.1.0")

# 允许本地前端开发服务器跨域访问后端
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class EvaluateRequest(BaseModel):
    code: str = Field(..., description="包含 select_next_node 函数的 Python 代码")
    num_cities: int = Field(default=10, ge=3, le=100, description="城市数量（3~100）")
    seed: int = Field(default=42, description="随机种子，保证算例可复现")
    timeout_s: float = Field(default=2.0, gt=0, le=10.0, description="沙箱超时时间（秒）")


class EvaluateResponse(BaseModel):
    ok: bool
    score: float | None = None
    tour: list[int] | None = None
    runtime_ms: float
    error: str | None = None


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/evaluate", response_model=EvaluateResponse)
def evaluate_tsp_code(req: EvaluateRequest):
    cities = generate_instance(num_cities=req.num_cities, seed=req.seed)
    matrix = build_distance_matrix(cities)

    result = run_tsp_heuristic(
        code=req.code,
        distance_matrix=matrix,
        timeout_s=req.timeout_s,
    )
    return EvaluateResponse(
        ok=result.ok,
        score=result.score,
        tour=result.tour,
        runtime_ms=result.runtime_ms,
        error=result.error,
    )