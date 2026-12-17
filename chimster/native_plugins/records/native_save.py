"""Save validated native plugin bytes without truncating the original."""
import hashlib
import os
from pathlib import Path
import tempfile
from .native_parser import parse,subrecords
from ...native_profiles import PROFILES,canonical_profile

def save(profile,data,destination,*,expected_disk_revision=None):
    profile=canonical_profile(profile)
    nodes=parse(profile,data)
    magic=b"TES3" if PROFILES[profile].family=="TES3" else b"TES4"
    if not nodes or nodes[0].signature!=magic:raise ValueError("Missing or incompatible plugin header")
    list(subrecords(profile,nodes[0]))
    def validate(nodes):
        for node in nodes:
            if node.signature in (b"TES3",b"TES4"):
                raise ValueError("Unexpected second plugin header")
            if node.signature==b"GRUP":
                if PROFILES[profile].group_header is None:raise ValueError("Unsupported group")
                validate(node.children)
            else:list(subrecords(profile,node))
    validate(nodes[1:])
    path=Path(destination)
    if path.is_symlink():raise ValueError("Refusing symlink destination")
    def check():
        if path.is_symlink():raise ValueError("Refusing symlink destination")
        if path.exists():
            if expected_disk_revision is None:raise FileExistsError(path)
            if hashlib.sha256(path.read_bytes()).hexdigest()!=expected_disk_revision:raise ValueError("File changed on disk")
        elif expected_disk_revision is not None:raise ValueError("Original file missing")
    check()
    fd,tmp=tempfile.mkstemp(prefix=".chimster-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data);f.flush();os.fsync(f.fileno())
        check()
        if expected_disk_revision is None:
            os.link(tmp,path)
        else:
            os.replace(tmp,path)
        return hashlib.sha256(data).hexdigest()
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
