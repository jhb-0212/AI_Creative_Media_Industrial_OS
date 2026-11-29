"""连接池预算校验：把「每进程 6 个域池」显式算进 PG max_connections。

为什么需要独立脚本
------------------
`pool_size / max_overflow` 是每池参数，但一个 API 进程会创建 6 个域池。
只用「单池上限 × 副本数」估容量，会把实际上限少算 6 倍；这类错误不会让
任何单测变红，只会在压测/生产高峰以「连接被拒」的形式出现。本脚本把
部署拓扑（副本数）、每进程池数与 PG 上限放在同一个公式里，失败即退出。

用法：
    python scripts/check_db_pool_budget.py --replicas 1 --max-connections 300
    python scripts/check_db_pool_budget.py --replicas 3 --max-connections 300 \
        --pool-size 5 --max-overflow 10

默认读取 Settings（DB_POOL_SIZE / DB_MAX_OVERFLOW）；命令行参数用于压测前
模拟不同配置，不修改环境。
"""

from __future__ import annotations

import argparse
import sys

from packages.shared.config import Settings

#: API 进程创建的域连接池数量：project / asset / production / budget / qc / outbox_ops。
#: 新增一个 create_*_engine 时必须同步这里；`tests/unit/test_db_pool_budget.py`
#: 用源码扫描守住「新增池没被算进预算」。
API_POOL_COUNT = 6


def compute_budget(
    *,
    pool_size: int,
    max_overflow: int,
    replicas: int,
    max_connections: int,
    reserve: int,
) -> dict[str, int]:
    """返回预算明细；不满足时由调用方决定退出。"""
    if pool_size <= 0 or max_overflow < 0:
        raise ValueError("pool_size 必须为正，max_overflow 不能为负")
    if replicas <= 0:
        raise ValueError("replicas 必须为正")
    if max_connections <= 0:
        raise ValueError("max_connections 必须为正")
    per_pool = pool_size + max_overflow
    per_process = API_POOL_COUNT * per_pool
    total = per_process * replicas
    headroom = max_connections - reserve - total
    return {
        "pool_size": pool_size,
        "max_overflow": max_overflow,
        "per_pool": per_pool,
        "api_pool_count": API_POOL_COUNT,
        "per_process": per_process,
        "replicas": replicas,
        "total": total,
        "reserve": reserve,
        "max_connections": max_connections,
        "headroom": headroom,
    }


def main(argv: list[str] | None = None) -> int:
    settings = Settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool-size", type=int, default=settings.db_pool_size)
    parser.add_argument("--max-overflow", type=int, default=settings.db_max_overflow)
    parser.add_argument("--replicas", type=int, default=1)
    parser.add_argument("--max-connections", type=int, default=300)
    parser.add_argument(
        "--reserve",
        type=int,
        default=30,
        help="给迁移/运维/其它 Worker 进程预留的连接数（默认 30）",
    )
    args = parser.parse_args(argv)

    try:
        budget = compute_budget(
            pool_size=args.pool_size,
            max_overflow=args.max_overflow,
            replicas=args.replicas,
            max_connections=args.max_connections,
            reserve=args.reserve,
        )
    except ValueError as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    print(
        "[INFO] 连接池预算："
        f"每池 {budget['per_pool']}，每进程 {budget['api_pool_count']} 池 = "
        f"{budget['per_process']}，{budget['replicas']} 副本 = {budget['total']}；"
        f"PG max_connections={budget['max_connections']}，预留 {budget['reserve']}"
    )
    if budget["headroom"] < 0:
        print(
            "[FAIL] 预算超限："
            f"需要 {budget['total']} + 预留 {budget['reserve']} > "
            f"max_connections {budget['max_connections']}（缺口 {-budget['headroom']}）。"
            "下调 DB_POOL_SIZE / DB_MAX_OVERFLOW，或引入 PgBouncer/提高上限；"
            "不得依赖 max_overflow 的瞬时超卖。",
            file=sys.stderr,
        )
        return 1
    print(f"[PASS] 余量 {budget['headroom']} 条连接")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
