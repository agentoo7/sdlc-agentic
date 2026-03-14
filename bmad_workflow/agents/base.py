"""
BMAD Method V6 - Base Agent
All specialized agents (Analyst, PM, Architect, Dev, QA...) extend this.

Context design:
  - _build_shared_context()  → project-context.md only (small, global, always injected)
  - _build_agent_context()   → each agent declares exactly which files it needs (full, no truncation)
  - _build_mockup_context_text() → HTML mockups (full) + image names (listed)
"""
import base64
import mimetypes
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List

from bmad_workflow.config import BMADConfig
from bmad_workflow.events import EventBus, EventType, BMADEvent


@dataclass
class AgentResult:
    """Output from an agent run."""
    agent_name: str
    phase: str
    success: bool
    output_file: Optional[Path] = None
    content: str = ""
    error: str = ""
    duration_seconds: float = 0.0


class BaseAgent(ABC):
    """
    Base class for all BMAD agents.

    Context model — two layers, assembled in every task prompt:

      1. SHARED CONTEXT  (_build_shared_context)
         ─ project-context.md only: global "constitution" file (tech stack,
           conventions, patterns all agents must follow). Small by design.
           Injected at the TOP of every prompt. Empty before Phase 3.

      2. AGENT-SPECIFIC CONTEXT  (_build_agent_context)
         ─ Declared per-agent via the abstract `context_files` property.
         ─ Each file read in FULL — no truncation ever.
         ─ Mockup context (HTML full markup + image names) appended here.

    Vision agents (UXDesigner, Architect) additionally call run_with_vision()
    to send base64-encoded images to the Anthropic vision API.
    """

    def __init__(self, config: BMADConfig):
        self.config = config
        self.sdk_available = self._check_sdk()

    # ── Internal helpers ──────────────────────────────────────────────────────

    @property
    def _bus(self):
        return self.config.event_bus

    def _emit(self, event):
        if self._bus is not None:
            self._bus.emit(event)

    def _check_sdk(self) -> bool:
        try:
            import claude_agent_sdk  # noqa: F401
            return True
        except ImportError:
            return False

    def _read_artifact(self, filename: str) -> str:
        """Read a planning artifact by filename. Returns '' if missing."""
        path = self.config.planning_dir / filename
        if path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    def _read_file(self, path: Path) -> str:
        """Read any file by path. Returns '' if missing."""
        if path and path.exists():
            return path.read_text(encoding="utf-8")
        return ""

    # ── Abstract interface ────────────────────────────────────────────────────

    @property
    @abstractmethod
    def name(self) -> str:
        """Agent name (e.g. 'Analyst', 'PM', 'Architect')."""

    @property
    @abstractmethod
    def phase(self) -> str:
        """Which BMAD phase this agent belongs to."""

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """The agent's persona and instructions."""

    @property
    @abstractmethod
    def context_files(self) -> List[str]:
        """
        Ordered list of planning artifact filenames this agent needs.
        Each file is loaded in FULL (no truncation).

        Return [] if the agent needs no prior artifacts (e.g. Analyst).

        Example:
            return ["product-brief.md", "PRD.md"]
        """

    # ── Context builders ──────────────────────────────────────────────────────

    def _build_shared_context(self) -> str:
        """
        Global shared context — injected into EVERY agent's task prompt.

        Contains ONLY project-context.md: the small "constitution" file
        produced by the Architect (tech stack, coding conventions, patterns,
        things to avoid). Deliberately kept small so it fits at the top of
        every prompt without consuming the budget.

        Returns '' before project-context.md is generated (Phase 1 & 2).
        """
        content = self._read_artifact("project-context.md")
        if not content:
            return ""
        return (
            "## [SHARED CONTEXT — applies to ALL agents]\n"
            "## project-context.md\n"
            f"{content}"
        )

    def _build_agent_context(self) -> str:
        """
        Agent-specific context built from this agent's `context_files` list.

        - Each file is read in FULL — no [:N] truncation.
        - Files that don't exist yet are silently skipped.
        - Mockup context (HTML full content + image names) is appended at
          the end so all agents have mockup awareness, not only vision agents.

        Returns '' if no files exist and no mockups are configured.
        """
        parts: List[str] = []

        for filename in self.context_files:
            content = self._read_artifact(filename)
            if content:
                parts.append(f"## {filename}\n{content}")

        mockup_text = self._build_mockup_context_text()
        if mockup_text:
            parts.append(mockup_text)

        if not parts:
            return ""
        return "\n\n---\n\n".join(parts)

    def _display_path(self, path: Path) -> str:
        """
        Return a human-readable relative path for a mockup file.

        Strips the mockup_dir prefix so agents see paths like:
            home/hero.png           (instead of /abs/path/mockups/home/hero.png)
            checkout/form.html
            logo.png                (root-level file)

        Falls back to filename if relative_to fails.
        """
        try:
            if self.config.mockup_dir:
                return str(path.relative_to(Path(self.config.mockup_dir).resolve()))
        except ValueError:
            pass
        return path.name

    def _build_mockup_context_text(self) -> str:
        """
        Plain-text representation of all mockup files, grouped by page/folder.

        Folder structure is preserved so agents can infer which screen/page
        each mockup belongs to. The immediate subfolder name is used as the
        page/screen identifier; files deeper than one level keep their full
        relative path so agents understand the nesting.

        Example folder layout and what agents see:
            mockups/
              home/
                hero.png          → Page "home" — image home/hero.png
                navbar.html       → Page "home" — HTML home/navbar.html (full markup)
              dashboard/
                widgets/
                  chart.html      → Page "dashboard" — HTML dashboard/widgets/chart.html
                main.png          → Page "dashboard" — image dashboard/main.png
              shared/
                footer.html       → Page "shared" — HTML shared/footer.html
              logo.png            → Root-level (shared / not page-specific)

        Agents should:
        - Use folder/page names as screen identifiers in their output
        - Read HTML files fully for component structure, form fields,
          data-* attributes, fetch/axios API calls, and JS logic
        - Use image file paths as screen references (pixels via vision API only)
        - Infer whether a folder is a page, a feature area, or shared assets
          based on the folder name AND content

        Returns '' if no mockups are configured.
        """
        from bmad_workflow.config import SUPPORTED_IMAGE_EXTENSIONS

        by_page = self.config.resolve_mockups_by_page()
        if not by_page:
            return ""

        named_pages = [p for p in by_page if p != "_root_"]
        has_root    = "_root_" in by_page

        # ── Header ────────────────────────────────────────────────────────────
        header_lines: List[str] = [
            f"## Mockup Files",
            "",
        ]
        if named_pages:
            header_lines.append(
                "**Folder structure detected** — each folder likely represents a page or feature area:\n"
                + "\n".join(f"  - `{p}/`" for p in named_pages)
            )
        if has_root:
            root_names = ", ".join(f.name for f in by_page["_root_"])
            header_lines.append(
                f"**Root-level files** (shared assets or no specific page): {root_names}"
            )
        header_lines += [
            "",
            "Instructions for reading these mockups:",
            "- Folder name = page/screen/feature identifier — use it when naming screens in your output",
            "- HTML files are embedded in full — read every element: component names, form fields,",
            "  CSS class/ID names, `data-*` attributes, `fetch`/`axios` calls, route hrefs, JS logic",
            "- Image files are listed by path — visual content available via vision API",
            "- If a folder name is ambiguous, infer its purpose from the file names and HTML content inside",
        ]

        parts: List[str] = ["\n".join(header_lines)]

        # ── One section per page ──────────────────────────────────────────────
        for page, files in by_page.items():
            if page == "_root_":
                page_heading = "### Root-level files (shared / not page-specific)"
                page_note    = "(These files are not inside any subfolder — treat as global/shared assets)"
            else:
                page_heading = f"### Page / Screen: `{page}`"
                page_note    = f"(All files in `{page}/` — use `{page}` as the screen identifier)"

            image_entries: List[str] = []
            html_blocks:   List[str] = []

            for path in files:
                display = self._display_path(path)
                ext = path.suffix.lower()
                try:
                    if ext in SUPPORTED_IMAGE_EXTENSIONS:
                        image_entries.append(display)

                    elif ext in {".html", ".htm"}:
                        html_content = path.read_text(encoding="utf-8", errors="replace")
                        html_blocks.append(
                            f"#### `{display}`\n"
                            f"```html\n{html_content}\n```"
                        )
                except Exception as e:
                    self._print(f"Warning: could not read mockup {path}: {e}")

            if not image_entries and not html_blocks:
                continue

            section: List[str] = [page_heading, page_note]

            if image_entries:
                section.append(
                    "**Image mockups** (visual only — listed for reference):\n"
                    + "\n".join(f"- `{p}`" for p in image_entries)
                )
            if html_blocks:
                section.append(
                    "**HTML mockups** (full markup — read carefully):\n\n"
                    + "\n\n".join(html_blocks)
                )

            parts.append("\n\n".join(section))

        return "\n\n---\n\n".join(parts)

    def _load_input(self, input_file: Path) -> str:
        """Load the main input file (spec.md or previous artifact)."""
        return self._read_file(input_file)

    # ── Vision loader ─────────────────────────────────────────────────────────

    def _load_mockups(self) -> tuple[List[dict], str]:
        """
        Load mockup files for vision API calls (UXDesigner, Architect).

        Returns:
            (image_blocks, html_context)
            - image_blocks : base64-encoded Anthropic content blocks for all images,
                             in folder-order (page grouping preserved implicitly)
            - html_context : all HTML files concatenated as plain text, each
                             labelled with its relative path (e.g. home/navbar.html)
                             so the model knows which page/screen it belongs to

        HTML content and image paths are also available via _build_mockup_context_text()
        → _build_agent_context() for all text-only agents.
        """
        from bmad_workflow.config import SUPPORTED_IMAGE_EXTENSIONS

        # Use page-grouped ordering so images are sent page-by-page
        by_page = self.config.resolve_mockups_by_page()
        if not by_page:
            return [], ""

        image_blocks: List[dict] = []
        html_parts:   List[str]  = []

        for page, files in by_page.items():
            for path in files:
                display = self._display_path(path)
                ext = path.suffix.lower()
                try:
                    if ext in SUPPORTED_IMAGE_EXTENSIONS:
                        media_type = mimetypes.guess_type(str(path))[0] or "image/png"
                        data = base64.standard_b64encode(path.read_bytes()).decode("utf-8")
                        image_blocks.append({
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": data,
                            },
                        })
                        self._print(f"Loaded image mockup: {display} ({media_type})")

                    elif ext in {".html", ".htm"}:
                        html_content = path.read_text(encoding="utf-8", errors="replace")
                        # Label with relative path so the model knows which page this is
                        html_parts.append(
                            f"### HTML Mockup: `{display}`\n"
                            f"```html\n{html_content}\n```"
                        )
                        self._print(f"Loaded HTML mockup: {display} ({len(html_content)} chars)")

                except Exception as e:
                    self._print(f"Warning: could not load mockup {display}: {e}")

        html_context = "\n\n".join(html_parts) if html_parts else ""
        return image_blocks, html_context

    # ── Output helpers ────────────────────────────────────────────────────────

    def _clean_output(self, content: str) -> str:
        """
        Strip conversational preamble/summary that the model may wrap around
        the actual document content.

        Heuristic: if the content contains a markdown heading (# ...), keep
        everything from the first heading onward, discarding any leading
        conversational text.  Trailing conversational text after the last
        meaningful line is also trimmed.
        """
        import re

        if not content:
            return content

        # Strip markdown fences that wrap the entire output
        stripped = content.strip()
        if stripped.startswith("```"):
            # Remove opening fence (```markdown, ```md, or just ```)
            stripped = re.sub(r"^```[a-zA-Z]*\n?", "", stripped, count=1)
            # Remove closing fence
            stripped = re.sub(r"\n?```\s*$", "", stripped)
            stripped = stripped.strip()

        # Find the first markdown heading — everything before it is preamble
        match = re.search(r"^(#{1,6}\s)", stripped, re.MULTILINE)
        if match:
            stripped = stripped[match.start():]

        return stripped.strip()

    def _save_output(self, content: str, filename: str) -> Path:
        """Save agent output to planning artifacts directory."""
        output_path = self.config.planning_dir / filename
        output_path.write_text(self._clean_output(content), encoding="utf-8")
        return output_path

    def _print(self, msg: str):
        if self.config.verbose:
            print(f"  [{self.name}] {msg}")

    # ── AI call methods ───────────────────────────────────────────────────────

    async def run_with_sdk(
        self,
        task_prompt: str,
        allowed_tools: list[str] | None = None,
    ) -> str:
        """
        Run task using Claude Agent SDK (with file/bash tools).
        Falls back to _run_with_api() if SDK unavailable.
        Does NOT support image inputs — use run_with_vision() for that.
        """
        if not self.sdk_available:
            return await self._run_with_api(task_prompt)

        try:
            from claude_agent_sdk import query, ClaudeAgentOptions

            options = ClaudeAgentOptions(
                allowed_tools=allowed_tools or ["Read", "Write", "Glob"],
                system_prompt=self.system_prompt,
            )

            if self._bus:
                self._bus.emit_action_start(self.name, self.phase, "sdk_query", task_prompt[:80])

            # Collect separately:
            #   result_texts   -> ResultMessage (final agent output, clean)
            #   last_assistant -> last AssistantMessage text (fallback only)
            #
            # Priority: ResultMessage wins.
            # AssistantMessage = intermediate "thinking/acting" steps — included
            # only when no ResultMessage arrives (agent SDK quirk / fallback).
            result_texts:   list[str] = []
            last_assistant: list[str] = []

            async for message in query(prompt=task_prompt, options=options):
                msg_type = type(message).__name__

                if msg_type == "ResultMessage":
                    # Final answer from the agent loop
                    if hasattr(message, "result") and message.result:
                        result_texts.append(message.result)

                elif msg_type == "AssistantMessage":
                    # Intermediate step — overwrite each iteration, keep only last
                    texts = []
                    if hasattr(message, "content") and message.content:
                        for block in message.content:
                            if type(block).__name__ == "TextBlock" and hasattr(block, "text"):
                                if block.text.strip():
                                    texts.append(block.text)
                    if texts:
                        last_assistant = texts

            if result_texts:
                # Happy path: clean final output from ResultMessage
                joined = "\n\n".join(p for p in result_texts if p.strip())
            elif last_assistant:
                # Fallback: no ResultMessage produced — use last AssistantMessage
                self._print("Warning: no ResultMessage, using last AssistantMessage as fallback")
                joined = "\n\n".join(last_assistant)
            else:
                joined = ""

            if self._bus:
                self._bus.emit_action_end(self.name, self.phase, "sdk_query",
                                          f"result={len(result_texts)} fallback_assistant={len(last_assistant)}")
            return joined

        except Exception as e:
            self._print(f"SDK error: {e}. Falling back to API.")
            return await self._run_with_api(task_prompt)

    async def run_with_vision(
        self,
        task_prompt: str,
        mockup_blocks: List[dict],
        html_context: str = "",
    ) -> str:
        """
        Run task with mockup images + HTML via Anthropic Messages API.
        Used by UXDesignerAgent and ArchitectAgent.

        Message layout:
          [image_block_1, ..., text_block(html_context + task_prompt)]
        """
        if not mockup_blocks and not html_context:
            return await self._run_with_api(task_prompt)

        if html_context:
            full_prompt = (
                f"## HTML Mockup Files\n\n{html_context}\n\n"
                f"---\n\n{task_prompt}"
            )
        else:
            full_prompt = task_prompt

        if not mockup_blocks:
            return await self._run_with_api(full_prompt)

        if self._bus:
            self._bus.emit_action_start(self.name, self.phase, "vision_call",
                                        f"{len(mockup_blocks)} images + {self.config.model}")
        try:
            import anthropic
            import os

            if self.config.api_base_url:
                client = anthropic.AsyncAnthropic(
                    base_url=self.config.api_base_url,
                    api_key=self.config.api_key,
                )
                self._print(f"Vision call via proxy: {self.config.api_base_url}")
            else:
                api_key = self.config.api_key or os.environ.get("ANTHROPIC_API_KEY")
                client = anthropic.AsyncAnthropic(api_key=api_key)

            content = [*mockup_blocks, {"type": "text", "text": full_prompt}]
            self._print(f"Sending {len(mockup_blocks)} image(s) to model...")

            async with client.messages.stream(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                system=self.system_prompt,
                messages=[{"role": "user", "content": content}],
            ) as stream:
                result = await stream.get_final_text()
            if self._bus:
                self._bus.emit_action_end(self.name, self.phase, "vision_call",
                                          f"{len(mockup_blocks)} images processed")
            return result

        except Exception as e:
            if self._bus:
                self._bus.emit_agent_error(self.name, self.phase, f"Vision call failed: {e}", e)
            self._print(f"Vision call failed: {e}. Falling back to text-only.")
            return await self._run_with_api(task_prompt)

    async def _run_with_api(self, task_prompt: str) -> str:
        """Anthropic Messages API — supports direct API and CLIProxyAPI proxy."""
        if self._bus:
            self._bus.emit_action_start(self.name, self.phase, "api_call", self.config.model)
        try:
            import anthropic
            import os

            if self.config.api_base_url:
                client = anthropic.AsyncAnthropic(
                    base_url=self.config.api_base_url,
                    api_key=self.config.api_key,
                )
                self._print(f"Using proxy: {self.config.api_base_url}")
            else:
                api_key = self.config.api_key or os.environ.get("ANTHROPIC_API_KEY")
                client = anthropic.AsyncAnthropic(api_key=api_key)

            async with client.messages.stream(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                system=self.system_prompt,
                messages=[{"role": "user", "content": task_prompt}],
            ) as stream:
                result = await stream.get_final_text()
            if self._bus:
                self._bus.emit_action_end(self.name, self.phase, "api_call", self.config.model)
            return result

        except Exception as e:
            if self._bus:
                self._bus.emit_agent_error(self.name, self.phase, str(e), e)
            return f"ERROR: Agent {self.name} failed: {e}"

    @abstractmethod
    async def execute(self, input_file: Optional[Path] = None) -> AgentResult:
        """Run this agent's primary task. Returns an AgentResult."""
