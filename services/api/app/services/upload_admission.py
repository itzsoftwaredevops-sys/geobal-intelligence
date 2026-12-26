"""Bounded non-blocking API image upload processing controller (Phase 25E)."""

from __future__ import annotations

import asyncio
import concurrent.futures
import threading
from collections.abc import Callable
from typing import Any, TypeVar

T = TypeVar("T")


class UploadPermit:
    """Single-release slot token preventing double release across completion/cancel."""

    __slots__ = ("_lock", "_released", "_transferred", "_on_release")

    def __init__(self, on_release: Callable[[], None]) -> None:
        self._lock = threading.Lock()
        self._released = False
        self._transferred = False
        self._on_release = on_release

    @property
    def transferred(self) -> bool:
        with self._lock:
            return self._transferred

    def mark_transferred(self) -> None:
        with self._lock:
            self._transferred = True

    def release(self) -> None:
        with self._lock:
            if self._released:
                return
            self._released = True
        self._on_release()


class UploadProcessingController:
    """Offloads blocking Pillow/storage upload work with explicit finite concurrency."""

    def __init__(self, max_in_flight: int | None) -> None:
        if max_in_flight is not None and (
            isinstance(max_in_flight, bool)
            or not isinstance(max_in_flight, int)
            or max_in_flight < 1
        ):
            raise ValueError("max_in_flight must be a positive integer or None")
        self.max_in_flight = max_in_flight
        self._lock = threading.Lock()
        self._active = 0
        self._shutting_down = False
        self._counters: dict[str, int] = {
            "admitted": 0,
            "rejected_capacity": 0,
            "rejected_unconfigured": 0,
            "completed": 0,
            "failed": 0,
        }
        self._executor: concurrent.futures.ThreadPoolExecutor | None = (
            concurrent.futures.ThreadPoolExecutor(
                max_workers=max_in_flight,
                thread_name_prefix="geobal-upload",
            )
            if max_in_flight is not None
            else None
        )

    @property
    def configured(self) -> bool:
        return self.max_in_flight is not None and self._executor is not None

    def snapshot_counters(self) -> dict[str, int]:
        with self._lock:
            return {**self._counters, "active": self._active}

    def _release_slot(self) -> None:
        with self._lock:
            if self._active > 0:
                self._active -= 1

    def try_acquire(self) -> tuple[UploadPermit | None, str]:
        with self._lock:
            if not self.configured or self.max_in_flight is None:
                self._counters["rejected_unconfigured"] += 1
                return None, "rejected_unconfigured"
            if self._shutting_down or self._active >= self.max_in_flight:
                self._counters["rejected_capacity"] += 1
                return None, "rejected_capacity"
            self._active += 1
            self._counters["admitted"] += 1
        return UploadPermit(self._release_slot), "admitted"

    async def run_bounded(
        self,
        permit: UploadPermit,
        fn: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        with self._lock:
            executor = self._executor
        if executor is None:
            permit.release()
            raise RuntimeError("Upload executor is not configured")
        permit.mark_transferred()

        def _runner() -> T:
            try:
                out = fn(*args, **kwargs)
                with self._lock:
                    self._counters["completed"] += 1
                return out
            except Exception:
                with self._lock:
                    self._counters["failed"] += 1
                raise
            finally:
                permit.release()

        try:
            fut: concurrent.futures.Future[T] = executor.submit(_runner)
        except Exception:
            permit.release()
            raise

        def _on_done(done_fut: concurrent.futures.Future[Any]) -> None:
            if done_fut.cancelled():
                permit.release()

        fut.add_done_callback(_on_done)
        return await asyncio.shield(asyncio.wrap_future(fut))

    def shutdown(self) -> None:
        with self._lock:
            self._shutting_down = True
            executor = self._executor
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
