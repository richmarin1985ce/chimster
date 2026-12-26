; Offline installer for the verified single-file x64 app.
Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"
Name "Chimster"
OutFile "${OUT_FILE}"
InstallDir "$PROGRAMFILES64\Chimster"
InstallDirRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "InstallLocation"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_OK "Chimster requires x64 Windows."
    Abort
  ${EndIf}
  SetRegView 64
  SetShellVarContext all
FunctionEnd
Section "Chimster"
  SetRegView 64
  SetShellVarContext all
  IfFileExists "$INSTDIR\Chimster.exe" 0 install
  IfFileExists "$INSTDIR\Chimster.installed" install 0
  MessageBox MB_OK "An unmanaged Chimster.exe exists. Choose another directory."
  Abort
  install:
  SetOutPath "$INSTDIR"
  File /oname=Chimster.exe "${APP_EXE}"
  FileOpen $0 "$INSTDIR\Chimster.installed" w
  FileWrite $0 "Chimster"
  FileClose $0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "DisplayName" "Chimster"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "DisplayIcon" "$INSTDIR\Chimster.exe"
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster" "NoRepair" 1
  CreateDirectory "$SMPROGRAMS\Chimster"
  SetOutPath "$INSTDIR"
  CreateShortCut "$SMPROGRAMS\Chimster\Chimster.lnk" "$INSTDIR\Chimster.exe"
SectionEnd
Section "Uninstall"
  SetRegView 64
  SetShellVarContext all
  IfFileExists "$INSTDIR\Chimster.installed" 0 missing
  Delete "$SMPROGRAMS\Chimster\Chimster.lnk"
  RMDir "$SMPROGRAMS\Chimster"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Chimster"
  Delete "$INSTDIR\Chimster.exe"
  Delete "$INSTDIR\Chimster.installed"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Goto done
  missing:
  MessageBox MB_OK "Installation marker not found; no files removed."
  done:
SectionEnd
