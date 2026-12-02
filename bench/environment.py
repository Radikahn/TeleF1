"""The machine and PostgreSQL configuration the numbers were measured on."""

from __future__ import annotations

import os
import platform
import subprocess
import time
from pathlib import Path

import psycopg

from bench.db import scalar

PG_SETTINGS = ("shared_buffers", "effective_cache_size", "work_mem", "maintenance_work_mem",
               "random_page_cost", "max_parallel_workers_per_gather", "jit", "TimeZone")


def hardware() -> dict:
    if platform.system() == "Darwin":
        def sysctl(key: str) -> str:
            return subprocess.check_output(["sysctl", "-n", key], text=True).strip()
        return {"cpu": sysctl("machdep.cpu.brand_string"),
                "cpu_cores": int(sysctl("hw.ncpu")),
                "ram_gb": round(int(sysctl("hw.memsize")) / 2**30, 1)}
    cpuinfo = Path("/proc/cpuinfo").read_text().splitlines()
    meminfo = Path("/proc/meminfo").read_text().splitlines()
    mem_kb = next(int(line.split()[1]) for line in meminfo if line.startswith("MemTotal"))
    return {"cpu": next(line.split(":", 1)[1].strip() for line in cpuinfo
                        if line.startswith("model name")),
            "cpu_cores": os.cpu_count(),
            "ram_gb": round(mem_kb / 2**20, 1)}


def docker_resources() -> dict:
    out = subprocess.check_output(
        ["docker", "info", "--format", "{{.NCPU}} {{.MemTotal}}"], text=True).split()
    return {"docker_cpus": int(out[0]), "docker_mem_gb": round(int(out[1]) / 2**30, 1)}


def environment(conn: psycopg.Connection) -> dict:
    env = {"timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "os": platform.platform(), "python": platform.python_version()}
    try:
        env |= hardware()
    except Exception as exc:  # hardware details are informative only
        env["hardware_error"] = str(exc)
    try:
        env |= docker_resources()
    except Exception:
        pass
    env["postgres"] = scalar(conn, "SELECT version()")
    env["settings"] = dict(conn.execute(
        "SELECT name, setting || coalesce(' ' || unit, '') FROM pg_settings WHERE name = ANY(%s)",
        (list(PG_SETTINGS),)).fetchall())
    return env
