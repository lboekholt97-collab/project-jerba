"""Optional device-wide NVIDIA memory observations; no extra dependencies."""

import math
import subprocess
import threading
from datetime import UTC, datetime


class GPUSampler:
    def __init__(self, enabled: bool = False) -> None:
        self.enabled = enabled
        self.samples: list[dict] = []
        self.error: str | None = None
        self.finished = threading.Event()
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        if self.enabled:
            self.thread = threading.Thread(target=self._sample, daemon=True)
            self.thread.start()

    def _sample(self) -> None:
        while not self.finished.is_set():
            try:
                result = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=index,memory.used,memory.total,temperature.gpu",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=True,
                )
                for line in result.stdout.strip().splitlines():
                    fields = [value.strip() for value in line.split(",")]
                    index, used, total = map(int, fields[:3])
                    try:
                        temperature = float(fields[3])
                        if not math.isfinite(temperature):
                            temperature = None
                    except ValueError, IndexError:
                        temperature = None
                    self.samples.append(
                        {
                            "timestamp_utc": datetime.now(UTC).isoformat(),
                            "index": index,
                            "used_mib": used,
                            "total_mib": total,
                            "temperature_c": temperature,
                        }
                    )
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                self.error = type(exc).__name__
                return
            self.finished.wait(1)

    def stop(self) -> dict:
        self.finished.set()
        if self.thread is not None:
            self.thread.join(timeout=4)
        return {
            "enabled": self.enabled,
            "error": self.error,
            "sample_count": len(self.samples),
            "scope": "total device memory including desktop/other apps; warm-up included",
            "devices": [
                {
                    "index": index,
                    "sampled_peak_used_mib": max(
                        s["used_mib"] for s in self.samples if s["index"] == index
                    ),
                    "total_mib": next(s["total_mib"] for s in self.samples if s["index"] == index),
                    "sampled_peak_temperature_c": max(
                        (
                            s["temperature_c"]
                            for s in self.samples
                            if s["index"] == index and s["temperature_c"] is not None
                        ),
                        default=None,
                    ),
                }
                for index in sorted({s["index"] for s in self.samples})
            ],
        }
