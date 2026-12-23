"""Conservative resource policy for native index workers on x86 and x86-64."""
import os
import struct
from dataclasses import dataclass

@dataclass(frozen=True)
class IndexResources:
    address_bits: int
    reader_workers: int
    cache_bytes: int
    sqlite_cache_kib: int
    pending_limit: int

def resource_policy(cpu_count=None, address_bits=None, max_reader_workers=None):
    bits=struct.calcsize("P")*8 if address_bits is None else address_bits
    if bits not in (32,64):raise ValueError("unsupported address width")
    cores=max(1,int(cpu_count if cpu_count is not None else (os.cpu_count() or 1)))
    default=min(4 if bits==32 else 8,max(1,cores-1))
    ceiling=8 if bits==32 else 32
    workers=default if max_reader_workers is None else int(max_reader_workers)
    if not 1<=workers<=ceiling:raise ValueError(f"reader workers must be between 1 and {ceiling}")
    return IndexResources(bits,workers,(64 if bits==32 else 256)*1024**2,
                          8192 if bits==32 else 32768,workers*2)

def configure_connection(connection, resources):
    """Configure a worker-owned connection; one writer, concurrent WAL readers."""
    connection.execute("PRAGMA busy_timeout=5000")
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA cache_size="+str(-resources.sqlite_cache_kib))
    connection.execute("PRAGMA mmap_size=0")
    connection.execute("PRAGMA foreign_keys=ON")
