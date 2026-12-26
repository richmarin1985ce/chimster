# Windows Setup executable
The root `Chimster-Setup.exe` is a Windows NSIS setup executable, not a batch-file wrapper or ZIP. The installer embeds the application sources, installs its own Python virtual environment and downloads prerequisites from the official package managers on demand. Setup does not require administrator privileges for the normal per-user installation. The executable is unsigned.

## Rebuild
Install NSIS 3.x and Python, then run from the repository:
```
python packaging/windows/build-installer.py --revision YOUR_COMMIT_SHA
```
The default output is the root setup EXE. Use `MAKENSIS` and `NSISDIR` environment variables for an unpacked or alternate NSIS toolchain. Recalculate the corresponding root SHA-256 file after rebuilding. The CI workflow performs a Windows install/uninstall smoke test. It is path-filtered to installer changes and can also be run manually.

Default installation is under LocalAppData/Programs/Chimster; user projects are kept in Documents/Chimster. The uninstall routine removes the installer-owned application and shortcuts, not the Documents folder. Shared prerequisite runtimes installed via Windows Package Manager are not automatically uninstalled. Setup records diagnostics in setup.log in the installation directory.

This installer installs the Python-based desktop workbench and its Python libraries. The separately built native Nifly helper is not included; this is not the full offline native-helper package.

## New consolidated runtime (0.2.1-dev onward)

The Windows application artifact now includes standalone `Chimster.exe` and its SHA-256. The frozen runtime carries the pinned native NIF helper, corresponding source, Python dependencies and third-party notices inside the executable; it still uses temporary extraction at runtime. The versioned ZIP remains for rollback testing. To extract bundled notices and native corresponding source, run `Chimster.exe --export-bundled-notices NEW_DIRECTORY` from a terminal. Models remain user downloads.

To build the **future offline setup** from a successful, verified single-file artifact on a machine with NSIS 3.x:
```
python packaging/windows/build-standalone-installer.py release-output/Chimster.exe
```
It uses `%ProgramFiles%\Chimster` (64-bit) by default, requires one elevation at installation, and installs the application EXE plus uninstaller/ownership metadata. The EXE runs without elevation. Uninstall does not delete LocalAppData settings/indexes or Documents projects. The legacy root binary and its legacy build script are unchanged. The offline setup still requires a real Windows install/uninstall acceptance test.
