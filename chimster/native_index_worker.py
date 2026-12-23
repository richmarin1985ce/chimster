"""Thread-owned FNV index worker; UI consumes results on its own thread."""
from queue import PriorityQueue, Queue, Empty
from threading import Thread, Event
from itertools import count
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
        try:
            index=RecordIndex(database)
            configure_connection(index.db,self.resources)
            report=index.refresh(paths,headers_only=True)
            self.results.put(("ready",None,report))
            background=True
            while not self.stop.is_set():
                try:
                    _,ticket,origin,local_id,provider=self.requests.get(timeout=0 if background else .1)
                except Empty:
                    if background:
                        batch=index.enrich_batch(limit=1,cancelled=self.stop.is_set)
                        background=bool(batch["completed"])
                        if batch["errors"]:self.results.put(("metadata_errors",None,batch["errors"]))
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
