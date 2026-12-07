"""Operating-system resource sampling for soak runs; standard library only.

Windows-oriented (ctypes, tasklist) with optional NVIDIA readings (nvidia-smi). A source that is
unavailable produces blank cells instead of failing the run.
"""

import csv
import ctypes
import os
import re
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

SAMPLE_FIELDS = (
    "utc",
    "elapsed_s",
    "system_total_mb",
    "system_available_mb",
    "ollama_mb",
    "jerba_mb",
    "gpu_used_mb",
    "gpu_total_mb",
    "gpu_temp_c",
)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_ulong),
        ("load", ctypes.c_ulong),
        ("total_phys", ctypes.c_ulonglong),
        ("avail_phys", ctypes.c_ulonglong),
        ("total_page", ctypes.c_ulonglong),
        ("avail_page", ctypes.c_ulonglong),
        ("total_virtual", ctypes.c_ulonglong),
        ("avail_virtual", ctypes.c_ulonglong),
        ("avail_extended", ctypes.c_ulonglong),
    ]


def system_memory_mb() -> tuple[int, int] | None:
    if sys.platform != "win32":
        return None
    status = _MemoryStatus()
    status.length = ctypes.sizeof(status)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return status.total_phys >> 20, status.avail_phys >> 20


def process_memory_mb(task_filter: str) -> int | None:
    """Summed working set of matching processes via tasklist (Windows); None if none found."""
    try:
        result = subprocess.run(
            ["tasklist", "/FI", task_filter, "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=10,
        )
    except OSError, subprocess.SubprocessError:
        return None
    total, found = 0, False
    for row in csv.reader(result.stdout.splitlines()):
        digits = re.sub(r"\D", "", row[4]) if len(row) >= 5 else ""
        if digits:  # "Mem Usage" is in KB, with locale-specific separators
            total += int(digits)
            found = True
    return total >> 10 if found else None


def ollama_memory_mb() -> int | None:
    """Ollama service plus its model runner. Recent Ollama versions load the model in a separate
    `llama-server` process; counting only `ollama*` missed it and under-reported by gigabytes.
    """
    parts = [process_memory_mb(f"IMAGENAME eq {name}") for name in ("ollama*", "llama-server*")]
    found = [part for part in parts if part is not None]
    return sum(found) if found else None


def gpu_now() -> tuple[int, int, float | None] | None:
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        used, total, temperature = [v.strip() for v in result.stdout.splitlines()[0].split(",")]
        return int(used), int(total), float(temperature)
    except OSError, ValueError, IndexError, subprocess.SubprocessError:
        return None


class Sampler:
    """Writes one CSV row per interval; a failing source leaves its cells blank."""

    def __init__(self, path: Path, interval: float = 30.0) -> None:
        self.path, self.interval = path, interval
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.started = time.monotonic()
        with self.path.open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(SAMPLE_FIELDS)
        self.thread.start()

    def row(self) -> list:
        memory = system_memory_mb()
        gpu = gpu_now()
        return [
            datetime.now(UTC).isoformat(timespec="seconds"),
            round(time.monotonic() - self.started),
            memory[0] if memory else "",
            memory[1] if memory else "",
            ollama_memory_mb() or "",
            process_memory_mb(f"PID eq {os.getpid()}") or "",
            gpu[0] if gpu else "",
            gpu[1] if gpu else "",
            gpu[2] if gpu and gpu[2] is not None else "",
        ]

    def _run(self) -> None:
        while True:
            with self.path.open("a", newline="", encoding="utf-8") as file:
                csv.writer(file).writerow(self.row())
            if self.stop_event.wait(self.interval):
                return

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join(timeout=15)
