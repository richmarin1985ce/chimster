# Chimster

## Download and run on Windows (x64)

**[Current compiled Windows package (December 23, build `6b4953f`)](https://github.com/richmarin1985ce/chimster/actions/runs/51426570992/artifacts/17703570736)** — a versioned ZIP containing the compiled Chimster workbench and native Nifly helper. Check [Versioned application installers](https://github.com/richmarin1985ce/chimster/actions/workflows/app-installers.yml?query=branch%3Amain) for newer successful main builds and select the `installer-windows-x64` artifact. GitHub requires sign-in to download Actions artifacts; the pinned package expires March 23, 2027.

1. Download and extract the outer artifact ZIP.
2. Verify the included SHA-256 checksum against the inner `chimster-0.2.0-dev-windows-x86_64.zip`, then extract that ZIP into a new folder.
3. Run `chimster.exe` from the extracted folder, keeping its `native` and other bundled files beside it. Use **Data…** to select game plugins and create or choose the active ESP. Keep new test ESPs outside the original game's Data directory.
4. This unsigned development preview passed hosted Windows packaging, launch and Asset Forge smoke checks. Retail ESP edit/save acceptance and bundled offline model inference remain open.

**Legacy setup (December 13, 2026):** [Chimster-Setup.exe](Chimster-Setup.exe) ([SHA-256](Chimster-Setup.exe.sha256)) is retained for historical compatibility only. It installs the older Python workbench, lacks the newer controls and compiled native helper, and should not be reinstalled to obtain today's build. Do not mistake its date for the current version. A new graphical Setup EXE is not yet distributed by this artifact.

**Developer fallback only:** click **Code** → **Download ZIP**, extract the repository completely, then double-click [`INSTALL-WINDOWS.cmd`](INSTALL-WINDOWS.cmd). Use `LAUNCH-WINDOWS.cmd` for the source folder only.

Independent hobby project: an AI-assisted Bethesda modding workshop for Morrowind, classic Oblivion, Fallout 3, New Vegas, Skyrim LE, SE/AE and VR, Fallout 4 and Fallout 4 VR. Starfield and other deferred profiles are not current release targets. No WorkKit or Endable dependency. Manual workflows must remain available.

## Supported platform
Chimster is a Windows x64 desktop application. Official preview builds and versioned installers target Windows only. Linux remains an internal source-test environment; no Linux or macOS releases or compatibility support are promised. No macOS-specific development is planned. Existing portable source code remains available under its applicable license.

## Architecture
Game-specific record adapters; isolated workspaces; semantic version control; fragment ownership and compilation; launch and supported runtime reload; native localization; audio and lip-sync; SWF/GFx and map-marker editing; validation and release packaging. AI operations are staged and reversible.

## Licensing
No third-party executables, assets or code are bundled by default. Evaluate OpenMW/OpenMW-CS (GPLv3) for reuse, and JPEXS (GPLv3+, library LGPLv3+) for UI editing. Original Chimster code is MIT licensed. Combined derivative distributions incorporating GPL-covered code must comply with the applicable GPL; separately installed tools retain their licenses. See LICENSE and docs/licensing.md. Proprietary tools remain separately installed.

See [the controlling Big Board](docs/BIG_BOARD.md) for current scope, milestone scores, blockers and acceptance gates. The [master checklist](docs/master-checklist.md) retains detailed historical requirements and evidence; docs/roadmap.md provides historical design and source references. This is early development, not a complete Creation Kit replacement.

## Run the prototype

```sh
git clone https://github.com/richmarin1985ce/chimster.git
cd chimster
python -m unittest discover -s tests -v
python -m chimster tools --game openmw
python -m chimster ui
```

The desktop shell requires Tkinter. The catalog contains 61 tool entries; cataloging is not integration. If Git is unavailable due to DNS or sandbox restrictions, use an authorized GitHub API client to read and commit files, or download a source ZIP on a network-enabled machine. Do not disable TLS or hard-code GitHub IP addresses.

## OpenMW bridge
See [OpenMW integration](docs/openmw.md). Use the desktop OpenMW bridge tab or `python -m chimster openmw discover`. The editor is separately installed; game launch uses an explicit profile. Tests use mocks and synthetic inputs until a real installation is available.

## Load order and AutoPatch
See [architecture and limitations](docs/loadorder.md). `python -m chimster loadorder profile.json --cache cache.sqlite` reads a JSON profile containing game, data_dirs (low to high priority), plugins (active order) and optional after pairs. `python -m chimster autopatch snapshot.json` produces a review-only consolidation plan from externally normalized plugin and record evidence. It does not write or deactivate plugins. Standalone mod management and LOOT-style sorting are out of active scope; the retained read-only dependency infrastructure serves native authoring and validation.

## Experimental quick-win pass
See [quick wins](docs/quick-wins.md). Run `python -m chimster --help` for new commands: tool discovery, isolated mod ZIP installs, profiles, TES3 inventory and narrow static overrides, loose-asset audit, FOMOD metadata, Git history/branches, FFDec command previews. These are experimental; do not use with original game files or production saves. Windows x64 portable previews are built through CI.

## Showcase: Fallout: Flagstaff
[Rebuild the Flagstaff demo](examples/flagstaff/README.md) entirely from Chimster, a text recipe and public USGS elevations. The provisional sample is a terrain/asset preview, not a playable New Vegas plugin. No proprietary assets bundled.

## Shared project core
See [core infrastructure](docs/core-infrastructure.md). Create a local project from the first desktop tab or `python -m chimster project create MyProject Example newvegas`. Import artifacts, build supported native record/quest plugins with persistent IDs, and roll back revisions. Dependency and version management are available in the Core management tab. Trusted extension execution is explicitly opt-in and not sandboxed. Application installer previews are generated by CI; no signed public release is claimed.
