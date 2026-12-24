"""Regression tests for actual worker scheduling and cancelled header indexing."""
import hashlib
import sqlite3
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing

from chimster.native_plugins.records.fnv_records import HEADER, RecordIndex
from chimster.native_index_worker import NativeIndexWorker


def sub(k, v):
    return struct.pack("<4sH", k, len(v)) + v


def rec(k, body=b"", form=0, flags=0):
    return HEADER.pack(k, len(body), flags, form, 0, 15, 0) + body


def make(path, count, master=None, bad_id=None):
    header = sub(b"HEDR", struct.pack("<fII", 1.34, count+1, 0x1900))
    if master:
        header += sub(b"MAST", master.encode()+b"\0")+sub(b"DATA", bytes(8))
    body = b"".join(rec(b"GMST", sub(b"EDID", f"iChimsterTest{i}".encode() +
                  (b"" if i == bad_id else b"\0")) +
                  sub(b"DATA", struct.pack("<i", i)), 0x800+i)
                   for i in range(count))
    group = struct.pack("<4sI4sIII", b"GRUP", len(body)+24, b"GMST", 0, 0, 0)+body
    path.write_bytes(rec(b"TES4", header, flags=0 if master else 1)+group)


class NativeWorkerTests(unittest.TestCase):
    def test_keyset_pages_and_cancelled_refresh(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            a, b = p/"Base.esm", p/"Patch.esp"
            make(a, 35)
            make(b, 15, a.name)
            idx = RecordIndex(p/"cache.sqlite")
            try:
                counter = 0
                def cancel():
                    nonlocal counter
                    counter += 1
                    return counter > 8
                with self.assertRaises(InterruptedError):
                    idx.refresh([a, b], headers_only=True, cancelled=cancel)
                self.assertEqual(idx.db.execute("SELECT count(*) FROM fnv_records_v1").fetchone()[0], 0)
                self.assertEqual(idx.refresh([a,b], headers_only=True)["records"], 50)
                rows, cursor = [], None
                while True:
                    batch = idx.pending_metadata(limit=7, after=cursor)
                    if not batch:
                        break
                    rows.extend(batch)
                    cursor = batch[-1]["provider"], batch[-1]["offset"]
                self.assertEqual(len(rows), 35)
                self.assertEqual(len({(r["origin"], r["local_id"]) for r in rows}), 35)
                self.assertEqual(sum(r["provider"] == "patch.esp" for r in rows), 15)
            finally:
                idx.close()

    def check_workers(self, workers):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); a, b = p/"Base.esm", p/"Patch.esp"
            make(a, 64, bad_id=48); make(b, 16, a.name)
            original = {x.name: hashlib.sha256(x.read_bytes()).hexdigest() for x in [a,b]}
            db = p/"worker.sqlite"
            calls, issues = [], []
            pending = RecordIndex.pending_metadata
            def counted(index, *args, **kwargs):
                calls.append(kwargs.get("after"))
                return pending(index, *args, **kwargs)
            with patch.object(RecordIndex, "pending_metadata", counted):
                worker = NativeIndexWorker(db, [a,b], max_reader_workers=workers)
                try:
                    ready = reply = ticket = None
                    n = 0
                    deadline = time.monotonic()+30
                    while time.monotonic() < deadline:
                        for event, key, result in worker.poll():
                            if event == "ready":
                                ready = result
                                ticket = worker.request(a.name, 0x805)
                            elif event == "record" and key == ticket:
                                reply = result
                            elif event == "metadata_errors":
                                issues.extend(result)
                            elif event in ("error","fatal"):
                                self.fail(str(result))
                        if ready and reply:
                            with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro", uri=True)) as ro:
                                n = ro.execute("SELECT count(*) FROM fnv_records_v1 WHERE payload_sha256 IS NOT NULL").fetchone()[0]
                            if n == 63 and issues and len(calls)>=2:
                                break
                        time.sleep(.03)
                    self.assertEqual(ready["records"],80)
                    self.assertEqual(reply["provider"],"patch.esp")
                    self.assertEqual(reply["editor_id"],"iChimsterTest5")
                    self.assertEqual(n,63)
                    self.assertEqual(len(issues),1)
                    self.assertEqual(len(calls),2, calls)
                    self.assertEqual(original,{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in [a,b]})
                finally:
                    worker.close()
                    worker.thread.join(10)
                    self.assertFalse(worker.thread.is_alive())

    def test_one_worker(self):
        self.check_workers(1)

    def test_default_workers(self):
        self.check_workers(None)
