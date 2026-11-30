"""Original redistributable fixtures for an independent OpenMW reader."""
import sys
import struct
from pathlib import Path
from hashlib import sha256
from chimster.tes3 import Record, sub, write_static_override
from chimster.flora import Mesh
from chimster.nif_export import export_legacy

def build(root):
    root=Path(root)
    root.mkdir(exist_ok=True)
    base=root/"Base.esm"
    patch=root/"Patch.esp"
    header=Record("TES3",0,0,sub(b"HEDR",struct.pack("<fI32s256sI",1.3,1,b"Chimster",b"Original test fixture",1))).encode()
    static=Record("STAT",0,0,sub(b"NAME",b"ChimsterProbe\0")+sub(b"MODL",b"probe.nif\0")).encode()
    base.write_bytes(header+static)
    before=sha256(base.read_bytes()).hexdigest()
    write_static_override(base,patch,"ChimsterProbe","replacement.nif")
    assert sha256(base.read_bytes()).hexdigest()==before
    mesh=Mesh([(0.,0.,0.),(128.,0.,0.),(0.,128.,0.)],[(0.,0.),(1.,0.),(0.,1.)],[((0,1,2),"probe")])
    export_legacy(mesh,root/"replacement.nif")
    (root/"fixture-sha256.txt").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in (base,patch,root/"replacement.nif")),encoding="ascii")

if __name__=="__main__":
    build(sys.argv[1])
