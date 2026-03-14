"""
BMAD Method V6 - Event System
Provides an EventBus and typed events for hooking into agent lifecycle.

Usage:
    from bmad_workflow.events import EventBus, EventType

    bus = EventBus()

    @bus.on(EventType.AGENT_START)
    def my_handler(event):
        print(f"Agent starting: {event.agent_name}")

    # Pass bus into config
    config = BMADConfig(event_bus=bus)
"""
from __future__ import annotations
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional


# ── Event types ───────────────────────────────────────────────────────────────

class EventType(str, Enum):
    AGENT_START      = "agent.start"       # agent begins executing
    AGENT_END        = "agent.end"         # agent finishes (success or fail)
    AGENT_ERROR      = "agent.error"       # agent raised an exception
    ACTION_START     = "action.start"      # agent starts a sub-action (api_call, tool, etc.)
    ACTION_END       = "action.end"        # sub-action completes
    ARTIFACT_HANDOFF = "artifact.handoff"  # agent saves artifact → next agent will read it
    PHASE_START      = "phase.start"       # pipeline phase begins
    PHASE_END        = "phase.end"         # pipeline phase ends


# ── Event payload ─────────────────────────────────────────────────────────────

@dataclass
class BMADEvent:
    """
    Single event emitted by the pipeline or an agent.

    Fields present depend on event_type — see per-type notes below.
    """
    event_type: EventType
    timestamp: float = field(default_factory=time.time)

    # Agent context (all agent events)
    agent_name: str = ""
    phase: str = ""

    # AGENT_START
    # (no extra fields — agent_name + phase are sufficient)

    # AGENT_END
    success: bool = True
    duration_seconds: float = 0.0
    output_file: Optional[Path] = None

    # AGENT_ERROR
    error: str = ""
    exception: Optional[Exception] = None

    # ACTION_START / ACTION_END
    action_type: str = ""   # "api_call" | "tool_use" | "sdk_query" | "vision_call"
    action_detail: str = "" # e.g. model name, tool name, prompt snippet

    # ARTIFACT_HANDOFF
    artifact_file: Optional[Path] = None
    from_agent: str = ""
    to_agents: list[str] = field(default_factory=list)  # which agents will read this next

    # PHASE_START / PHASE_END
    phase_name: str = ""
    phase_success: bool = True
    phase_duration: float = 0.0
    phase_skipped: bool = False

    # Generic extra data
    extra: dict[str, Any] = field(default_factory=dict)

    def __str__(self) -> str:
        ts = time.strftime("%H:%M:%S", time.localtime(self.timestamp))
        base = f"[{ts}] {self.event_type.value}"
        if self.agent_name:
            base += f" | {self.agent_name}"
        if self.action_type:
            base += f" | {self.action_type}"
            if self.action_detail:
                base += f": {self.action_detail[:60]}"
        if self.artifact_file:
            base += f" | {self.artifact_file.name}"
        if self.event_type == EventType.AGENT_ERROR:
            base += f" | ERROR: {self.error[:80]}"
        return base


# ── EventBus ──────────────────────────────────────────────────────────────────

Handler = Callable[[BMADEvent], None]

class EventBus:
    """
    Simple synchronous event bus.

    Register handlers with @bus.on(EventType.X) or bus.subscribe(type, fn).
    Emit events with bus.emit(event).

    Handlers are called in registration order.
    Exceptions in handlers are caught and printed — they never crash the pipeline.

    Example:
        bus = EventBus()

        @bus.on(EventType.AGENT_START)
        def log_start(event):
            print(f"Starting: {event.agent_name}")

        @bus.on(EventType.AGENT_ERROR)
        def alert_error(event):
            send_slack(f"Agent {event.agent_name} failed: {event.error}")

        @bus.on(EventType.ARTIFACT_HANDOFF)
        def log_handoff(event):
            print(f"{event.from_agent} -> {event.artifact_file.name}")
    """

    def __init__(self):
        self._handlers: dict[EventType, list[Handler]] = {et: [] for et in EventType}
        self._history: list[BMADEvent] = []
        self._record_history: bool = True

    # ── Registration ──────────────────────────────────────────────────────────

    def on(self, event_type: EventType) -> Callable[[Handler], Handler]:
        """Decorator — register a handler for an event type."""
        def decorator(fn: Handler) -> Handler:
            self.subscribe(event_type, fn)
            return fn
        return decorator

    def subscribe(self, event_type: EventType, handler: Handler) -> None:
        """Register a handler function for an event type."""
        self._handlers[event_type].append(handler)

    def subscribe_all(self, handler: Handler) -> None:
        """Register a handler that receives ALL event types."""
        for et in EventType:
            self._handlers[et].append(handler)

    def unsubscribe(self, event_type: EventType, handler: Handler) -> None:
        """Remove a previously registered handler."""
        self._handlers[event_type] = [
            h for h in self._handlers[event_type] if h is not handler
        ]

    # ── Emission ──────────────────────────────────────────────────────────────

    def emit(self, event: BMADEvent) -> None:
        """Emit an event — calls all registered handlers synchronously."""
        if self._record_history:
            self._history.append(event)

        for handler in self._handlers[event.event_type]:
            try:
                handler(event)
            except Exception as e:
                print(f"  [EventBus] Handler error for {event.event_type}: {e}")

    # ── Convenience emitters ──────────────────────────────────────────────────

    def emit_agent_start(self, agent_name: str, phase: str) -> None:
        self.emit(BMADEvent(
            event_type=EventType.AGENT_START,
            agent_name=agent_name,
            phase=phase,
        ))

    def emit_agent_end(
        self,
        agent_name: str,
        phase: str,
        success: bool,
        duration: float,
        output_file: Optional[Path] = None,
    ) -> None:
        self.emit(BMADEvent(
            event_type=EventType.AGENT_END,
            agent_name=agent_name,
            phase=phase,
            success=success,
            duration_seconds=duration,
            output_file=output_file,
        ))

    def emit_agent_error(
        self,
        agent_name: str,
        phase: str,
        error: str,
        exception: Optional[Exception] = None,
    ) -> None:
        self.emit(BMADEvent(
            event_type=EventType.AGENT_ERROR,
            agent_name=agent_name,
            phase=phase,
            error=error,
            exception=exception,
            success=False,
        ))

    def emit_action_start(
        self, agent_name: str, phase: str, action_type: str, detail: str = ""
    ) -> None:
        self.emit(BMADEvent(
            event_type=EventType.ACTION_START,
            agent_name=agent_name,
            phase=phase,
            action_type=action_type,
            action_detail=detail,
        ))

    def emit_action_end(
        self, agent_name: str, phase: str, action_type: str, detail: str = ""
    ) -> None:
        self.emit(BMADEvent(
            event_type=EventType.ACTION_END,
            agent_name=agent_name,
            phase=phase,
            action_type=action_type,
            action_detail=detail,
        ))

    def emit_artifact_handoff(
        self,
        from_agent: str,
        phase: str,
        artifact_file: Path,
        to_agents: list[str],
    ) -> None:
        self.emit(BMADEvent(
            event_type=EventType.ARTIFACT_HANDOFF,
            agent_name=from_agent,
            phase=phase,
            from_agent=from_agent,
            artifact_file=artifact_file,
            to_agents=to_agents,
        ))

    def emit_phase_start(self, phase_name: str) -> None:
        self.emit(BMADEvent(
            event_type=EventType.PHASE_START,
            phase_name=phase_name,
        ))

    def emit_phase_end(
        self,
        phase_name: str,
        success: bool,
        duration: float,
        skipped: bool = False,
    ) -> None:
        self.emit(BMADEvent(
            event_type=EventType.PHASE_END,
            phase_name=phase_name,
            phase_success=success,
            phase_duration=duration,
            phase_skipped=skipped,
        ))

    # ── History ───────────────────────────────────────────────────────────────

    @property
    def history(self) -> list[BMADEvent]:
        """All events emitted so far (if record_history=True)."""
        return list(self._history)

    def clear_history(self) -> None:
        self._history.clear()


# ── Built-in handlers (ready to use) ─────────────────────────────────────────

def console_logger(event: BMADEvent) -> None:
    """Print every event to stdout. Attach with bus.subscribe_all(console_logger)."""
    print(f"  {event}")


def make_file_logger(log_path: Path) -> Handler:
    """
    Returns a handler that appends every event to a log file.

        bus.subscribe_all(make_file_logger(Path("pipeline.log")))
    """
    def handler(event: BMADEvent) -> None:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(str(event) + "\n")
    return handler


def make_error_notifier(notify_fn: Callable[[str], None]) -> Handler:
    """
    Returns a handler that calls notify_fn(message) on AGENT_ERROR events only.
    Use for Slack/email/webhook alerts.

        def slack(msg): requests.post(SLACK_URL, json={"text": msg})
        bus.subscribe(EventType.AGENT_ERROR, make_error_notifier(slack))
    """
    def handler(event: BMADEvent) -> None:
        if event.event_type == EventType.AGENT_ERROR:
            msg = f"[BMAD ERROR] {event.agent_name} failed in {event.phase}: {event.error}"
            notify_fn(msg)
    return handler
