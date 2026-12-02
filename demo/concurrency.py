"""Two non-superuser accounts using the database at the same time.

  1  concurrent queries   both users scan 8.9M telemetry rows at once; neither can change race data
  2  MVCC                 a reader is not blocked by an uncommitted write, and never sees it
  3  lost update          two read-then-write transactions lose a change; a row lock fixes it
  4  deadlock             opposite lock order; PostgreSQL aborts one, which then retries

Each user has its own connection and thread. Every step is real SQL, printed in the column of
the user who ran it. A third connection only watches pg_stat_activity. Nothing here connects as
the superuser. Each scene checks its outcome, and the script exits non-zero if one is wrong.

Every step is reported as an event (see emit). The terminal prints events; the web app (app/main.py)
collects the same ones.

Usage:  uv run python -m demo.concurrency [--pause] [--scene 1,3]
Needs:  make load telemetry  (or `make sql` on an existing database, to create the two users)
"""

from __future__ import annotations

import argparse
import os
import sys
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager

import psycopg
from psycopg import errors

WIDTH = 58                       # characters per user column
T0 = time.perf_counter()
EMIT_LOCK = threading.Lock()


def print_event(e: dict) -> None:
    """The terminal view: one column per user, everything else across the full width."""
    match e["kind"]:
        case "step":
            for i, line in enumerate(e["text"].split("\n")):
                stamp = f"{e['t']:7.3f}s" if i == 0 else " " * 8
                print(f"{stamp}  {' ' * (WIDTH * e['column'])}{line}", flush=True)
        case "sessions":
            print(f"\n          pg_stat_activity: {e['text']}")
            for s in e["sessions"]:
                note = f"waiting for a lock held by pid {s['blocked_by']}" if s["blocked_by"] else ""
                print(f"            pid {s['pid']:<6} {s['user']:<13} {s['state']:<20} {note}".rstrip())
            print(flush=True)
        case "check":
            print(f"\n  {'PASS' if e['ok'] else 'FAIL'}  {e['text']}\n")
        case "note":
            print(f"  {e['text']}\n")


sink: Callable[[dict], None] = print_event      # where events go; the web app swaps in its own


def emit(kind: str, text: str, **details) -> None:
    with EMIT_LOCK:
        sink({"kind": kind, "text": text, "t": time.perf_counter() - T0, **details})


def connect(user: str, app: str) -> psycopg.Connection:
    # Autocommit, so BEGIN / COMMIT happen only where the scene says so.
    return psycopg.connect(
        host=os.environ.get("PGHOST", "localhost"), port=int(os.environ.get("PGPORT", "5432")),
        dbname="f1", user=user, password=user, application_name=app, autocommit=True)


class User:
    """One database user: its own connection, its own thread, its own output column."""

    def __init__(self, name: str, column: int):
        self.name, self.column = name, column
        self.conn = connect(name, "concurrency demo")
        self.pid = self.conn.info.backend_pid
        self.thread = ThreadPoolExecutor(max_workers=1)

    def say(self, text: str) -> None:
        emit("step", text, column=self.column)

    def _run(self, sql: str, show: str | None):
        self.say(f"> {show or sql}")
        try:
            cur = self.conn.execute(sql)
        except psycopg.Error as exc:
            self.say(f"  ERROR {exc.sqlstate}: {exc.diag.message_primary}")
            raise
        rows = cur.fetchall() if cur.description else None
        if rows is not None:
            self.say("  = " + "; ".join(", ".join(str(v) for v in r) for r in rows))
        return rows

    def start(self, sql: str, show: str | None = None) -> Future:
        """Send a statement without waiting for it (it may block on a lock)."""
        return self.thread.submit(self._run, sql, show)

    def run(self, sql: str, show: str | None = None):
        return self.start(sql, show).result()

    def close(self) -> None:
        self.conn.close()
        self.thread.shutdown()


class Watcher:
    """Reads pg_stat_activity on a separate connection while the two users work."""

    def __init__(self, users: list[User]):
        self.conn = connect(users[0].name, "watcher")
        self.pids = [u.pid for u in users]

    def sessions(self) -> list[tuple]:
        return self.conn.execute(
            "SELECT pid, usename, state, wait_event_type, pg_blocking_pids(pid) "
            "FROM pg_stat_activity WHERE pid = ANY(%s) ORDER BY pid", (self.pids,)).fetchall()

    def wait_until(self, condition, what: str, timeout: float = 10) -> list[tuple]:
        """Poll until the sessions meet a condition, then report that snapshot."""
        deadline = time.perf_counter() + timeout
        while time.perf_counter() < deadline:
            rows = self.sessions()
            if condition(rows):
                emit("sessions", what, sessions=[
                    {"pid": pid, "user": user, "state": state,
                     "blocked_by": blockers[0] if blockers else None}
                    for pid, user, state, _wait, blockers in rows])
                return rows
            time.sleep(0.005)
        raise AssertionError(f"never observed: {what}")

    def until_blocked(self, user: User) -> None:
        self.wait_until(lambda rows: any(r[0] == user.pid and r[4] for r in rows),
                        f"{user.name} is blocked")


def check(ok: bool, text: str) -> None:
    emit("check", text, ok=ok)
    if not ok:
        raise AssertionError(text)


# ---------------------------------------------------------------------------------------
# Scenes
# ---------------------------------------------------------------------------------------

VER = "(SELECT driverid FROM drivers WHERE driverref = 'max_verstappen')"
PER = "(SELECT driverid FROM drivers WHERE driverref = 'perez')"


def read_points(driver: str, suffix: str = "") -> str:
    return f"SELECT points FROM demo.penalty_points WHERE driverid = {driver}{suffix}"


def reset_points(user: User | Watcher) -> None:
    user.conn.execute("UPDATE demo.penalty_points SET points = 3")


def points(user: User, driver: str) -> int:
    return user.conn.execute(read_points(driver)).fetchone()[0]


def scene_queries(a: User, b: User, watch: Watcher) -> None:
    for u in (a, b):
        _, is_super = u.run("SELECT current_user, rolsuper FROM pg_roles WHERE rolname = current_user",
                            "SELECT current_user, rolsuper ...")[0]
        check(not is_super, f"{u.name} is not a superuser (backend pid {u.pid})")

    query = {
        a: ("SELECT d.code, round(avg(t.speed), 1) FROM telemetry_sample t JOIN drivers d USING (driverid) "
            "GROUP BY d.code ORDER BY 2 DESC LIMIT 1", "fastest average speed, 8.9M telemetry rows"),
        b: ("SELECT r.name, round(100 * avg((t.brake)::int), 1) FROM telemetry_sample t "
            "JOIN session s USING (session_id) JOIN races r USING (raceid) "
            "GROUP BY r.name ORDER BY 2 DESC LIMIT 1", "race with most braking, 8.9M telemetry rows"),
    }
    span = {}

    def timed(u: User):
        t = time.perf_counter()
        u._run(*query[u])
        span[u] = (t, time.perf_counter())

    futures = [u.thread.submit(timed, u) for u in (a, b)]
    watch.wait_until(lambda rows: len(rows) == 2 and all(r[2] == "active" for r in rows),
                     "both users are running a query at this moment")
    for f in futures:
        f.result()
    overlap = min(e for _, e in span.values()) - max(s for s, _ in span.values())
    took = ", ".join(f"{u.name} {1000 * (e - s):.0f} ms" for u, (s, e) in span.items())
    check(overlap > 0, f"the queries overlapped for {1000 * overlap:.0f} ms ({took})")

    a.run("BEGIN")
    try:
        a.run("DELETE FROM laptimes WHERE raceid = 1100")
        denied = False
    except errors.InsufficientPrivilege:
        denied = True
    finally:
        a.run("ROLLBACK")
    check(denied, "race data is read-only for these users")


def scene_mvcc(a: User, b: User, watch: Watcher) -> None:
    reset_points(a)
    a.run("BEGIN")
    a.run(f"UPDATE demo.penalty_points SET points = points + 2 WHERE driverid = {VER}",
          "UPDATE penalty_points SET points = points + 2  (VER)")
    t = time.perf_counter()
    before = b.run(f"SELECT points, xmin FROM demo.penalty_points WHERE driverid = {VER}",
                   "SELECT points, xmin  (VER)")[0]
    waited = 1000 * (time.perf_counter() - t)
    a.run("COMMIT")
    after = b.run(f"SELECT points, xmin FROM demo.penalty_points WHERE driverid = {VER}",
                  "SELECT points, xmin  (VER)")[0]
    check(before[0] == 3, f"no dirty read: {b.name} saw the old version (3) and "
                          f"did not wait for the writer ({waited:.1f} ms)")
    check(after[0] == 5 and after[1] != before[1],
          f"after COMMIT, {b.name} sees a new row version (xmin {before[1]} -> {after[1]})")


def scene_lost_update(a: User, b: User, watch: Watcher) -> None:
    emit("note", "Start: 3 points. Alice adds 2, Bob adds 3. The correct total is 8.")
    emit("note", "Without a lock: both read first, then both write")
    reset_points(a)
    a.run("BEGIN")
    b.run("BEGIN")
    seen_a = a.run(read_points(VER), "SELECT points  (VER)")[0][0]
    seen_b = b.run(read_points(VER), "SELECT points  (VER)")[0][0]
    for u, seen, add in ((a, seen_a, 2), (b, seen_b, 3)):
        u.run(f"UPDATE demo.penalty_points SET points = {seen + add} WHERE driverid = {VER}",
              f"UPDATE penalty_points SET points = {seen + add}  ({seen} + {add})")
        u.run("COMMIT")
    final = points(a, VER)
    check(final == 6, f"LOST UPDATE: the total is {final}, not 8. Alice's 2 points vanished")

    emit("note", "With a row lock: SELECT ... FOR UPDATE")
    reset_points(a)
    a.run("BEGIN")
    b.run("BEGIN")
    seen_a = a.run(read_points(VER, " FOR UPDATE"), "SELECT points ... FOR UPDATE  (VER)")[0][0]
    blocked = b.start(read_points(VER, " FOR UPDATE"), "SELECT points ... FOR UPDATE  (VER)")
    watch.until_blocked(b)
    a.run(f"UPDATE demo.penalty_points SET points = {seen_a + 2} WHERE driverid = {VER}",
          f"UPDATE penalty_points SET points = {seen_a + 2}  ({seen_a} + 2)")
    a.run("COMMIT")
    seen_b = blocked.result()[0][0]
    b.run(f"UPDATE demo.penalty_points SET points = {seen_b + 3} WHERE driverid = {VER}",
          f"UPDATE penalty_points SET points = {seen_b + 3}  ({seen_b} + 3)")
    b.run("COMMIT")
    final = points(a, VER)
    check(final == 8, f"the total is {final}: Bob waited, then read Alice's committed value")


def scene_deadlock(a: User, b: User, watch: Watcher) -> None:
    def add(driver: str) -> str:
        return f"UPDATE demo.penalty_points SET points = points + 1 WHERE driverid = {driver}"

    def label(code: str) -> str:
        return f"UPDATE penalty_points SET points = points + 1  ({code})"

    reset_points(a)
    a.run("BEGIN")
    b.run("BEGIN")
    a.run(add(VER), label("VER"))
    b.run(add(PER), label("PER"))
    pending = {a: a.start(add(PER), label("PER"))}
    watch.until_blocked(a)
    pending[b] = b.start(add(VER), label("VER"))

    victim = None
    for u, future in pending.items():
        try:
            future.result(timeout=15)
        except errors.DeadlockDetected:
            victim = u
    check(victim is not None, f"PostgreSQL found the cycle and aborted {victim.name if victim else '?'}")
    survivor = b if victim is a else a
    survivor.run("COMMIT")
    victim.run("ROLLBACK")
    victim.say("(retry the whole transaction)")
    victim.run("BEGIN")
    victim.run(add(VER), label("VER"))
    victim.run(add(PER), label("PER"))
    victim.run("COMMIT")
    totals = points(a, VER), points(a, PER)
    check(totals == (5, 5), f"after the retry both changes are in: VER {totals[0]}, PER {totals[1]}")


SCENES = {
    1: ("Two users, two queries, same moment", scene_queries),
    2: ("MVCC: readers do not wait for writers", scene_mvcc),
    3: ("Lost update, and the lock that prevents it", scene_lost_update),
    4: ("Deadlock: detected, one victim, retry", scene_deadlock),
}


@contextmanager
def connected() -> Iterator[tuple[User, User, Watcher]]:
    """The two users and the watcher, with the penalty points put back afterwards."""
    a, b = User("alice", 0), User("bob", 1)
    watch = Watcher([a, b])
    try:
        yield a, b, watch
    finally:
        # If a scene stopped early, a statement may still be waiting on a lock: cancel it, then
        # close, which rolls back any open transaction.
        for u in (a, b):
            u.conn.cancel_safe()
            u.close()
        reset_points(watch)
        watch.conn.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--pause", action="store_true", help="wait for Enter before each scene")
    ap.add_argument("--scene", help="comma-separated scene numbers, e.g. 1,3 (default: all)")
    args = ap.parse_args()
    try:
        wanted = [int(s) for s in args.scene.split(",")] if args.scene else list(SCENES)
        scenes = [(n, *SCENES[n]) for n in wanted]
    except (ValueError, KeyError):
        ap.error(f"--scene takes numbers from {min(SCENES)} to {max(SCENES)}")

    try:
        with connect("alice", "preflight") as conn:
            has_telemetry = conn.execute("SELECT EXISTS (SELECT FROM telemetry_sample)").fetchone()[0]
    except psycopg.OperationalError as exc:
        sys.exit(f"could not connect: {exc}\nIs the database up, and has `make sql` created the two users?")
    if not has_telemetry:
        sys.exit("telemetry_sample is empty: run `make telemetry` first")

    failed = False
    try:
        with connected() as (a, b, watch):
            for n, title, scene in scenes:
                if args.pause:
                    input(f"\n[Enter] for scene {n}: {title} ")
                print(f"\n{'=' * 118}\nScene {n}. {title}\n{'=' * 118}")
                print(f"{'':10}{a.name + f' (pid {a.pid})':<{WIDTH}}{b.name} (pid {b.pid})\n")
                scene(a, b, watch)
    except AssertionError as exc:
        failed = True
        print(f"\nStopped: {exc}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
