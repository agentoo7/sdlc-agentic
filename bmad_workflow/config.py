"""
BMAD Method V6 - Workflow Configuration
"""
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, List, TYPE_CHECKING

if TYPE_CHECKING:
    from bmad_workflow.events import EventBus

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
SUPPORTED_HTML_EXTENSIONS  = {".html", ".htm"}
SUPPORTED_MOCKUP_EXTENSIONS = SUPPORTED_IMAGE_EXTENSIONS | SUPPORTED_HTML_EXTENSIONS


@dataclass
class BMADConfig:
    """Global configuration for the BMAD workflow pipeline."""

    # Project settings
    project_name: str = "my-project"
    project_root: Path = field(default_factory=lambda: Path("."))
    output_dir: Path = field(default_factory=lambda: Path("_bmad-output"))

    # Mockup images — used by UX Designer (Phase 2) and Architect (Phase 3)
    # Option A: explicit list of image paths
    mockup_files: List[Path] = field(default_factory=list)
    # Option B: folder — all supported images inside are loaded automatically
    mockup_dir: Optional[Path] = None

    # AI model settings
    model: str = "claude-opus-4-5"
    max_tokens: int = 200000

    # API proxy settings (e.g. CLIProxyAPI on localhost:8317)
    api_base_url: Optional[str] = None   # e.g. "http://localhost:8317"
    api_key: str = "dummy-key"           # proxy thường không cần key thật

    # Pipeline mode
    yolo_mode: bool = True       # Full auto, no pauses
    verbose: bool = True         # Print agent activity

    # Phase toggles
    run_phase1_analysis: bool = True
    run_phase2_planning: bool = True
    run_phase3_solutioning: bool = True
    run_phase4_implementation: bool = True

    # Phase 2/3 options
    create_ux_design: bool = True    # default True now — mockups imply UX step
    check_readiness: bool = True

    # Phase 4 options
    max_stories_per_sprint: int = 5
    run_code_review: bool = True

    # Phase 5: App Runner options
    run_app: bool = False              # Enable Phase 5 (off by default)
    run_mode: str = "auto"            # "auto" | "local" | "docker"
    #   auto   → use Docker if compose_file exists, else local
    #   local  → always run processes directly on host
    #   docker → always use docker compose

    # Event bus — attach handlers to observe pipeline lifecycle
    # event_bus: Optional["EventBus"] = None
    # (set after instantiation to avoid circular import)
    event_bus: Optional[object] = None

    # Context management
    user_name: str = "User"
    communication_language: str = "Vietnamese"
    # tech_stack is read directly from spec.md by each agent — not set here

    def __post_init__(self):
        # Output lives in <project_root>/<project_name>/
        # e.g. ./ai-flashcard-builder/planning-artifacts/
        safe_name = self.project_name.lower().replace(" ", "-")
        self.output_dir = self.project_root / safe_name
        self.planning_dir = self.output_dir / "planning-artifacts"
        self.implementation_dir = self.output_dir / "implementation-artifacts"

    def resolve_mockups(self) -> List[Path]:
        """
        Return the full, deduplicated list of mockup file paths.
        Merges mockup_files (explicit) + mockup_dir (recursive folder scan).

        mockup_dir supports nested folders — each subfolder typically represents
        one page/screen, e.g.:
            mockups/
              home/        ← Page: Home
                hero.png
                navbar.html
              dashboard/   ← Page: Dashboard
                main.png
                sidebar.html
              checkout/    ← Page: Checkout
                form.html

        All supported files found recursively are included.
        Use resolve_mockups_by_page() to get files grouped by page folder.
        """
        paths: List[Path] = []

        # Option A: explicit file list (no folder grouping)
        for p in self.mockup_files:
            p = Path(p)
            if p.exists() and p.suffix.lower() in SUPPORTED_MOCKUP_EXTENSIONS:
                paths.append(p)

        # Option B: recursive folder scan
        if self.mockup_dir:
            d = Path(self.mockup_dir)
            if d.is_dir():
                for p in sorted(d.rglob("*")):
                    if p.is_file() and p.suffix.lower() in SUPPORTED_MOCKUP_EXTENSIONS:
                        paths.append(p)

        # Deduplicate while preserving order
        seen: set = set()
        result: List[Path] = []
        for p in paths:
            resolved = p.resolve()
            if resolved not in seen:
                seen.add(resolved)
                result.append(p)

        return result

    def resolve_mockups_by_page(self) -> "dict[str, List[Path]]":
        """
        Return mockup files grouped by page name.

        Page name is derived from the immediate parent folder relative to
        mockup_dir. Files sitting directly in mockup_dir (no subfolder) are
        grouped under the key "_root_".

        Explicit mockup_files (not from a folder) are also placed under "_root_".

        Example structure:
            mockups/
              home/hero.png       → page "home"
              home/nav.html       → page "home"
              dashboard/main.png  → page "dashboard"
              logo.png            → page "_root_"

        Returns an ordered dict (insertion order = sorted by page name,
        with "_root_" first if present).
        """
        from collections import defaultdict

        by_page: dict[str, List[Path]] = defaultdict(list)

        # Explicit files → _root_
        for p in self.mockup_files:
            p = Path(p)
            if p.exists() and p.suffix.lower() in SUPPORTED_MOCKUP_EXTENSIONS:
                by_page["_root_"].append(p)

        # Recursive folder scan → group by immediate subfolder name
        if self.mockup_dir:
            d = Path(self.mockup_dir).resolve()
            if d.is_dir():
                for p in sorted(d.rglob("*")):
                    if not p.is_file():
                        continue
                    if p.suffix.lower() not in SUPPORTED_MOCKUP_EXTENSIONS:
                        continue
                    # Determine page name from immediate parent relative to mockup_dir
                    try:
                        rel = p.relative_to(d)
                    except ValueError:
                        continue
                    parts = rel.parts
                    if len(parts) == 1:
                        # File sits directly in mockup_dir root
                        page = "_root_"
                    else:
                        # Immediate subfolder name = page name
                        page = parts[0]
                    by_page[page].append(p)

        # Deduplicate within each page (preserve order)
        result: dict[str, List[Path]] = {}
        seen: set = set()

        # _root_ first, then sorted page names
        page_order = (
            (["_root_"] if "_root_" in by_page else [])
            + sorted(k for k in by_page if k != "_root_")
        )

        for page in page_order:
            deduped: List[Path] = []
            for p in by_page[page]:
                resolved = p.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    deduped.append(p)
            if deduped:
                result[page] = deduped

        return result

    def ensure_dirs(self):
        """Create all output directories."""
        self.planning_dir.mkdir(parents=True, exist_ok=True)
        self.implementation_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "stories").mkdir(parents=True, exist_ok=True)
