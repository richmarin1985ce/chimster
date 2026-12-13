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
