"""Thread-owned FNV index worker; UI consumes results on its own thread."""
from queue import PriorityQueue, Queue, Empty
from threading import Thread, Event
from itertools import count
from concurrent.futures import ThreadPoolExecutor
from .native_record_cache import NativeRecordCache
from .native_index_resources import resource_policy, configure_connection
from .native_plugins.records.fnv_records import RecordIndex

class NativeIndexWorker:
    def __init__(self, database, paths, max_reader_workers=None):
        self.resources=resource_policy(max_reader_workers=max_reader_workers)
        self.cache=NativeRecordCache(self.resources.cache_bytes)
        self.requests=PriorityQueue()
        self.results=Queue()
        self.stop=Event()
        self.sequence=count()
        self.thread=Thread(target=self._run,args=(database,tuple(paths)),daemon=True)
        self.thread.start()

    def request(self, origin, local_id, provider=None):
        if self.stop.is_set():raise RuntimeError("worker closed")
        ticket=next(self.sequence)
        self.requests.put((0,ticket,origin,local_id,provider))
        return ticket

    def _run(self,database,paths):
        index=None
        pool=None
        try:
            index=RecordIndex(database)
            configure_connection(index.db,self.resources)
            report=index.refresh(paths,headers_only=True)
            self.results.put(("ready",None,report))
            background=True
            # Each reader owns a separate SQLite connection; only this
            # coordinator persists metadata.
            def decode(item):
                # Read-only connections avoid schema writes and writer contention.
                import sqlite3
                from pathlib import Path
                reader=RecordIndex.__new__(RecordIndex)
                reader.db=sqlite3.connect(Path(database).resolve().as_uri()+"?mode=ro",uri=True)
                reader.db.execute("PRAGMA busy_timeout=5000")
                reader.db.execute("PRAGMA query_only=ON")
                reader.db.execute("PRAGMA cache_size="+str(-self.resources.sqlite_cache_kib))
                try:
                    reader.order=list(index.order)
                    reader.paths=dict(index.paths)
                    return reader.decode_record(item["origin"],item["local_id"],item["provider"])
                finally:
                    reader.close()
            pool=ThreadPoolExecutor(max_workers=self.resources.reader_workers)
            pending={}
            failed=set()
            while not self.stop.is_set():
                try:
                    _,ticket,origin,local_id,provider=self.requests.get(timeout=0 if background else .1)
                except Empty:
                    if background:
                        for key,future in list(pending.items()):
                            if not future.done():continue
                            del pending[key]
                            try:
                                row=future.result()
                                with index.db:
                                    index.db.execute("UPDATE fnv_records_v1 SET editor_id=?,payload_sha256=? WHERE provider=? AND origin=? AND local_id=?",
                                        (row["editor_id"],row["payload_sha256"],key[2],key[0],key[1]))
                            except Exception as exc:
                                failed.add(key)
                                self.results.put(("metadata_errors",None,[{"key":key,"error":str(exc)}]))
                        for item in index.pending_metadata(limit=min(4096,self.resources.pending_limit+len(failed))):
                            key=(item["origin"],item["local_id"],item["provider"])
                            if key not in pending and key not in failed and len(pending)<self.resources.pending_limit:
                                pending[key]=pool.submit(decode,item)
                        background=bool(pending)
                        if background:self.stop.wait(.01)
                    continue
                try:
                    key=(origin.casefold(),local_id,provider.casefold() if provider else None)
                    generation=self.cache.snapshot_generation()
                    row=self.cache.get(key)
                    if row is None:
                        row=index.enrich_record(origin,local_id,provider)
                        self.cache.put(key,row,generation)
                    self.results.put(("record",ticket,row))
                except Exception as exc:
                    self.results.put(("error",ticket,str(exc)))
        except Exception as exc:
            self.results.put(("fatal",None,str(exc)))
        finally:
            self.stop.set()
            if pool is not None:pool.shutdown(wait=True,cancel_futures=True)
            if index is not None:index.close()

    def poll(self,limit=32):
        events=[]
        for _ in range(limit):
            try:events.append(self.results.get_nowait())
            except Empty:break
        return events

    def close(self):
        self.stop.set()
        self.cache.invalidate()
        # Never block the desktop event loop; caller may poll thread.is_alive().
