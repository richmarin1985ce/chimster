"""Plugin-set resolution and conservative native ESP creation."""
import struct
from pathlib import Path
from .native_profiles import canonical_profile, PROFILES
from .native_parser import parse, subrecords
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
    ordered, visiting, done = [], set(), set()
    def visit(name):
        key = name.casefold()
        if key in visiting:
            raise ValueError("Circular dependency: " + name)
        if key in done:
            return
        if key not in files:
            raise ValueError("Missing master: " + name)
        if len(visiting) >= 254:
            raise ValueError("Dependency depth exceeded")
        visiting.add(key)
        p = files[key]
        nodes = parse(profile, p.read_bytes())
        if not nodes or nodes[0].signature != b"TES4":
            raise ValueError("Unsupported plugin header: " + name)
        for tag, raw in subrecords(profile, nodes[0]):
            if tag == b"MAST":
                visit(raw.rstrip(bytes(1)).decode("cp1252"))
        visiting.remove(key)
        done.add(key)
        ordered.append(p)
    # Classic Bethesda games use file timestamps within master/plugin tiers.
    def priority(name):
        p = files.get(name.casefold())
        if p is None: return (2, 0, name.casefold())
        base = p.name.casefold() in ("falloutnv.esm", "oblivion.esm")
        return (0 if base else 1 if p.suffix.lower()==".esm" else 2, p.stat().st_mtime_ns, p.name.casefold())
    for name in sorted(selected, key=priority):
        visit(name)
    return tuple(ordered)

def create_esp(profile, destination, masters):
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
    payload = part(b"HEDR", struct.pack("<fII", versions[profile], 0, 0x800))
    for p in masters:
        payload += part(b"MAST", p.name.encode("cp1252") + bytes(1))
        payload += part(b"DATA", struct.pack("<Q", p.stat().st_size))
    header = struct.pack("<4sIII", b"TES4", len(payload), 0, 0) + bytes(PROFILES[profile].record_header - 16)
    save(profile, header + payload, path)
    return path
