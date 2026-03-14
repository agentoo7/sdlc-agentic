#!/usr/bin/env python3
"""
BMAD Method V6 - CLI Entry Point

Usage:
    python -m bmad_workflow.cli --spec spec.md --project "My App"
    python -m bmad_workflow.cli --spec spec.md --project "My App" --no-phase4
    python -m bmad_workflow.cli --help
"""
import argparse
import asyncio
import sys
from pathlib import Path

from bmad_workflow.config import BMADConfig
from bmad_workflow.pipeline import BMADPipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="bmad-workflow",
        description="BMAD Method V6 — Full Pipeline (Python + Claude Agent SDK)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full pipeline from spec.md
  python -m bmad_workflow.cli --spec spec.md --project "AI Flashcard Builder"

  # Skip Phase 1 (already have product-brief.md)
  python -m bmad_workflow.cli --spec spec.md --no-phase1

  # Include UX design step
  python -m bmad_workflow.cli --spec spec.md --with-ux

        """,
    )

    parser.add_argument(
        "--spec",
        type=Path,
        default=Path("spec.md"),
        help="Input specification file (default: spec.md)",
    )
    parser.add_argument(
        "--project",
        default="my-project",
        help="Project name",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("."),
        help="Root directory for _bmad-output (default: current dir)",
    )
    parser.add_argument(
        "--model",
        default="claude-opus-4-5",
        help="Claude model to use",
    )
    parser.add_argument(
        "--proxy-url",
        default=None,
        help="API proxy base URL (e.g. http://localhost:8317 cho CLIProxyAPI)",
    )
    parser.add_argument(
        "--api-key",
        default="dummy-key",
        help="API key (mặc định 'dummy-key' khi dùng proxy)",
    )
    parser.add_argument(
        "--lang",
        default="Vietnamese",
        help="Communication language for agents",
    )

    # Mockup images (vision input for UX Designer + Architect)
    parser.add_argument(
        "--mockup",
        type=Path,
        nargs="+",
        default=[],
        metavar="IMAGE",
        help="Mockup image files (png/jpg/jpeg/webp/gif). Can specify multiple.",
    )
    parser.add_argument(
        "--mockup-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="Folder containing mockup images. All supported images are auto-loaded.",
    )

    # Phase toggles
    parser.add_argument("--no-phase1", action="store_true", help="Skip Phase 1 (Analysis)")
    parser.add_argument("--no-phase2", action="store_true", help="Skip Phase 2 (Planning)")
    parser.add_argument("--no-phase3", action="store_true", help="Skip Phase 3 (Solutioning)")
    parser.add_argument("--no-phase4", action="store_true", help="Skip Phase 4 (Implementation)")

    # Options
    parser.add_argument("--with-ux", action="store_true", help="Include UX design step")
    parser.add_argument("--no-review", action="store_true", help="Skip code review step")
    parser.add_argument("--no-readiness", action="store_true", help="Skip readiness gate check")
    parser.add_argument("--quiet", action="store_true", help="Reduce output verbosity")

    # Phase 5: App Runner
    parser.add_argument("--run-app", action="store_true",
                        help="Enable Phase 5: install deps, start servers, report URLs")
    parser.add_argument("--run-mode", default="auto", choices=["auto", "local", "docker"],
                        help="Run mode: auto (detect), local (host processes), docker (compose)")

    return parser.parse_args()


async def main():
    args = parse_args()

    # Validate input
    if not args.spec.exists():
        print(f"✗ Input file not found: {args.spec}")
        print(f"  Create a spec.md file describing your project, then run again.")
        sys.exit(1)

    # Build config
    config = BMADConfig(
        project_name=args.project,
        project_root=args.output_dir,
        model=args.model,
        api_base_url=args.proxy_url,
        api_key=args.api_key,
        mockup_files=args.mockup or [],
        mockup_dir=args.mockup_dir,
        yolo_mode=True,
        verbose=not args.quiet,
        run_phase1_analysis=not args.no_phase1,
        run_phase2_planning=not args.no_phase2,
        run_phase3_solutioning=not args.no_phase3,
        run_phase4_implementation=not args.no_phase4,
        create_ux_design=args.with_ux,
        run_code_review=not args.no_review,
        check_readiness=not args.no_readiness,
        communication_language=args.lang,
        run_app=args.run_app,
        run_mode=args.run_mode,
    )

    # Run pipeline
    pipeline = BMADPipeline(config)
    result = await pipeline.run(args.spec)

    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    asyncio.run(main())
