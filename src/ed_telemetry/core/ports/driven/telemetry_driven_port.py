"""Driven (outbound / secondary) port contracts."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from datetime import datetime
from typing import Protocol, runtime_checkable

from ..base import DrivenPort
from ..dto.telemetry_dto import (
    AuxiliarySnapshotDTO,
    DatabaseStatsDTO,
    DiagnosticLogSnapshotDTO,
    FileIngestionEventDTO,
    GameStatusSnapshotDTO,
    HintSubmissionDTO,
    JournalFileListDTO,
    JournalPathDTO,
    TelemetryBatchDTO,
    TelemetryPayloadDTO,
    TelemetryQueryDTO,
    TelemetryRecordDTO,
    WatcherAuditEventDTO,
)


@runtime_checkable
class DiagnosticLogPort(DrivenPort, Protocol):
    """Driven port contract for capturing and querying recent application diagnostic logs."""

    def get_recent_logs(self, min_level: str | None = None, limit: int = 100) -> DiagnosticLogSnapshotDTO: ...


IngestionEventHandler = Callable[[FileIngestionEventDTO], None]
AuditEventHandler = Callable[[WatcherAuditEventDTO], None]


@runtime_checkable
class LifecyclePort(DrivenPort, Protocol):
    """Capability protocol for driven workers requiring execution management."""

    def start(self) -> None: ...

    def stop(self) -> None: ...

    @property
    def is_active(self) -> bool: ...


@runtime_checkable
class StreamSourcePort(DrivenPort, Protocol):
    """Capability protocol for continuous inbound event streaming sources."""

    def register_event_handler(self, handler: IngestionEventHandler) -> None: ...

    def register_audit_handler(self, handler: AuditEventHandler) -> None: ...


@runtime_checkable
class DiscreteSinkPort(DrivenPort, Protocol):
    """Capability protocol for discrete, outbound point-in-time transmission sinks."""

    def send(self, payload: TelemetryPayloadDTO) -> None: ...


@runtime_checkable
class WatcherPort(LifecyclePort, StreamSourcePort, DrivenPort, Protocol):
    """Composite driven port contract for inbound telemetry file watchers."""

    @property
    def journal_dir(self) -> str | None: ...

    def discover_path(self, override_path: str | None = None) -> JournalPathDTO: ...

    def list_journals(self) -> JournalFileListDTO: ...

    def read_status_snapshot(self) -> GameStatusSnapshotDTO: ...

    def read_auxiliary_snapshot(self, name: str) -> AuxiliarySnapshotDTO: ...

    def read_active_journal_tail(self) -> TelemetryRecordDTO | None: ...

    def submit_ingest_hint(self, action: str, target_name: str | None = None) -> HintSubmissionDTO: ...


@runtime_checkable
class EgressPort(DiscreteSinkPort, DrivenPort, Protocol):
    """Driven port contract for transmitting telemetry payloads to external endpoints."""


@runtime_checkable
class EventQueuePort(DrivenPort, Protocol):
    """Driven port contract for reading and polling telemetry events from an in-memory queue."""

    def poll(self, timeout: float | None = None) -> TelemetryPayloadDTO | None: ...

    def get_batch(self, limit: int = 100, timeout: float | None = None) -> TelemetryBatchDTO: ...

    def subscribe_stream(self, timeout: float | None = 1.0) -> Iterator[TelemetryPayloadDTO | None]: ...

    def queue_size(self) -> int: ...


@runtime_checkable
class TelemetryRepositoryPort(DrivenPort, Protocol):
    """Driven port contract for persisting and querying indexed telemetry events."""

    def insert_event(self, payload: TelemetryPayloadDTO) -> int: ...

    def find_events(self, query: TelemetryQueryDTO) -> tuple[TelemetryRecordDTO, ...]: ...

    def get_latest_event(self, topic: str) -> TelemetryRecordDTO | None: ...

    def get_database_stats(self) -> DatabaseStatsDTO: ...

    def prune_events(
        self,
        older_than: datetime | None = None,
        max_records: int | None = None,
        producer_version: str | None = None,
        untagged_only: bool = False,
    ) -> int: ...

    def vacuum(self) -> None: ...
