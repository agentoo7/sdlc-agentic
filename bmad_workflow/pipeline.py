"""
BMAD Method V6 - Pipeline Orchestrator
Runs all 4 phases sequentially in YOLO (full-auto) mode.
Context passes forward: each phase reads outputs from the previous.
"""
import asyncio
import time
import yaml
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from bmad_workflow.config import BMADConfig
from bmad_workflow.agents.base import AgentResult
from bmad_workflow.events import EventType, BMADEvent
from bmad_workflow.agents.specialized import (
    AnalystAgent,
    PMAgent,
    UXDesignerAgent,
    ArchitectAgent,
    SMAgent,
    DevAgent,
    QAAgent,
    AppRunnerAgent,
)


@dataclass
class PhaseResult:
    """Result of running an entire phase."""
    phase_name: str
    success: bool
    agents_run: list[AgentResult] = field(default_factory=list)
    duration_seconds: float = 0.0
    skipped: bool = False


@dataclass
class PipelineResult:
    """Full pipeline run result."""
    project_name: str
    start_time: str
    end_time: str = ""
    total_duration: float = 0.0
    success: bool = True
    phases: list[PhaseResult] = field(default_factory=list)
    artifacts_generated: list[str] = field(default_factory=list)


class BMADPipeline:
    """
    BMAD Method V6 - Full Pipeline Orchestrator.

    Runs 4 phases sequentially:
      Phase 1: Analysis    → product-brief.md
      Phase 2: Planning    → PRD.md, ux-spec.md (optional)
      Phase 3: Solutioning → architecture.md, project-context.md, epics.md
      Phase 4: Implementation → sprint-1-stories.md, implementation, code-review

    Each phase reads artifacts from all previous phases (progressive context).
    """

    def __init__(self, config: BMADConfig):
        self.config = config
        self.config.ensure_dirs()
        self.pipeline_result = PipelineResult(
            project_name=config.project_name,
            start_time=datetime.now().isoformat(),
        )

    def _log(self, msg: str, level: str = "INFO"):
        icons = {"INFO": "→", "SUCCESS": "✓", "WARN": "⚠", "ERROR": "✗", "PHASE": "═"}
        icon = icons.get(level, "·")
        print(f"{icon} {msg}")

    def _log_phase(self, phase_name: str):
        print(f"\n{'═' * 55}")
        print(f"  {phase_name}")
        print(f"{'═' * 55}")

    async def _run_agent(self, agent, input_file: Optional[Path] = None) -> AgentResult:
        """Run a single agent and log results."""
        bus = self.config.event_bus
        self._log(f"Running {agent.name} agent...")

        # Emit agent.start
        if bus:
            bus.emit_agent_start(agent.name, agent.phase)

        try:
            result = await agent.execute(input_file)
        except Exception as e:
            if bus:
                bus.emit_agent_error(agent.name, agent.phase, str(e), e)
            raise

        status = "SUCCESS" if result.success else "ERROR"
        self._log(
            f"{agent.name} → {result.output_file.name if result.output_file else 'no output'} "
            f"({result.duration_seconds:.1f}s)",
            level=status,
        )

        # Emit agent.end
        if bus:
            bus.emit_agent_end(
                agent.name, agent.phase, result.success,
                result.duration_seconds, result.output_file,
            )

        # Emit artifact.handoff if agent produced a file
        if bus and result.output_file:
            # Determine which agents come after this one (simplified)
            bus.emit_artifact_handoff(
                from_agent=agent.name,
                phase=agent.phase,
                artifact_file=result.output_file,
                to_agents=["next agent in pipeline"],
            )

        return result

    # ------------------------------------------------------------------
    # Phase runners
    # ------------------------------------------------------------------

    async def run_phase1(self, input_file: Path) -> PhaseResult:
        """Phase 1: Analysis — Analyst explores problem space."""
        self._log_phase("PHASE 1: ANALYSIS")
        start = time.time()

        bus = self.config.event_bus
        if bus: bus.emit_phase_start("Phase 1: Analysis")

        if not self.config.run_phase1_analysis:
            self._log("Phase 1 skipped (disabled in config)", "WARN")
            if bus: bus.emit_phase_end("Phase 1: Analysis", True, 0, skipped=True)
            return PhaseResult("Phase 1: Analysis", True, skipped=True)

        analyst = AnalystAgent(self.config)
        result = await self._run_agent(analyst, input_file)

        phase_result = PhaseResult(
            phase_name="Phase 1: Analysis",
            success=result.success,
            agents_run=[result],
            duration_seconds=time.time() - start,
        )
        if bus: bus.emit_phase_end("Phase 1: Analysis", phase_result.success, phase_result.duration_seconds)
        return phase_result

    async def run_phase2(self) -> PhaseResult:
        """Phase 2: Planning — PM creates PRD, UX designer creates spec."""
        self._log_phase("PHASE 2: PLANNING")
        start = time.time()

        if not self.config.run_phase2_planning:
            self._log("Phase 2 skipped (disabled in config)", "WARN")
            return PhaseResult("Phase 2: Planning", True, skipped=True)

        results = []
        pm = PMAgent(self.config)
        pm_result = await self._run_agent(pm)
        results.append(pm_result)

        if self.config.create_ux_design:
            ux = UXDesignerAgent(self.config)
            ux_result = await self._run_agent(ux)
            results.append(ux_result)

        success = all(r.success for r in results)
        return PhaseResult(
            phase_name="Phase 2: Planning",
            success=success,
            agents_run=results,
            duration_seconds=time.time() - start,
        )

    async def run_phase3(self) -> PhaseResult:
        """Phase 3: Solutioning — Architect + SM create implementation plan."""
        self._log_phase("PHASE 3: SOLUTIONING")
        start = time.time()

        if not self.config.run_phase3_solutioning:
            self._log("Phase 3 skipped (disabled in config)", "WARN")
            return PhaseResult("Phase 3: Solutioning", True, skipped=True)

        results = []

        # Readiness check before architecture
        if self.config.check_readiness:
            self._log("Running implementation readiness check...")
            passed = await self._check_readiness()
            if not passed:
                self._log("Readiness check: CONCERNS found (continuing in YOLO mode)", "WARN")

        # Architect
        architect = ArchitectAgent(self.config)
        arch_result = await self._run_agent(architect)
        results.append(arch_result)

        # Scrum Master creates epics and stories
        sm = SMAgent(self.config)
        sm_result = await self._run_agent(sm)
        results.append(sm_result)

        success = all(r.success for r in results)
        return PhaseResult(
            phase_name="Phase 3: Solutioning",
            success=success,
            agents_run=results,
            duration_seconds=time.time() - start,
        )

    async def run_phase4(self) -> PhaseResult:
        """Phase 4: Implementation — Dev implements, QA reviews."""
        self._log_phase("PHASE 4: IMPLEMENTATION")
        start = time.time()

        if not self.config.run_phase4_implementation:
            self._log("Phase 4 skipped (disabled in config)", "WARN")
            return PhaseResult("Phase 4: Implementation", True, skipped=True)

        results = []

        # Developer implements stories
        dev = DevAgent(self.config)
        dev_result = await self._run_agent(dev)
        results.append(dev_result)

        # QA reviews (optional but default on)
        if self.config.run_code_review:
            qa = QAAgent(self.config)
            qa_result = await self._run_agent(qa)
            results.append(qa_result)

        # Generate sprint status
        await self._generate_sprint_status(results)

        success = all(r.success for r in results)
        return PhaseResult(
            phase_name="Phase 4: Implementation",
            success=success,
            agents_run=results,
            duration_seconds=time.time() - start,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    async def _check_readiness(self) -> bool:
        """Simple readiness gate — checks that required artifacts exist."""
        required = ["product-brief.md", "PRD.md"]
        missing = [
            f for f in required
            if not (self.config.planning_dir / f).exists()
        ]
        if missing:
            self._log(f"Missing artifacts: {missing}", "WARN")
            return False
        self._log("Readiness check passed ✓", "SUCCESS")
        return True

    async def _generate_sprint_status(self, results: list[AgentResult]):
        """Generate sprint-status.yaml from Phase 4 results."""
        stories_file = self.config.output_dir / "stories" / "sprint-1-stories.md"
        stories_content = stories_file.read_text() if stories_file.exists() else ""

        status = {
            "sprint": 1,
            "project": self.config.project_name,
            "generated_at": datetime.now().isoformat(),
            "status": "completed" if all(r.success for r in results) else "issues",
            "agents_run": [r.agent_name for r in results],
            "artifacts": [
                str(r.output_file.name) for r in results if r.output_file
            ],
        }

        status_file = self.config.output_dir / "sprint-status.yaml"
        with open(status_file, "w") as f:
            yaml.dump(status, f, default_flow_style=False, allow_unicode=True)
        self._log(f"Sprint status → sprint-status.yaml", "SUCCESS")

    async def run_phase5(self) -> PhaseResult:
        """Phase 5: App Runner — install, migrate, start servers, report URLs."""
        self._log_phase("PHASE 5: APP RUNNING")
        start = time.time()

        if not self.config.run_app:
            self._log("Phase 5 skipped (set run_app=True to enable)", "WARN")
            return PhaseResult("Phase 5: App Running", True, skipped=True)

        runner = AppRunnerAgent(self.config)
        result = await self._run_agent(runner)

        return PhaseResult(
            phase_name="Phase 5: App Running",
            success=result.success,
            agents_run=[result],
            duration_seconds=time.time() - start,
        )

    def _collect_artifacts(self) -> list[str]:
        """List all generated artifact files."""
        artifacts = []
        for path in sorted(self.config.output_dir.rglob("*.md")):
            artifacts.append(str(path.relative_to(self.config.output_dir)))
        for path in sorted(self.config.output_dir.rglob("*.yaml")):
            artifacts.append(str(path.relative_to(self.config.output_dir)))
        return artifacts

    def _print_summary(self, result: PipelineResult):
        """Print final pipeline summary."""
        print(f"\n{'═' * 55}")
        print("  PIPELINE SUMMARY")
        print(f"{'═' * 55}")
        print(f"  Project     : {result.project_name}")
        print(f"  Status      : {'✓ SUCCESS' if result.success else '✗ FAILED'}")
        print(f"  Duration    : {result.total_duration:.1f}s")
        print(f"  Artifacts   : {len(result.artifacts_generated)} files")
        print()

        for phase in result.phases:
            icon = "✓" if phase.success else ("↷" if phase.skipped else "✗")
            print(f"  {icon} {phase.phase_name} ({phase.duration_seconds:.1f}s)")
            for agent_result in phase.agents_run:
                fname = agent_result.output_file.name if agent_result.output_file else "-"
                print(f"      · {agent_result.agent_name:15} → {fname}")

        print()
        print("  Generated artifacts:")
        for artifact in result.artifacts_generated:
            print(f"    · {artifact}")
        print(f"{'═' * 55}\n")

    # ------------------------------------------------------------------
    # Main entry point
    # ------------------------------------------------------------------

    async def run(self, input_file: Path) -> PipelineResult:
        """
        Run the full BMAD pipeline (YOLO mode — all phases, no pauses).

        Args:
            input_file: Path to spec.md or project brief

        Returns:
            PipelineResult with all phase outcomes and artifact list
        """
        pipeline_start = time.time()
        print(f"\n{'═' * 55}")
        print(f"  BMAD METHOD V6 — FULL PIPELINE")
        print(f"  Project: {self.config.project_name}")
        print(f"  Mode: YOLO (full auto)")
        print(f"")
        print(f"{'═' * 55}")

        phases = []

        try:
            # Phase 1: Analysis
            p1 = await self.run_phase1(input_file)
            phases.append(p1)
            if not p1.success and not p1.skipped:
                self._log("Phase 1 failed — aborting pipeline", "ERROR")
                raise RuntimeError("Phase 1 failed")

            # Phase 2: Planning
            p2 = await self.run_phase2()
            phases.append(p2)
            if not p2.success and not p2.skipped:
                self._log("Phase 2 failed — aborting pipeline", "ERROR")
                raise RuntimeError("Phase 2 failed")

            # Phase 3: Solutioning
            p3 = await self.run_phase3()
            phases.append(p3)
            if not p3.success and not p3.skipped:
                self._log("Phase 3 failed — aborting pipeline", "ERROR")
                raise RuntimeError("Phase 3 failed")

            # Phase 4: Implementation
            p4 = await self.run_phase4()
            phases.append(p4)

            # Phase 5: App Runner (optional)
            p5 = await self.run_phase5()
            phases.append(p5)

            success = all(
                (p.success or p.skipped) for p in phases
            )

        except RuntimeError as e:
            self._log(str(e), "ERROR")
            success = False

        end_time = datetime.now().isoformat()
        total_duration = time.time() - pipeline_start
        artifacts = self._collect_artifacts()

        self.pipeline_result.end_time = end_time
        self.pipeline_result.total_duration = total_duration
        self.pipeline_result.success = success
        self.pipeline_result.phases = phases
        self.pipeline_result.artifacts_generated = artifacts

        self._print_summary(self.pipeline_result)
        return self.pipeline_result
