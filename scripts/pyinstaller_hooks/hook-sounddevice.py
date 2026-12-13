"""Only the ordinary x64 PortAudio DLL: no ASIO SDK or other architectures."""
from pathlib import Path
from PyInstaller.utils.hooks import get_module_file_attribute

folder = Path(get_module_file_attribute("sounddevice")).parent / "_sounddevice_data" / "portaudio-binaries"
dll = folder / "libportaudio64bit.dll"
if not dll.is_file():
    raise RuntimeError("Windows x64 sounddevice wheel with PortAudio is required")
destination = "_sounddevice_data/portaudio-binaries"
binaries = [(str(dll), destination)]
datas = [(str(folder / "README.md"), destination)]
hiddenimports = ["_sounddevice_data", "_sounddevice"]
