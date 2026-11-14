"""Operating-system view of a process's memory and CPU, with the standard library only.

Memory means different things on each OS, so every number is labelled:

* Windows: ``working_set`` (resident pages, shared ones counted in every process),
  ``private_ws`` (Task Manager's default "Memory" column: private resident pages) and
  ``private_commit`` (private bytes committed, resident or paged out).
* Linux: ``rss``, ``pss`` (shared pages split between the processes using them; the
  fairest total across a multi-process browser) and ``uss`` (private pages only).
* macOS: nothing extra here; the harness uses Gecko's own per-process figure.

Gecko's ``ChromeUtils.requestProcInfo()`` also reports a memory figure and CPU time
for each of its processes, on every OS; the harness records both.
"""

from __future__ import annotations

import os
import sys
from typing import Callable

MetricFn = Callable[[int], "dict[str, int] | None"]


def _windows() -> MetricFn | None:
    import ctypes
    from ctypes import wintypes

    class PMC_EX2(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
            ("PrivateUsage", ctypes.c_size_t),
            # PROCESS_MEMORY_COUNTERS_EX2 (Windows 10 1809+)
            ("PrivateWorkingSetSize", ctypes.c_size_t),
            ("SharedCommitUsage", ctypes.c_ulonglong),
        ]

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL

    def metrics(pid: int) -> dict[str, int] | None:
        h = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return None
        try:
            pmc = PMC_EX2()
            pmc.cb = ctypes.sizeof(PMC_EX2)
            if not psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb):
                return None
            return {
                "working_set": int(pmc.WorkingSetSize),
                "private_ws": int(pmc.PrivateWorkingSetSize),
                "private_commit": int(pmc.PrivateUsage),
            }
        finally:
            kernel32.CloseHandle(h)

    return metrics


def _linux() -> MetricFn:
    def metrics(pid: int) -> dict[str, int] | None:
        try:
            with open(f"/proc/{pid}/smaps_rollup", encoding="ascii") as fh:
                fields = {}
                for line in fh:
                    parts = line.split()
                    if len(parts) >= 3 and parts[2] == "kB":
                        fields[parts[0].rstrip(":")] = int(parts[1]) * 1024
        except OSError:
            return None
        return {
            "rss": fields.get("Rss", 0),
            "pss": fields.get("Pss", 0),
            "uss": fields.get("Private_Clean", 0) + fields.get("Private_Dirty", 0),
        }

    return metrics


def os_metrics_fn() -> MetricFn | None:
    if sys.platform.startswith("win"):
        try:
            return _windows()
        except (OSError, AttributeError):
            return None
    if sys.platform.startswith("linux") and os.path.exists("/proc/self/smaps_rollup"):
        return _linux()
    return None


def os_memory_labels() -> list[str]:
    if sys.platform.startswith("win"):
        return ["working_set", "private_ws", "private_commit"]
    if sys.platform.startswith("linux"):
        return ["rss", "pss", "uss"]
    return []
