from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

import uvicorn

from .config import Settings
from .models import ArbitrationRequest, BatchArbitrationRequest
from .service import ArbitrationService


async def demo() -> None:
    cases_path = Path(__file__).resolve().parents[2] / "data" / "sample_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    service = ArbitrationService()
    for case in cases:
        result = await service.arbitrate(ArbitrationRequest(**case))
        print("\n" + "=" * 72)
        print(case["name"])
        print(result.verdict.model_dump_json(indent=2))


async def seed(count: int) -> None:
    cases_path = Path(__file__).resolve().parents[2] / "data" / "sample_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    service = ArbitrationService()
    items = [ArbitrationRequest(**cases[i % len(cases)]) for i in range(count)]
    result = await service.batch(
        BatchArbitrationRequest(items=items, max_concurrency=min(8, count))
    )
    print(f"Created {len(result.items)} arbitrations in {result.elapsed_ms:.0f} ms")


def main() -> None:
    parser = argparse.ArgumentParser(prog="arbitrator")
    sub = parser.add_subparsers(dest="command", required=True)

    serve_parser = sub.add_parser("serve")
    serve_parser.add_argument("--host", default=None)
    serve_parser.add_argument("--port", type=int, default=None)

    sub.add_parser("demo")

    seed_parser = sub.add_parser("seed-demo")
    seed_parser.add_argument("--count", type=int, default=20)

    args = parser.parse_args()
    settings = Settings()
    if args.command == "serve":
        uvicorn.run(
            "arbitrator.api:app",
            host=args.host or settings.host,
            port=args.port or settings.port,
            reload=False,
        )
    elif args.command == "seed-demo":
        asyncio.run(seed(args.count))
    else:
        asyncio.run(demo())


if __name__ == "__main__":
    main()
