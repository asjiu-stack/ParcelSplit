"""명령줄 실행과 정적 대시보드 미리보기."""

import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .model import PROFILES
from .report import comparison_data, write_benchmark, write_demo

WEB = Path(__file__).resolve().parent.parent / "web"


def main() -> None:
    parser = argparse.ArgumentParser(description="ParcelSplit 주문 분할 실험")
    commands = parser.add_subparsers(dest="command", required=True)
    compare = commands.add_parser("compare", help="단일 주문의 세 전략을 JSON으로 출력")
    compare.add_argument("--seed", type=int, default=42)
    compare.add_argument("--profile", choices=PROFILES, default="balanced")
    compare.add_argument("--deadline", type=int)
    bench = commands.add_parser("benchmark", help="반복 실험 CSV와 JSON 저장")
    bench.add_argument("--orders", type=int, default=100)
    bench.add_argument("--seed", type=int, default=1000)
    bench.add_argument("--output", type=Path, default=Path("results"))
    demo = commands.add_parser("demo", help="대시보드 예제 데이터 생성")
    demo.add_argument("--seeds", type=int, default=6)
    demo.add_argument("--output", type=Path, default=WEB / "demo-data.js")
    serve = commands.add_parser("serve", help="대시보드 미리보기")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        if args.command == "compare":
            print(json.dumps(comparison_data(args.seed, args.profile, args.deadline), ensure_ascii=False, indent=2))
        elif args.command == "benchmark":
            print(json.dumps(write_benchmark(args.output, args.orders, args.seed), ensure_ascii=False, indent=2))
        elif args.command == "demo":
            write_demo(args.output, args.seeds)
            print(f"예제 데이터 저장 완료 · {args.output}")
        else:
            handler = partial(SimpleHTTPRequestHandler, directory=str(WEB))
            with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
                print(f"ParcelSplit: http://127.0.0.1:{server.server_address[1]}", flush=True)
                try:
                    server.serve_forever()
                except KeyboardInterrupt:
                    pass
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
