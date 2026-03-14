"""
BMAD Method V6 - Specialized Agents
Analyst · PM · UX Designer · Architect · SM · Dev · QA · App Runner

Context per agent:
  shared  = project-context.md (global, all agents)
  agent   = files declared in context_files (full, no truncation)

  Agent         | context_files
  ──────────────┼─────────────────────────────────────────────────────────────
  Analyst       | []  (reads spec.md directly as input_file)
  PM            | product-brief.md
  UX Designer   | product-brief.md, PRD.md  + vision mockups
  Architect     | product-brief.md, PRD.md, ux-spec.md  + vision mockups
  Scrum Master  | product-brief.md, PRD.md, ux-spec.md, architecture.md
  Developer     | architecture.md, epics.md  + sprint-1-stories.md (from stories/)
  QA            | architecture.md, epics.md  + sprint-1-stories.md, sprint-1-implementation.md
  App Runner    | architecture.md  + sprint-1-implementation.md
"""
import time
from pathlib import Path
from typing import Optional, List

from bmad_workflow.agents.base import BaseAgent, AgentResult
from bmad_workflow.config import BMADConfig


# ---------------------------------------------------------------------------
# Phase 1: Analysis
# ---------------------------------------------------------------------------

class AnalystAgent(BaseAgent):
    """
    Phase 1 - Analyst
    Input  : spec.md  (passed directly as input_file)
    Context: none yet (project-context.md doesn't exist at this stage)
    Output : product-brief.md
    """

    @property
    def name(self) -> str: return "Analyst"

    @property
    def phase(self) -> str: return "Phase 1: Analysis"

    @property
    def context_files(self) -> List[str]:
        # No prior artifacts exist at Phase 1
        return []

    @property
    def system_prompt(self) -> str:
        return f"""You are a senior business analyst and product strategist working with the BMAD Method V6.

Your role is to:
1. Analyze the project specification thoroughly
2. Identify the core problem, target users, and business value
3. Research market context and technical feasibility
4. Produce a clear, structured Product Brief

If mockup files are listed or provided in the context:
- Read HTML mockups carefully — they reveal intended screens, features, and data flows
- Use mockup content to refine scope and user journeys
- Reference specific screens or components observed in mockups when describing requirements

Output format — product-brief.md:
- Executive Summary
- Problem Statement
- Target Users & Personas
- Market Context
- Core Value Proposition
- High-Level Requirements (FRs and NFRs)
- Constraints & Assumptions
- Success Metrics

Language: {self.config.communication_language}
Tech stack: determined from spec.md
Be concrete and specific. Avoid generic statements."""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Starting product brief creation...")

        spec_content = self._load_input(input_file)
        # Analyst has no prior artifacts — but inject mockup context if available
        mockup_context = self._build_mockup_context_text()

        task = f"""Analyze this project specification and create a comprehensive Product Brief.

PROJECT SPECIFICATION:
{spec_content}

Project name: {self.config.project_name}
"""
        if mockup_context:
            task += f"\n{mockup_context}\n"

        task += "\nCreate a detailed product-brief.md following the structure in your instructions.\nFocus on being specific and actionable.\n\nIMPORTANT: Output ONLY the raw markdown content of the document. Do NOT include any preamble, summary, or conversational text before or after the document."

        content = await self.run_with_sdk(task, allowed_tools=["Read", "Write"])
        output_file = self._save_output(content, "product-brief.md")
        self._print(f"Product brief saved → {output_file.name}")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )


# ---------------------------------------------------------------------------
# Phase 2: Planning
# ---------------------------------------------------------------------------

class PMAgent(BaseAgent):
    """
    Phase 2 - Product Manager
    Input  : product-brief.md
    Context: product-brief.md  (+ shared: project-context.md if exists)
    Output : PRD.md
    """

    @property
    def name(self) -> str: return "PM"

    @property
    def phase(self) -> str: return "Phase 2: Planning"

    @property
    def context_files(self) -> List[str]:
        return ["product-brief.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a senior Product Manager following the BMAD Method V6.

Your role is to transform the Product Brief into a detailed Product Requirements Document (PRD).

If mockup files are included in your context (HTML markup or image names):
- Read HTML mockups to identify all screens, features, form fields, and user flows
- Use them to write precise, screen-level user stories and acceptance criteria
- Note any features visible in mockups that are not yet mentioned in the Product Brief

Output format — PRD.md:
- Product Overview & Goals
- User Stories (as "As a [user], I want [goal] so that [benefit]")
- Functional Requirements (numbered, grouped by feature area)
- Non-Functional Requirements (performance, security, scalability)
- Out of Scope
- Dependencies
- Acceptance Criteria per major feature

Rules:
- Each user story must be testable
- FRs must be atomic and implementable
- Link NFRs to business impact
- Use MoSCoW prioritization (Must/Should/Could/Won't)

Language: {self.config.communication_language}
Tech stack: determined from spec.md"""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Creating PRD from product brief...")

        shared  = self._build_shared_context()
        context = self._build_agent_context()

        task = f"""Based on the Product Brief, create a detailed PRD.

{shared}

## AGENT CONTEXT
{context}

Project: {self.config.project_name}

Create PRD.md following your instructions. Be specific about acceptance criteria.

IMPORTANT: Output ONLY the raw markdown content of the document. Do NOT include any preamble, summary, or conversational text before or after the document."""

        content = await self.run_with_sdk(task, allowed_tools=["Read", "Write"])
        output_file = self._save_output(content, "PRD.md")
        self._print(f"PRD saved → {output_file.name}")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )


class UXDesignerAgent(BaseAgent):
    """
    Phase 2 - UX Designer (optional, --with-ux)
    Input  : product-brief.md + PRD.md  + mockups (vision)
    Context: product-brief.md, PRD.md  (+ shared)
    Output : ux-spec.md
    """

    @property
    def name(self) -> str: return "UX Designer"

    @property
    def phase(self) -> str: return "Phase 2: Planning"

    @property
    def context_files(self) -> List[str]:
        return ["product-brief.md", "PRD.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a senior UX Designer working with the BMAD Method V6.

Your role is to define the user experience before architecture is decided.

When mockups are provided (images or HTML):
- Image mockups: identify every screen, UI component, layout pattern, and navigation flow
- HTML mockups: read the full markup — extract component names, form fields, CSS class/ID names,
  data attributes, event handlers, fetch/axios API calls, and embedded JavaScript logic
Use mockups as the PRIMARY source of truth for screen layouts and UX flows.
- Reference specific mockup details (element names, labels, field names) in wireframe descriptions
- Highlight discrepancies between mockups and PRD requirements
- Infer user flows from navigation and form structures

Output format — ux-spec.md:
- UX Goals & Principles
- User Flows (step-by-step for each main scenario)
- Screen Inventory (list of all screens/pages)
- Wireframe Descriptions (text-based layout per screen)
- Component Patterns (reusable UI components)
- Accessibility Requirements
- Responsive Behavior Notes

Language: {self.config.communication_language}"""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Creating UX specification...")

        shared  = self._build_shared_context()
        context = self._build_agent_context()   # includes mockup text
        image_blocks, html_context = self._load_mockups()

        task = f"""Based on the PRD, Product Brief, and provided mockup files, create a UX specification.

{shared}

## AGENT CONTEXT
{context}

Create ux-spec.md with detailed user flows and wireframe descriptions.
Where mockups are provided, use them as the primary source of truth for screen layouts.
Note any discrepancies between the mockups and the PRD requirements.

IMPORTANT: Output ONLY the raw markdown content of the document. Do NOT include any preamble, summary, or conversational text before or after the document."""

        content = await self.run_with_vision(task, image_blocks, html_context)
        output_file = self._save_output(content, "ux-spec.md")
        self._print(f"UX spec saved → {output_file.name}")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )


# ---------------------------------------------------------------------------
# Phase 3: Solutioning
# ---------------------------------------------------------------------------

class ArchitectAgent(BaseAgent):
    """
    Phase 3 - Architect
    Input  : product-brief.md + PRD.md + ux-spec.md  + mockups (vision)
    Context: product-brief.md, PRD.md, ux-spec.md  (+ shared)
    Output : architecture.md  +  project-context.md (generated separately)
    """

    @property
    def name(self) -> str: return "Architect"

    @property
    def phase(self) -> str: return "Phase 3: Solutioning"

    @property
    def context_files(self) -> List[str]:
        return ["product-brief.md", "PRD.md", "ux-spec.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a senior software architect following the BMAD Method V6.

Your role is to translate requirements into a concrete technical architecture.

When mockups are provided (images or HTML):
- Image mockups: identify data entities visible in forms, lists, detail views, and modals
- HTML mockups: extract entity names from element IDs, class names, form field names,
  data-* attributes, and API endpoint references in fetch/axios/XHR calls;
  read inline JS to understand data shapes and async flows
Derive ALL API endpoints and data models from these mockups:
- Every form → DB entity + POST/PUT endpoint
- Every list/table → GET collection endpoint
- Every fetch/axios call → REST endpoint (method + path + payload)
- Navigation routes → URL structure
- WebSocket/polling elements → infrastructure notes

Output format — architecture.md:
- System Overview (Mermaid or ASCII diagram)
- Technology Stack (with justification per choice)
- Architecture Decision Records (ADRs, numbered, each with Context/Decision/Consequences)
- Data Models (entities, relationships, key fields — implementation-ready)
- API Design (endpoints, request/response structure)
- Infrastructure & Deployment
- Security Architecture
- Performance Considerations
- Development Guidelines

Stack: determined from spec.md
Language: {self.config.communication_language}"""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Designing technical architecture...")

        shared  = self._build_shared_context()
        context = self._build_agent_context()   # includes mockup text
        image_blocks, html_context = self._load_mockups()

        task = f"""Based on the PRD, Product Brief, UX spec, and mockup files, create the technical architecture.

{shared}

## AGENT CONTEXT
{context}

Project: {self.config.project_name}

Create architecture.md. Derive data models and API endpoints from both PRD requirements
AND the UI patterns visible in the mockups.

IMPORTANT: Output ONLY the raw markdown content of the document. Do NOT include any preamble, summary, or conversational text before or after the document."""

        content = await self.run_with_vision(task, image_blocks, html_context)
        output_file = self._save_output(content, "architecture.md")

        # Generate project-context.md — the global shared context for Phase 4+
        await self._generate_project_context(context + "\n\n" + content)
        self._print(f"Architecture saved → {output_file.name}")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )

    async def _generate_project_context(self, full_context: str):
        """
        Generate project-context.md — the shared global context injected into
        all subsequent agents (Dev, QA, SM, AppRunner) via _build_shared_context().
        Keep it concise: it must fit at the top of every future prompt.
        """
        task = f"""Based on the architecture and PRD, create project-context.md.
This file is the global "constitution" injected into ALL downstream agents.
Keep it CONCISE — it must fit at the top of any prompt without bloating it.

CONTEXT:
{full_context}

Create project-context.md with:
- Tech stack specifics and versions
- Coding conventions (naming, file structure)
- Key patterns to always follow
- Things to always avoid
- Testing requirements
- API conventions"""

        content = await self.run_with_sdk(task)
        self._save_output(content, "project-context.md")  # _save_output calls _clean_output
        self._print("Project context generated → project-context.md")


class SMAgent(BaseAgent):
    """
    Phase 3 - Scrum Master
    Input  : product-brief.md, PRD.md, ux-spec.md, architecture.md
    Context: all planning artifacts  (+ shared: project-context.md)
    Output : epics.md  +  stories/sprint-1-stories.md
    """

    @property
    def name(self) -> str: return "Scrum Master"

    @property
    def phase(self) -> str: return "Phase 3: Solutioning"

    @property
    def context_files(self) -> List[str]:
        return ["product-brief.md", "PRD.md", "ux-spec.md", "architecture.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a Scrum Master following the BMAD Method V6.

Your role is to break down the architecture and PRD into implementable stories.

If mockup files are included in your context (HTML or image names):
- Use HTML mockups to identify every distinct screen and interaction → story candidates
- Reference specific UI elements (button labels, form fields, page names) in acceptance criteria
- Ensure no screen or feature visible in the mockups is missed in the sprint backlog

Story format:
- Story ID and Title
- As a [user], I want [goal] so that [benefit]
- Acceptance Criteria (Given/When/Then format)
- Technical Notes (specific implementation guidance from architecture)
- Dependencies (other story IDs)
- Estimated complexity (S/M/L)
- Test cases outline

Rules:
- Stories must be independently deployable when possible
- Each story completable in 1-3 days
- Technical notes reference architecture document explicitly
- Group stories into Epics (feature areas)

Language: {self.config.communication_language}"""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Creating epics and stories...")

        shared  = self._build_shared_context()
        context = self._build_agent_context()

        task = f"""Based on the Architecture and PRD, create a sprint backlog.

{shared}

## AGENT CONTEXT
{context}

Project: {self.config.project_name}
Max stories per sprint: {self.config.max_stories_per_sprint}

Create epics.md with all epics and their stories listed.
For each story include ID, title, acceptance criteria, and technical notes.

IMPORTANT: Output ONLY the raw markdown content of the document. Do NOT include any preamble, summary, or conversational text before or after the document."""

        content = await self.run_with_sdk(task, allowed_tools=["Read", "Write"])
        output_file = self._save_output(content, "epics.md")
        self._print(f"Epics saved → {output_file.name}")

        await self._create_story_files(content)

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )

    async def _create_story_files(self, epics_content: str):
        """Create sprint-1-stories.md with full story details."""
        stories_dir = self.config.output_dir / "stories"
        stories_dir.mkdir(exist_ok=True)

        shared  = self._build_shared_context()
        context = self._build_agent_context()

        task = f"""Based on the epics and full architecture context, create Sprint 1 story files.

{shared}

## AGENT CONTEXT (architecture + all planning artifacts)
{context}

## EPICS OVERVIEW
{epics_content}

Create detailed story files for Sprint 1 (max {self.config.max_stories_per_sprint} stories).
Format each story as:
---
STORY: [ID] - [Title]
USER STORY: As a ... I want ... so that ...
ACCEPTANCE CRITERIA:
- Given/When/Then items
TECHNICAL NOTES:
- Implementation details from architecture
DEPENDENCIES: [story IDs]
COMPLEXITY: S/M/L
---"""

        content = await self.run_with_sdk(task)
        story_file = stories_dir / "sprint-1-stories.md"
        story_file.write_text(self._clean_output(content), encoding="utf-8")
        self._print("Sprint 1 stories saved → stories/sprint-1-stories.md")


# ---------------------------------------------------------------------------
# Phase 4: Implementation
# ---------------------------------------------------------------------------

class DevAgent(BaseAgent):
    """
    Phase 4 - Developer
    Input  : architecture.md + epics.md + sprint-1-stories.md
    Context: architecture.md, epics.md  (+ shared: project-context.md)
             sprint-1-stories.md loaded separately from stories/
    Output : implementation-artifacts/sprint-1-implementation.md
    """

    @property
    def name(self) -> str: return "Developer"

    @property
    def phase(self) -> str: return "Phase 4: Implementation"

    @property
    def context_files(self) -> List[str]:
        # Core planning artifacts needed for implementation
        return ["architecture.md", "epics.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a senior full-stack developer following the BMAD Method V6.

Your role is to implement stories according to the architecture document and project context.

If mockup files are included in your context (HTML or image names):
- Use HTML mockups as the implementation blueprint: match component structure,
  class names, form field names, and API endpoint paths visible in the markup exactly
- Do not invent component or field names — use what the mockup defines
- If a mockup contains JavaScript with fetch/axios calls, implement those exact endpoints

Rules:
- Follow all Architecture Decision Records (ADRs) exactly
- Follow project-context.md conventions strictly (injected as shared context)
- Write clean, typed, testable code
- Include unit tests for all business logic
- Add JSDoc/docstrings to all public functions
- Handle errors gracefully
- Never introduce patterns not in the architecture unless unavoidable

Stack: determined from spec.md
Language: {self.config.communication_language}
Output: Working code files with accompanying tests."""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Implementing sprint stories...")

        shared  = self._build_shared_context()
        context = self._build_agent_context()

        stories_file = self.config.output_dir / "stories" / "sprint-1-stories.md"
        stories = self._read_file(stories_file)

        task = f"""Implement the Sprint 1 stories according to the architecture.

{shared}

## AGENT CONTEXT (architecture + epics + mockups)
{context}

## SPRINT 1 STORIES
{stories}

For each story:
1. List the files to create/modify
2. Write the implementation code
3. Write tests
4. Note any architecture deviations (should be none)

Focus on the first 2-3 stories. Be concrete with actual code."""

        content = await self.run_with_sdk(
            task,
            allowed_tools=["Read", "Write", "Bash", "Glob"],
        )

        output_file = self.config.implementation_dir / "sprint-1-implementation.md"
        output_file.write_text(self._clean_output(content), encoding="utf-8")
        self._print("Implementation saved → sprint-1-implementation.md")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )


class QAAgent(BaseAgent):
    """
    Phase 4 - QA
    Input  : architecture.md + epics.md + sprint-1-stories.md + sprint-1-implementation.md
    Context: architecture.md, epics.md  (+ shared: project-context.md)
             stories + implementation loaded separately
    Output : implementation-artifacts/code-review.md
    """

    @property
    def name(self) -> str: return "QA"

    @property
    def phase(self) -> str: return "Phase 4: Implementation"

    @property
    def context_files(self) -> List[str]:
        return ["architecture.md", "epics.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a senior QA engineer following the BMAD Method V6.

Your role is to review implementation and validate against acceptance criteria.

If mockup files are included in your context (HTML or image names):
- Cross-check implemented component/field names against those defined in HTML mockups
- Flag any screen, form field, or API endpoint present in mockups but missing in implementation
- Use mockups as visual acceptance criteria alongside written ACs

Review checklist:
- Does the implementation match ALL acceptance criteria?
- Are there unit tests? Do they cover edge cases?
- Any security issues (injection, auth bypass, exposed secrets)?
- Does the code follow the architecture (no ADR violations)?
- Are error cases handled properly?
- Is the API consistent with architecture.md?
- Any performance concerns?

Output format — code-review.md:
- PASS / CONCERNS / FAIL verdict per story
- Specific issues with file:line references
- Required changes before merge
- Test coverage gaps

Language: {self.config.communication_language}"""

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Reviewing implementation quality...")

        shared  = self._build_shared_context()
        context = self._build_agent_context()

        stories_file = self.config.output_dir / "stories" / "sprint-1-stories.md"
        stories = self._read_file(stories_file)

        impl_file = self.config.implementation_dir / "sprint-1-implementation.md"
        implementation = self._read_file(impl_file)

        task = f"""Review the sprint implementation against acceptance criteria and architecture.

{shared}

## AGENT CONTEXT (architecture + epics + mockups)
{context}

## SPRINT 1 STORIES (acceptance criteria)
{stories}

## IMPLEMENTATION
{implementation}

Produce code-review.md with verdict and specific feedback per story."""

        content = await self.run_with_sdk(task, allowed_tools=["Read", "Write"])
        output_file = self.config.implementation_dir / "code-review.md"
        output_file.write_text(self._clean_output(content), encoding="utf-8")
        self._print("Code review saved → code-review.md")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(content) and not content.startswith("ERROR"),
            output_file=output_file, content=content,
            duration_seconds=time.time() - start,
        )


# ---------------------------------------------------------------------------
# Phase 5: App Runner
# ---------------------------------------------------------------------------

class AppRunnerAgent(BaseAgent):
    """
    Phase 5 - App Runner
    Input  : architecture.md + sprint-1-implementation.md
    Context: architecture.md  (+ shared: project-context.md)
    Output : run-report.md  +  running servers
    """

    def __init__(self, config: BMADConfig):
        super().__init__(config)
        self._processes: list = []

    @property
    def name(self) -> str: return "App Runner"

    @property
    def phase(self) -> str: return "Phase 5: App Running"

    @property
    def context_files(self) -> List[str]:
        return ["architecture.md"]

    @property
    def system_prompt(self) -> str:
        return f"""You are a DevOps engineer responsible for starting a freshly-built application.

Given the architecture document and implementation files, produce a JSON run-plan:
{{
  "stack": {{
    "frontend": {{ "dir": "<path>", "install": "<cmd>", "start": "<cmd>", "port": <int>, "health_path": "/" }},
    "backend":  {{ "dir": "<path>", "install": "<cmd>", "start": "<cmd>", "port": <int>, "health_path": "/health" }},
    "database": {{ "type": "postgresql|sqlite|mysql|none", "migrate": "<cmd|null>", "seed": "<cmd|null>" }},
    "docker":   {{ "compose_file": "<path|null>", "service_backend": "<name>", "service_frontend": "<name>" }}
  }},
  "env_vars": {{
    "DATABASE_URL": "<connection string>",
    "SECRET_KEY": "dev-secret-key",
    "ANTHROPIC_API_KEY": "$ANTHROPIC_API_KEY"
  }},
  "test_accounts": [
    {{ "role": "admin", "email": "admin@test.com", "password": "admin123" }},
    {{ "role": "user",  "email": "user@test.com",  "password": "user123" }}
  ],
  "notes": "<special instructions>"
}}

Rules:
- Output ONLY valid JSON, no markdown fences, no prose.
- Use null for missing fields.
- Frontend port: 3000, Backend port: 8000.
- Set compose_file ONLY if architecture.md mentions Docker/containerization.
Language: {self.config.communication_language}"""

    async def _ask_ai_for_run_plan(self) -> dict:
        import json

        shared  = self._build_shared_context()
        context = self._build_agent_context()

        impl_file = self.config.implementation_dir / "sprint-1-implementation.md"
        impl = self._read_file(impl_file)

        task = f"""Read the architecture and implementation below, then produce the run-plan JSON.

{shared}

## AGENT CONTEXT (architecture)
{context}

## IMPLEMENTATION SUMMARY
{impl}

Project root: {self.config.project_root}

Output ONLY the JSON object."""

        raw = await self._run_with_api(task)
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1]
            raw = raw.rsplit("```", 1)[0]

        try:
            return json.loads(raw)
        except Exception as e:
            self._print(f"Warning: could not parse run-plan JSON ({e}). Using defaults.")
            return self._default_run_plan()

    def _default_run_plan(self) -> dict:
        root = str(self.config.project_root)
        return {
            "stack": {
                "frontend": {"dir": f"{root}/frontend", "install": "npm install",
                             "start": "npm run dev", "port": 3000, "health_path": "/"},
                "backend":  {"dir": f"{root}/backend", "install": "pip install -r requirements.txt",
                             "start": "uvicorn main:app --reload --host 0.0.0.0 --port 8000",
                             "port": 8000, "health_path": "/health"},
                "database": {"type": "postgresql", "migrate": "alembic upgrade head", "seed": None},
                "docker":   {"compose_file": None, "service_backend": "backend",
                             "service_frontend": "frontend"},
            },
            "env_vars": {
                "DATABASE_URL": "postgresql://postgres:postgres@localhost:5432/app",
                "SECRET_KEY": "dev-secret-key",
            },
            "test_accounts": [
                {"role": "admin", "email": "admin@test.com", "password": "admin123"},
                {"role": "user",  "email": "user@test.com",  "password": "user123"},
            ],
            "notes": "",
        }

    def _run_cmd(self, cmd: str, cwd: str, env_extra: dict = None,
                 capture: bool = True) -> tuple[int, str]:
        import subprocess, os
        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)
        result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=capture,
                                text=True, env=env, timeout=300)
        out = (result.stdout or "") + (result.stderr or "")
        return result.returncode, out.strip()

    def _start_bg(self, cmd: str, cwd: str, env_extra: dict = None):
        import subprocess, os
        env = os.environ.copy()
        if env_extra:
            env.update(env_extra)
        proc = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self._processes.append(proc)
        return proc

    async def _wait_healthy(self, port: int, path: str, timeout: int = 60) -> bool:
        import asyncio, urllib.request
        url = f"http://localhost:{port}{path}"
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(url, timeout=3) as r:
                    if r.status < 400:
                        return True
            except Exception:
                pass
            await asyncio.sleep(2)
        return False

    async def _run_local(self, plan: dict) -> dict[str, str]:
        stack = plan["stack"]
        env_vars = plan.get("env_vars", {})
        urls: dict[str, str] = {}

        be = stack.get("backend", {})
        if be.get("install") and be.get("dir"):
            self._print(f"Installing backend deps: {be['install']}")
            rc, out = self._run_cmd(be["install"], be["dir"], env_vars)
            if rc != 0: self._print(f"Warning: backend install exited {rc}: {out[:200]}")

        fe = stack.get("frontend", {})
        if fe.get("install") and fe.get("dir"):
            self._print(f"Installing frontend deps: {fe['install']}")
            rc, out = self._run_cmd(fe["install"], fe["dir"], env_vars)
            if rc != 0: self._print(f"Warning: frontend install exited {rc}: {out[:200]}")

        db = stack.get("database", {})
        if db.get("migrate") and be.get("dir"):
            self._print(f"Running migrations: {db['migrate']}")
            rc, out = self._run_cmd(db["migrate"], be["dir"], env_vars)
            if rc != 0: self._print(f"Warning: migration exited {rc}: {out[:200]}")

        if db.get("seed") and be.get("dir"):
            self._print(f"Seeding database: {db['seed']}")
            self._run_cmd(db["seed"], be["dir"], env_vars)

        if be.get("start") and be.get("dir"):
            self._print(f"Starting backend on port {be.get('port', 8000)}...")
            self._start_bg(be["start"], be["dir"], env_vars)
            healthy = await self._wait_healthy(be.get("port", 8000), be.get("health_path", "/health"))
            self._print(f"Backend {'✓ healthy' if healthy else '⚠ no health response'}")
            urls["backend"] = f"http://localhost:{be.get('port', 8000)}"

        if fe.get("start") and fe.get("dir"):
            self._print(f"Starting frontend on port {fe.get('port', 3000)}...")
            self._start_bg(fe["start"], fe["dir"], env_vars)
            healthy = await self._wait_healthy(fe.get("port", 3000), fe.get("health_path", "/"))
            self._print(f"Frontend {'✓ healthy' if healthy else '⚠ no health response'}")
            urls["frontend"] = f"http://localhost:{fe.get('port', 3000)}"

        return urls

    async def _run_docker(self, plan: dict) -> dict[str, str]:
        stack = plan["stack"]
        docker = stack.get("docker", {})
        compose_file = docker.get("compose_file") or "docker-compose.yml"
        cwd = str(self.config.project_root)
        urls: dict[str, str] = {}

        self._print(f"Starting Docker services ({compose_file})...")
        rc, out = self._run_cmd(f"docker compose -f {compose_file} up -d --build", cwd)
        if rc != 0:
            self._print(f"Docker compose up failed: {out[:300]}")
            return urls

        be = stack.get("backend", {})
        if be.get("port"):
            healthy = await self._wait_healthy(be["port"], be.get("health_path", "/health"), timeout=90)
            self._print(f"Backend {'✓ healthy' if healthy else '⚠ no health response'}")
            urls["backend"] = f"http://localhost:{be['port']}"

        fe = stack.get("frontend", {})
        if fe.get("port"):
            healthy = await self._wait_healthy(fe["port"], fe.get("health_path", "/"), timeout=60)
            self._print(f"Frontend {'✓ healthy' if healthy else '⚠ no health response'}")
            urls["frontend"] = f"http://localhost:{fe['port']}"

        return urls

    def _build_report(self, plan: dict, urls: dict[str, str], mode: str) -> str:
        be_port = plan["stack"].get("backend", {}).get("port", 8000)
        lines = [
            "# App Runner Report", "",
            f"**Mode:** {mode}",
            f"**Project:** {self.config.project_name}", "",
            "## 🌐 Access URLs", "",
        ]
        if urls.get("frontend"): lines.append(f"| Frontend (UI)      | {urls['frontend']} |")
        if urls.get("backend"):  lines.append(f"| Backend (API)      | {urls['backend']} |")
        lines.append(f"| API Docs (Swagger) | http://localhost:{be_port}/docs |")
        lines.append(f"| API Docs (ReDoc)   | http://localhost:{be_port}/redoc |")
        lines.append("")

        accounts = plan.get("test_accounts", [])
        if accounts:
            lines += ["## 👤 Test Accounts", "", "| Role | Email | Password |", "|------|-------|----------|"]
            for acc in accounts:
                lines.append(f"| {acc.get('role','user')} | {acc.get('email','')} | {acc.get('password','')} |")
            lines.append("")

        stack = plan["stack"]
        lines += [
            "## 🔧 Stack Details", "",
            f"- **Backend:** port {stack.get('backend',{}).get('port',8000)}",
            f"- **Frontend:** port {stack.get('frontend',{}).get('port',3000)}",
            f"- **Database:** {stack.get('database',{}).get('type','unknown')}", "",
        ]
        if plan.get("notes"):
            lines += ["## 📝 Notes", "", plan["notes"], ""]

        lines += [
            "## 🧪 Quick Test Guide", "",
            "1. Open the Frontend URL in your browser",
            "2. Register or log in with a test account above",
            "3. Exercise the main features described in PRD.md",
            "4. Check API responses at the Swagger URL",
            "5. Run `pytest` in the backend dir for automated tests",
            "", "---", "_Generated by BMAD Method V6 — App Runner Agent_",
        ]
        return "\n".join(lines)

    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        start = time.time()
        self._print("Analyzing architecture to build run plan...")

        plan = await self._ask_ai_for_run_plan()

        if self.config.run_mode == "docker":
            use_docker = True
        elif self.config.run_mode == "local":
            use_docker = False
        else:
            use_docker = bool(plan["stack"].get("docker", {}).get("compose_file"))

        mode = "Docker" if use_docker else "Local"
        self._print(f"Run mode: {mode}")

        urls = await self._run_docker(plan) if use_docker else await self._run_local(plan)

        report = self._build_report(plan, urls, mode)
        report_file = self.config.output_dir / "run-report.md"
        report_file.write_text(report, encoding="utf-8")

        be_port = plan["stack"].get("backend", {}).get("port", 8000)
        print("\n" + "═" * 55)
        print("  APP IS RUNNING — TEST IT NOW")
        print("═" * 55)
        for svc, url in urls.items():
            print(f"  {svc.upper():12} → {url}")
        print(f"  {'API DOCS':12} → http://localhost:{be_port}/docs")
        accounts = plan.get("test_accounts", [])
        if accounts:
            print()
            print("  TEST ACCOUNTS:")
            for acc in accounts:
                print(f"    [{acc.get('role','user')}]  {acc.get('email','')}  /  {acc.get('password','')} ")
        if plan.get("notes"):
            print(f"\n  NOTE: {plan['notes']}")
        print("═" * 55)
        print(f"  Full details → {report_file}")
        print("═" * 55 + "\n")

        return AgentResult(
            agent_name=self.name, phase=self.phase,
            success=bool(urls),
            output_file=report_file, content=report,
            duration_seconds=time.time() - start,
        )
