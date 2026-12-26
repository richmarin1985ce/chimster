"""Plugin-set resolution and conservative native ESP creation."""
import struct
from pathlib import Path
from .native_profiles import canonical_profile, PROFILES
from .header_index import read_header
from .loadorder import dependency_order
from .native_save import save

def resolve(profile, directory, selected):
    profile = canonical_profile(profile)
    files = {}
    for p in Path(directory).iterdir():
        if p.is_file() and p.suffix.lower() in (".esm", ".esp", ".esl"):
            key = p.name.casefold()
            if key in files:
                raise ValueError("Ambiguous plugin: " + p.name)
            files[key] = p
    headers, visiting = {}, set()
    def visit(name):
        key = name.casefold()
        if key in visiting:raise ValueError("Circular dependency: " + name)
        if key in headers:return
        if key not in files:raise ValueError("Missing master: " + name)
        if len(visiting)>=254:raise ValueError("Dependency depth exceeded")
        visiting.add(key)
        try:
            masters,flags,_=read_header(profile,files[key])
            for master in masters:visit(master)
            headers[key]={"name":files[key].name,"masters":masters,"flags":flags}
        finally:visiting.remove(key)
    for name in selected:visit(name)
    def priority(row):
        p=files[row["name"].casefold()]
        base=p.name.casefold() in ("falloutnv.esm","oblivion.esm","fallout3.esm","skyrim.esm")
        return (0 if base else 1 if row["flags"]&1 or p.suffix.lower()==".esm" else 2,
                p.stat().st_mtime_ns,p.name.casefold())
    # Sort the entire discovered closure rather than each selected root's subtree.
    names=dependency_order(sorted(headers.values(),key=priority))
    return tuple(files[n.casefold()] for n in names)

def esp_bytes(profile, destination, masters, *, count=0):
    profile = canonical_profile(profile)
    versions = {"new-vegas": 1.34, "oblivion": 1.0}
    if profile not in versions:
        raise ValueError("New ESP creation is limited to New Vegas and classic Oblivion")
    path = Path(destination)
    if path.suffix.lower() != ".esp":
        raise ValueError("New plugin must have an ESP extension")
    masters = tuple(Path(p) for p in masters)
    names = [p.name.casefold() for p in masters]
    if len(names) != len(set(names)) or len(names) > 254 or path.name.casefold() in names:
        raise ValueError("Invalid master list")
    def part(tag, data):
        return struct.pack("<4sH", tag, len(data)) + data
    payload = part(b"HEDR", struct.pack("<fII", versions[profile], count, 0x800))
    for p in masters:
        payload += part(b"MAST", p.name.encode("cp1252") + bytes(1))
        payload += part(b"DATA", struct.pack("<Q", p.stat().st_size))
    header = struct.pack("<4sIII", b"TES4", len(payload), 0, 0) + bytes(PROFILES[profile].record_header - 16)
    return header + payload

def create_esp(profile, destination, masters):
    path=Path(destination)
    save(profile,esp_bytes(profile,path,masters),path)
    return path
