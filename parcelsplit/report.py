"""반복 평가와 브라우저용 정적 예제 데이터를 생성한다."""

import csv
import json
from dataclasses import asdict
from pathlib import Path
from statistics import mean

from .model import METHODS, PROFILES, compare, generate_order


def comparison_data(seed: int, profile: str, deadline: int | None = None) -> dict:
    order, warehouses = generate_order(seed, profile, deadline)
    return {
        "seed": seed,
        "profile": profile,
        "order": asdict(order),
        "warehouses": [asdict(w) for w in warehouses],
        "plans": [asdict(p) for p in compare(order, warehouses)],
    }


def benchmark(orders: int = 100, start_seed: int = 1000) -> tuple[list[dict], list[dict]]:
    if orders < 1:
        raise ValueError("반복 주문 수는 1 이상이어야 합니다.")
    rows, summary = [], []
    for profile in PROFILES:
        by_method = {method: [] for method in METHODS}
        for seed in range(start_seed, start_seed + orders):
            order, warehouses = generate_order(seed, profile)
            plans = compare(order, warehouses)
            best = plans[-1].total_cost
            for plan in plans:
                row = {
                    "profile": profile, "seed": seed, "method": plan.method,
                    "shipping_cost": plan.shipping_cost, "delay_cost": plan.delay_cost,
                    "total_cost": plan.total_cost, "parcels": plan.parcels,
                    "late_units": plan.late_units, "last_delivery_day": plan.last_delivery_day,
                    "gap_cost": plan.total_cost - best,
                    "regret_pct": round((plan.total_cost - best) / best * 100, 4) if best else 0,
                }
                rows.append(row)
                by_method[plan.method].append(row)
        for method, records in by_method.items():
            average = lambda key: round(mean(r[key] for r in records), 2)
            summary.append({
                "profile": profile, "method": method, "orders": len(records),
                "mean_shipping_cost": average("shipping_cost"),
                "mean_delay_cost": average("delay_cost"), "mean_total_cost": average("total_cost"),
                "mean_parcels": average("parcels"), "mean_regret_pct": average("regret_pct"),
                "optimal_share_pct": round(sum(r["gap_cost"] == 0 for r in records) / len(records) * 100, 2),
            })
    return rows, summary


def write_benchmark(directory: Path, orders: int, seed: int) -> list[dict]:
    rows, summary = benchmark(orders, seed)
    directory.mkdir(parents=True, exist_ok=True)
    for filename, records in (("runs.csv", rows), ("summary.csv", summary)):
        with (directory / filename).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
    (directory / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def write_demo(path: Path, seeds: int = 6) -> None:
    if not 1 <= seeds <= 50:
        raise ValueError("예제 시드 수는 1~50이어야 합니다.")
    data = {}
    for profile in PROFILES:
        for seed in range(42, 42 + seeds):
            for deadline in range(1, 6):
                data[f"{profile}:{seed}:{deadline}"] = comparison_data(seed, profile, deadline)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("window.PARCELSPLIT_DEMOS = " + json.dumps(
        data, ensure_ascii=False, separators=(",", ":")
    ) + ";\n", encoding="utf-8")
