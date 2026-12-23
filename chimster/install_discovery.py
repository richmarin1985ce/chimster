"""Read-only installation discovery helpers."""
import os
import re
from pathlib import Path

def steam_roots():
    roots=[]
    if os.name=="nt":
        import winreg
        for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
            for view in (winreg.KEY_WOW64_32KEY,winreg.KEY_WOW64_64KEY):
                try:
                    with winreg.OpenKey(hive,r"Software\Valve\Steam",0,winreg.KEY_READ|view) as key:
                        for name in ("SteamPath","InstallPath"):
                            try:roots.append(Path(winreg.QueryValueEx(key,name)[0]))
                            except OSError:pass
                except OSError:pass
    for key in ("ProgramFiles(x86)","ProgramFiles"):
        if os.environ.get(key):roots.append(Path(os.environ[key])/"Steam")
    return list(dict.fromkeys(roots))

def libraries(roots):
    found=list(roots)
    for root in roots:
        for file in (root/"steamapps/libraryfolders.vdf",root/"config/libraryfolders.vdf"):
            try:data=file.read_text(encoding="utf-8-sig")
            except (OSError,UnicodeError):continue
            for value in re.findall(r'"path"\s*"((?:\\.|[^"\\])*)"',data,re.I):
                found.append(Path(value.replace("\\\\","\\")))
    return list(dict.fromkeys(found))

def steam_candidates(appid, roots=None):
    for root in libraries(steam_roots() if roots is None else list(roots)):
        apps=root/"steamapps"
        try:data=(apps/f"appmanifest_{int(appid)}.acf").read_text(encoding="utf-8-sig")
        except (OSError,UnicodeError):continue
        match=re.search(r'"installdir"\s*"([^"]+)"',data,re.I)
        if match:
            name=match.group(1)
            if name not in (".","..") and not any(c in name for c in "/\\:"):
                yield apps/"common"/name

def validate_install(root, required_files):
    root=Path(root)
    required=tuple(required_files)
    return bool(required) and all((root/file).is_file() for file in required)

def find_by_signature(roots, required_files, cancelled=lambda:False):
    """Search caller-selected roots without following directory symlinks."""
    for root in roots:
        for directory, children, files in os.walk(root,followlinks=False):
            if cancelled():return
            children[:]=[c for c in children if c.casefold() not in ("$recycle.bin","system volume information","windows")]
            if validate_install(directory,required_files):
                yield Path(directory)
                children[:]=[]

# Steam app IDs and independent executable/master signatures.
GAME_SIGNATURES={
    "morrowind":(22320,"Morrowind.exe","Morrowind.esm","Data Files"),
    "oblivion":(22330,"Oblivion.exe","Oblivion.esm","Data"),
    "fallout3":(22370,"Fallout3.exe","Fallout3.esm","Data"),
    "fnv":(22380,"FalloutNV.exe","FalloutNV.esm","Data"),
    "skyrim":(72850,"TESV.exe","Skyrim.esm","Data"),
    "skyrimse":(489830,"SkyrimSE.exe","Skyrim.esm","Data"),
    "skyrimvr":(611670,"SkyrimVR.exe","Skyrim.esm","Data"),
    "fallout4":(377160,"Fallout4.exe","Fallout4.esm","Data"),
    "fallout4vr":(611660,"Fallout4VR.exe","Fallout4.esm","Data"),
}

def mounted_drives():
    if os.name!="nt":return []
    import ctypes
    mask=ctypes.windll.kernel32.GetLogicalDrives()
    return [Path(chr(65+i)+":\\") for i in range(26)
            if mask&(1<<i) and ctypes.windll.kernel32.GetDriveTypeW(chr(65+i)+":\\")==3]

def discover_game(profile, saved=(), search_roots=(), cancelled=lambda:False):
    """Yield verified candidates, fast metadata sources before filesystem search."""
    appid,exe,master,data=GAME_SIGNATURES[profile]
    required=(exe,str(Path(data)/master))
    seen=set()
    def verified(path):
        try:path=Path(path).resolve()
        except OSError:return None
        key=os.path.normcase(str(path))
        if key in seen or not validate_install(path,required):return None
        seen.add(key)
        return path
    from itertools import chain
    for candidate in chain(saved,steam_candidates(appid)):
        if cancelled():return
        path=verified(candidate)
        if path is not None:yield path
    for candidate in find_by_signature(search_roots,required,cancelled):
        path=verified(candidate)
        if path is not None:yield path
