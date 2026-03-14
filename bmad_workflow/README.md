# BMAD Method V6 — Python Workflow Engine

A Python implementation of the **Breakthrough Method for Agile AI-Driven Development (BMAD) V6**
full pipeline, powered by the Anthropic Claude API / Claude Agent SDK.

---

## Pipeline Overview

```
spec.md + mockups/
        │
        ▼
  ┌─────────────┐
  │ Orchestrator│  (BMADPipeline)
  └──────┬──────┘
         │
         ▼
  Phase 1: Analysis          Analyst Agent
         │                   → <project>/planning-artifacts/product-brief.md
         ▼
  Phase 2: Planning          PM Agent  (+UX Designer if --with-ux)
         │                   → PRD.md  (+ux-spec.md)
         ▼
  Phase 3: Solutioning       Architect Agent  →  architecture.md
         │                   SM Agent         →  epics.md + stories/
         ▼
  Phase 4: Implementation    Developer Agent  →  sprint-1-implementation.md
         │                   QA Agent         →  code-review.md
         ▼
  Phase 5: App Running       App Runner Agent →  run-report.md
         │                   (install + migrate + start servers)
         ▼
  <project-name>/            All artifacts in one named folder
```

Context passes forward — every agent reads all artifacts from previous phases before running.

---

## Output Structure

Output is organized under a folder named after your project:

```
ai-flashcard-builder/               ← project_name, lowercased + hyphenated
├── planning-artifacts/
│   ├── product-brief.md            ← Phase 1
│   ├── PRD.md                      ← Phase 2
│   ├── ux-spec.md                  ← Phase 2 (--with-ux only)
│   ├── architecture.md             ← Phase 3
│   ├── project-context.md          ← Phase 3 (auto-generated)
│   └── epics.md                    ← Phase 3
├── stories/
│   └── sprint-1-stories.md         ← Phase 3
├── implementation-artifacts/
│   ├── sprint-1-implementation.md  ← Phase 4
│   └── code-review.md              ← Phase 4
├── sprint-status.yaml              ← Phase 4
└── run-report.md                   ← Phase 5 (--run-app only)
```

---

## Installation

```bash
pip install anthropic pyyaml anyio

# Optional: full agentic loop with file/bash/web tools
pip install claude-agent-sdk
```

---

## Authentication

**Option A — Direct Anthropic API key:**
```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

**Option B — CLIProxyAPI (Claude Max subscription proxy):**
```bash
# Start your proxy on e.g. localhost:8317, then pass:
--proxy-url http://localhost:8317
```

No API key needed when using a proxy.

---

## Usage

### Minimal — full pipeline
```bash
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "AI Flashcard Builder"
```

### With CLIProxyAPI
```bash
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "AI Flashcard Builder" \
  --proxy-url http://localhost:8317
```

### Specify model (default: claude-opus-4-5)
```bash
# Use default (claude-opus-4-5)
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "Luxury Watch Shop" \
  --proxy-url http://localhost:8317

# Override to a different model
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "Luxury Watch Shop" \
  --model claude-sonnet-4-5 \
  --proxy-url http://localhost:8317
```

### With mockup images (Phase 2 + 3 use vision)
```bash
# Explicit files
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "AI Flashcard Builder" \
  --mockup screens/login.png screens/dashboard.png \
  --proxy-url http://localhost:8317

# Entire folder
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "AI Flashcard Builder" \
  --mockup-dir ./mockups \
  --proxy-url http://localhost:8317
```

### Include UX design step
```bash
python -m bmad_workflow.cli --spec spec.md --project "My App" --with-ux
```

### Run app after build (Phase 5)
```bash
# auto-detect: Docker if architecture.md says so, else local
python -m bmad_workflow.cli --spec spec.md --project "My App" --run-app

# force local
python -m bmad_workflow.cli --spec spec.md --project "My App" --run-app --run-mode local

# force Docker
python -m bmad_workflow.cli --spec spec.md --project "My App" --run-app --run-mode docker
```

### Skip phases
```bash
# Planning only (no implementation)
python -m bmad_workflow.cli --spec spec.md --project "My App" --no-phase4

# Skip analysis (product-brief.md already exists)
python -m bmad_workflow.cli --spec spec.md --project "My App" --no-phase1

# Only start the app (code already built)
python -m bmad_workflow.cli --spec spec.md --project "My App" \
  --no-phase1 --no-phase2 --no-phase3 --no-phase4 \
  --run-app --run-mode local
```

### Custom stack + language
```bash
python -m bmad_workflow.cli \
  --spec spec.md \
  --project "My App" \
  --stack "Vue + Django + MySQL" \
  --lang "English"
```

---

## All CLI Arguments

| Argument | Default | Description |
|---|---|---|
| `--spec` | `spec.md` | Input specification file |
| `--project` | `my-project` | Project name (also becomes output folder name) |
| `--output-dir` | `.` | Root directory (output goes into `<root>/<project-name>/`) |
| `--stack` | `React + FastAPI + PostgreSQL` | Tech stack for agent prompts |
| `--model` | `claude-sonnet-4-20250514` | Claude model |
| `--proxy-url` | `None` | API proxy URL (e.g. `http://localhost:8317`) |
| `--api-key` | `dummy-key` | API key (usually not needed with proxy) |
| `--lang` | `Vietnamese` | Agent communication language |
| `--mockup` | `[]` | Mockup image files (png/jpg/webp). Multiple allowed. |
| `--mockup-dir` | `None` | Folder of mockup images (all supported formats loaded) |
| `--no-phase1` | off | Skip Phase 1 (Analysis) |
| `--no-phase2` | off | Skip Phase 2 (Planning) |
| `--no-phase3` | off | Skip Phase 3 (Solutioning) |
| `--no-phase4` | off | Skip Phase 4 (Implementation) |
| `--with-ux` | off | Enable UX Designer agent in Phase 2 |
| `--no-review` | off | Disable QA code review in Phase 4 |
| `--no-readiness` | off | Skip readiness gate before Phase 3 |
| `--run-app` | off | Enable Phase 5: start the app after build |
| `--run-mode` | `auto` | `auto` / `local` / `docker` |
| `--quiet` | off | Suppress verbose agent output |

---

## Programmatic Usage

```python
import asyncio
from pathlib import Path
from bmad_workflow.config import BMADConfig
from bmad_workflow.pipeline import BMADPipeline

config = BMADConfig(
    project_name="AI Flashcard Builder",
    tech_stack="React + FastAPI + PostgreSQL",

    # Auth — pick one:
    api_base_url="http://localhost:8317",  # CLIProxyAPI
    api_key="dummy-key",
    # or: export ANTHROPIC_API_KEY and leave api_base_url=None

    # Mockups (Phase 2 + 3 vision input)
    mockup_dir=Path("./mockups"),
    # or: mockup_files=[Path("login.png"), Path("dashboard.png")]

    # Phase toggles
    create_ux_design=True,
    run_code_review=True,

    # Phase 5: App Runner
    run_app=True,
    run_mode="auto",  # "auto" | "local" | "docker"

    communication_language="English",
)

pipeline = BMADPipeline(config)
result = asyncio.run(pipeline.run(Path("spec.md")))

print(f"Success : {result.success}")
print(f"Duration: {result.total_duration:.1f}s")
print(f"Artifacts: {result.artifacts_generated}")
```

---

## Phase 5: App Runner Details

When `--run-app` is enabled, the App Runner Agent:

1. **Reads `architecture.md`** → asks AI to produce a run-plan (JSON) with install/start commands
2. **Decides Docker vs local** automatically:
   - Architecture mentions Docker/Compose → `docker compose up --build`
   - No container tooling → runs processes directly on host
   - Override anytime with `--run-mode local` or `--run-mode docker`
3. **Installs dependencies** (`npm install`, `pip install -r requirements.txt`, etc.)
4. **Runs DB migrations + seed** (`alembic upgrade head`, etc.)
5. **Starts servers** in background, polls health endpoints until ready
6. **Prints access info** to console and saves `run-report.md`:

```
═══════════════════════════════════════════════════════
  APP IS RUNNING — TEST IT NOW
═══════════════════════════════════════════════════════
  FRONTEND     → http://localhost:3000
  BACKEND      → http://localhost:8000
  API DOCS     → http://localhost:8000/docs

  TEST ACCOUNTS:
    [admin]  admin@test.com  /  admin123
    [user]   user@test.com   /  user123
═══════════════════════════════════════════════════════
  Full details → ai-flashcard-builder/run-report.md
═══════════════════════════════════════════════════════
```

---

## Extending with Custom Agents

```python
from bmad_workflow.agents.base import BaseAgent, AgentResult
import time

class SecurityAuditAgent(BaseAgent):

    @property
    def name(self): return "Security Auditor"

    @property
    def phase(self): return "Phase 4: Implementation"

    @property
    def system_prompt(self):
        return "You are a security expert. Review code for OWASP vulnerabilities."

    async def execute(self, input_file=None) -> AgentResult:
        start = time.time()
        context = self._build_context()
        result = await self.run_with_sdk(f"Audit this codebase:\n{context}")
        out = self._save_output(result, "security-audit.md")
        return AgentResult(
            self.name, self.phase,
            bool(result) and not result.startswith("ERROR"),
            out, result,
            duration_seconds=time.time() - start,
        )
```

---

## File Structure

```
bmad_workflow/
├── config.py              ← BMADConfig (all settings)
├── pipeline.py            ← BMADPipeline (orchestrator)
├── cli.py                 ← CLI entry point
├── __init__.py
├── agents/
│   ├── base.py            ← BaseAgent + SDK/vision/proxy call logic
│   ├── specialized.py     ← 8 agents: Analyst, PM, UX, Architect,
│   │                         SM, Dev, QA, AppRunner
│   └── __init__.py
├── requirements.txt
├── spec.md                ← Sample input
└── README.md
```

---

## Requirements

- Python 3.10+
- `anthropic >= 0.50.0`
- `pyyaml >= 6.0`
- `anyio >= 4.0`
- `claude-agent-sdk >= 0.1.0` *(optional — falls back to Messages API)*
- For Phase 5 Docker mode: Docker + Docker Compose installed
