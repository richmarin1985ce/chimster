"""Embedded, bounded concept-art references; no automatic image-to-geometry claim."""
from base64 import b64decode,b64encode
from binascii import Error
from hashlib import sha256
from io import BytesIO
from pathlib import Path

MAX_IMAGE=8*1024*1024

def _inspect(raw):
    from PIL import Image
    if not 0<len(raw)<=MAX_IMAGE:raise ValueError("Concept image exceeds 8 MiB limit")
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.format not in ("PNG","JPEG") or not 1<=im.width<=4096 or not 1<=im.height<=4096:
                raise ValueError("Use a PNG or JPEG up to 4096 pixels per side")
            fmt=im.format;im.verify()
    except (OSError,Image.DecompressionBombError) as e:raise ValueError("Invalid concept image") from e
    return fmt

def reference(path):
    p=Path(path)
    if not p.is_file() or p.stat().st_size>MAX_IMAGE:raise ValueError("Expected a bounded concept image file")
    raw=p.read_bytes()
    return {"name":p.name,"sha256":sha256(raw).hexdigest(),"format":_inspect(raw),
            "image":b64encode(raw).decode("ascii")}

def decode(ref):
    if not isinstance(ref,dict) or set(ref)!={"name","sha256","format","image"} or not isinstance(ref["name"],str) or not 1<=len(ref["name"])<=255 or any(c in ref["name"] for c in "/\\\x00"):
        raise ValueError("Invalid concept reference")
    if not isinstance(ref["image"],str) or len(ref["image"])>((MAX_IMAGE+2)//3)*4:
        raise ValueError("Invalid concept image encoding")
    try:raw=b64decode(ref["image"],validate=True)
    except (Error,ValueError) as e:raise ValueError("Invalid concept image encoding") from e
    if sha256(raw).hexdigest()!=ref["sha256"] or _inspect(raw)!=ref["format"]:
        raise ValueError("Concept image checksum or format mismatch")
    return raw
