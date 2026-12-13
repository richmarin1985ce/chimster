Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "LogicLib.nsh"

Name "${PRODUCT_TITLE}"
OutFile "${OUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\${PRODUCT_TITLE}"
InstallDirRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show
BrandingText "${PRODUCT_TITLE} Windows Setup"
VIProductVersion "${VERSION_NUM}"
VIAddVersionKey "ProductName" "${PRODUCT_TITLE}"
VIAddVersionKey "FileDescription" "${PRODUCT_TITLE} Windows Setup"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "FileVersion" "${VERSION_TEXT}"
VIAddVersionKey "ProductVersion" "${VERSION_TEXT}"
VIAddVersionKey "LegalCopyright" "${PUBLISHER}"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install ${PRODUCT_TITLE}"
!define MUI_WELCOMEPAGE_TEXT "This setup installs the desktop application for your Windows account. Internet access is needed to download Python and required libraries if missing. No separate source ZIP or command line is required. Your project files are kept outside the installation folder."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Launch ${PRODUCT_TITLE}"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchInstalled
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  SetShellVarContext current
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "This application needs 64-bit Windows (x64)." /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}
FunctionEnd

Section "Install application"
  SetShellVarContext current
  IfFileExists "$INSTDIR\app\*.*" 0 own_dir
  IfFileExists "$INSTDIR\${PRODUCT_ID}.installed" own_dir 0
  MessageBox MB_OK|MB_ICONSTOP "The selected folder already contains an unmanaged app directory. Choose a different installation location." /SD IDOK
  SetErrorLevel 1
  Quit
  own_dir:
  CreateDirectory "$INSTDIR"
  FileOpen $0 "$INSTDIR\${PRODUCT_ID}.installed" w
  FileWrite $0 "${PRODUCT_ID}$\r$\n"
  FileClose $0
  SetOutPath "$INSTDIR\app"
  File /r "${PAYLOAD_DIR}/*"
  SetOutPath "$INSTDIR"
  File /oname=prepare-runtime.ps1 "${RUNTIME_SCRIPT}"
  File /oname=NSIS-LICENSE.txt "${NSIS_NOTICE}"
  DetailPrint "Preparing Python and application dependencies. Please wait..."
  nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -File "$INSTDIR\prepare-runtime.ps1" -AppDir "$INSTDIR\app" -Product "${APP_MODE}" -InstallDir "$INSTDIR"'
  Pop $0
  StrCmp $0 "0" setup_ok
    DetailPrint "Setup failed with result $0. Log: $INSTDIR\setup.log"
    MessageBox MB_OK|MB_ICONSTOP "Setup could not complete. See $INSTDIR\setup.log. Correct the error and run this installer again." /SD IDOK
    SetErrorLevel 1
    Quit
  setup_ok:
  IfFileExists "$INSTDIR\app\.venv\Scripts\pythonw.exe" python_ok 0
    MessageBox MB_OK|MB_ICONSTOP "The virtual environment is incomplete. See $INSTDIR\setup.log." /SD IDOK
    SetErrorLevel 1
    Quit
  python_ok:
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "DisplayName" "${PRODUCT_TITLE}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "DisplayVersion" "${VERSION_TEXT}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}" "NoRepair" 1
  CreateDirectory "$DOCUMENTS\${PRODUCT_TITLE}"
  CreateDirectory "$SMPROGRAMS\${PRODUCT_TITLE}"
  SetOutPath "$DOCUMENTS\${PRODUCT_TITLE}"
  CreateShortCut "$SMPROGRAMS\${PRODUCT_TITLE}\${PRODUCT_TITLE}.lnk" "$INSTDIR\app\.venv\Scripts\pythonw.exe" '"$INSTDIR\app\windows_launch.py"'
  CreateShortCut "$SMPROGRAMS\${PRODUCT_TITLE}\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
  CreateShortCut "$DESKTOP\${PRODUCT_TITLE}.lnk" "$INSTDIR\app\.venv\Scripts\pythonw.exe" '"$INSTDIR\app\windows_launch.py"'
  System::Call 'user32::SendMessageTimeoutW(p 0xffff, i 0x1a, p 0, w "Environment", i 2, i 5000, *p .r0)'
  DetailPrint "${PRODUCT_TITLE} was installed successfully."
SectionEnd

Function LaunchInstalled
  ExecShell "open" "$SMPROGRAMS\${PRODUCT_TITLE}\${PRODUCT_TITLE}.lnk"
FunctionEnd

Section "Uninstall"
  SetShellVarContext current
  IfFileExists "$INSTDIR\${PRODUCT_ID}.installed" un_own 0
    MessageBox MB_OK|MB_ICONSTOP "Installation marker not found. No files were removed." /SD IDOK
    SetErrorLevel 1
    Quit
  un_own:
  Delete "$DESKTOP\${PRODUCT_TITLE}.lnk"
  Delete "$SMPROGRAMS\${PRODUCT_TITLE}\${PRODUCT_TITLE}.lnk"
  Delete "$SMPROGRAMS\${PRODUCT_TITLE}\Uninstall.lnk"
  RMDir "$SMPROGRAMS\${PRODUCT_TITLE}"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${PRODUCT_ID}"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\prepare-runtime.ps1"
  Delete "$INSTDIR\NSIS-LICENSE.txt"
  Delete "$INSTDIR\setup.log"
  Delete "$INSTDIR\${PRODUCT_ID}.installed"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
