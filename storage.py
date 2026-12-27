"""The files in the spins folder: every spin, and how often each method was right."""
import csv
import json
import os
import sys
from datetime import datetime

from language import t
from methods import Learner, facts
from settings import SPINS

LOG_FILE = SPINS / "spins.json"
RECORD_FILE = SPINS / "methods.json"   # how often each method was right, kept when the window closes


def one_at_a_time():
    """Two windows would overwrite each other's spins, so only one may run. Windows drops the lock on exit."""
    SPINS.mkdir(exist_ok=True)
    lock = open(SPINS / ".lock", "a+")
    try:
        lock.seek(0)
        if sys.platform == "win32":
            import msvcrt
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.close()
        raise SystemExit(t("The app is already open. Close that window first."))
    return lock


def parse_spins(path):
    """The spins in a file. ValueError if it is damaged."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not all(isinstance(r, dict) and {"id", "session", "when", "number"} <= r.keys() for r in rows):
        raise ValueError("not a list of spins")
    return rows


def load_spins():
    """The saved spins. If the last save was blocked, the finished copy beside the log is newer: use that.
    A damaged file is renamed, not deleted, so it can be repaired by hand."""
    temp = LOG_FILE.with_suffix(".tmp")
    if temp.exists() and (not LOG_FILE.exists() or temp.stat().st_mtime_ns >= LOG_FILE.stat().st_mtime_ns):
        try:
            return parse_spins(temp)
        except ValueError:
            pass                                 # cut off halfway through writing
    try:
        return parse_spins(LOG_FILE) if LOG_FILE.exists() else []
    except ValueError:
        os.replace(LOG_FILE, LOG_FILE.with_name(f"spins.damaged_{datetime.now():%Y%m%d_%H%M%S}.json"))
        return []


def new_session():
    return f"screen_{datetime.now():%Y%m%d_%H%M%S}"


class Log:
    """Every spin, in one JSON file, each with its own ID. rows = this session, earlier = the ones before it."""

    def __init__(self, session):
        SPINS.mkdir(exist_ok=True)
        self.session, self.rows = session, []   # row: {"id", "when", "number" (None = unread), "pic"}
        self.unsaved = False                    # True while Windows won't let us write the log
        saved = load_spins()
        self.next_id = max((r["id"] for r in saved), default=0) + 1
        self.earlier = saved

    def new_id(self):
        self.next_id += 1
        return self.next_id - 1

    @staticmethod
    def record(id_, session, when, n):
        colour, odd_even, low_high = (None, None, None) if n is None else facts(n)
        return {"id": id_, "session": session, "when": when, "number": n,
                "colour": colour, "odd_even": odd_even, "low_high": low_high}

    def add(self, when, number, pic):
        row = {"id": self.new_id(), "when": when, "number": number, "pic": pic}
        self.rows.append(row)
        self.save()

    def answer(self, id_, number):
        """Set the number of a spin. None = it wasn't a spin, delete it."""
        for rows in (self.rows, self.earlier):
            for i, r in enumerate(rows):
                if r["id"] == id_:
                    if number is None:
                        del rows[i]
                    elif rows is self.rows:
                        r["number"] = number
                    else:
                        rows[i] = self.record(id_, r["session"], r["when"], number)
                    self.save()
                    return True
        return False

    def all_rows(self):
        """Every live spin with a number, oldest first. Spins from old recordings don't count."""
        now = [self.record(r["id"], self.session, r["when"], r["number"]) for r in self.rows]
        return [r for r in self.earlier + now if r["number"] is not None and not r["session"].startswith("video_")]

    def numbers(self):
        return [r["number"] for r in self.all_rows()]

    def reset(self):
        """Delete every saved spin for good and start empty. The next spin becomes the first one."""
        for p in (LOG_FILE, LOG_FILE.with_suffix(".tmp")):
            p.unlink(missing_ok=True)
        self.earlier, self.rows, self.next_id = [], [], 1
        self.session = new_session()
        self.save()

    def pending(self):
        """Spins without a number yet, oldest first."""
        return [r for r in self.rows if r["number"] is None]

    def older(self):
        """Spins in the backup folder that aren't in the log yet."""
        have = {(r["session"], r["when"], r["number"]) for r in self.earlier}
        found = []
        for path in sorted((SPINS / "backup").glob("*/spins.json")):
            try:
                rows = parse_spins(path)
            except (OSError, ValueError):
                continue
            for r in rows:
                key = r["session"], r["when"], r["number"]
                if r["number"] is not None and r["session"].startswith("screen_") and key not in have:
                    have.add(key)
                    found.append(r)
        return found

    def add_older(self):
        """Put the backup spins into the log, in the order they happened. Returns how many."""
        found = self.older()
        rows = [self.record(self.new_id(), r["session"], r["when"], r["number"]) for r in found]
        self.earlier = sorted(self.earlier + rows, key=lambda r: r["when"])
        if rows:
            self.save()
        return len(rows)

    def export(self):
        """A table that Excel and Google Sheets can open."""
        path = SPINS / "spins.csv"
        rows = self.all_rows()
        with open(path, "w", newline="", encoding="utf-8") as f:
            table = csv.DictWriter(f, ["id", "session", "when", "number", "colour", "odd_even", "low_high"], extrasaction="ignore")
            table.writeheader()
            table.writerows(rows)
        return path, len(rows)

    def save(self):
        """False if Windows blocks the file (open in Excel, say). The spins stay in memory for the next try."""
        rows = self.earlier + [self.record(r["id"], self.session, r["when"], r["number"]) for r in self.rows]
        text = "[\n" + ",\n".join("  " + json.dumps(r) for r in rows) + "\n]\n"
        temp = LOG_FILE.with_suffix(".tmp")      # write beside it, then swap, so a crash can't break the log
        try:
            temp.write_text(text, encoding="utf-8")
            os.replace(temp, LOG_FILE)
            self.unsaved = False
        except OSError:
            self.unsaved = True
        return not self.unsaved


# ---------- the record of every method ----------
def load_record():
    """{"spins": spins read in total, "methods": {name: [right bets, all bets]}, "recent": right bets per method, for the last spins}"""
    try:
        record = json.loads(RECORD_FILE.read_text(encoding="utf-8"))
        loaded = {"spins": int(record["spins"]),
                  "methods": {name: [int(right), int(bets)] for name, (right, bets) in record["methods"].items()}}
        recent = record.get("recent")           # missing in records from older versions
        if isinstance(recent, list) and all(isinstance(row, list) and len(row) == len(Learner.METHODS) for row in recent):
            loaded["recent"] = [[int(v) for v in row] for row in recent]
        return loaded
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"spins": 0, "methods": {}}      # no record yet, or a broken file: start a new one


def save_record(record):
    temp = RECORD_FILE.with_suffix(".tmp")
    try:
        temp.write_text(json.dumps(record, indent=1), encoding="utf-8")
        os.replace(temp, RECORD_FILE)
    except OSError:
        pass                                    # blocked by another program: the next spin tries again


def delete_record():
    """Forget every past spin that the methods were scored on."""
    for p in (RECORD_FILE, RECORD_FILE.with_suffix(".tmp")):
        p.unlink(missing_ok=True)
