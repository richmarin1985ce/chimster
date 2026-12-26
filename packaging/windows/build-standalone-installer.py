"""Compile the offline installer from a verified Chimster.exe."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe",type=Path)
    parser.add_argument("--output",type=Path,default=Path("release-output/Chimster-Setup.exe"))
    args=parser.parse_args()
    exe=args.exe.resolve(strict=True)
    digest=exe.with_name(exe.name+".sha256").read_text(encoding="ascii").split()[0]
    if hashlib.sha256(exe.read_bytes()).hexdigest()!=digest:
        raise ValueError("Executable checksum mismatch")
    compiler=os.environ.get("MAKENSIS") or shutil.which("makensis")
    if not compiler:raise SystemExit("Set MAKENSIS to your NSIS compiler path")
    out=args.output.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    prefix="/" if os.name=="nt" else "-"
    subprocess.run([compiler,f"{prefix}DAPP_EXE={exe}",f"{prefix}DOUT_FILE={out}",
                    str(Path(__file__).with_name("standalone.nsi").resolve())],check=True)
    out.with_name(out.name+".sha256").write_text(hashlib.sha256(out.read_bytes()).hexdigest()+"  "+out.name+"\n",encoding="ascii")
if __name__=="__main__":main()
