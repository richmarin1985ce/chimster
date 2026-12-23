"""Shared bounded LRU for immutable native record snapshots."""
from collections import OrderedDict
from threading import RLock
from copy import deepcopy

class NativeRecordCache:
    def __init__(self, budget_bytes):
        self.budget=max(0,int(budget_bytes))
        self.bytes=0
        self.entries=OrderedDict()
        self.lock=RLock()
        self.generation=0

    def get(self,key):
        with self.lock:
            if key not in self.entries:return None
            self.entries.move_to_end(key)
            return deepcopy(self.entries[key][0])

    def put(self,key,record,generation):
        # Account for raw payload and decoded subrecord storage separately.
        size=len(record.get("payload",b""))+sum(len(v)+len(k)+128 for k,v in record.get("subrecords",()))+1024
        with self.lock:
            if generation!=self.generation or size>self.budget:return False
            old=self.entries.pop(key,None)
            if old:self.bytes-=old[1]
            while self.entries and self.bytes+size>self.budget:
                _,(_,n)=self.entries.popitem(last=False)
                self.bytes-=n
            self.entries[key]=(deepcopy(record),size)
            self.bytes+=size
            return True

    def invalidate(self):
        with self.lock:
            self.generation+=1
            self.entries.clear()
            self.bytes=0
            return self.generation

    def snapshot_generation(self):
        with self.lock:return self.generation
