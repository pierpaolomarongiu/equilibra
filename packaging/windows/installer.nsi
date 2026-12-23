Unicode true
RequestExecutionLevel user
!include "x64.nsh"
!include "MUI2.nsh"
Name "Equilibra 0.1.0"
OutFile "Equilibra-0.1.0-Windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Equilibra"
SetCompressor lzma
CRCCheck force
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Italian"
Function .onInit
  SetRegView 64
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "È necessario Windows a 64 bit."
    Abort
  ${EndIf}
FunctionEnd
Section
  SetOutPath "$INSTDIR"
  File /r "payload\*"
  CreateShortcut "$SMPROGRAMS\Equilibra.lnk" "$INSTDIR\pythonw.exe" '"$INSTDIR\main.py"' "$INSTDIR\pythonw.exe"
  CreateShortcut "$DESKTOP\Equilibra.lnk" "$INSTDIR\pythonw.exe" '"$INSTDIR\main.py"' "$INSTDIR\pythonw.exe"
  WriteUninstaller "$INSTDIR\Disinstalla.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Equilibra" "DisplayName" "Equilibra"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Equilibra" "DisplayVersion" "0.1.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Equilibra" "UninstallString" '"$INSTDIR\Disinstalla.exe"'
SectionEnd
Section "Uninstall"
  SetRegView 64
  Delete "$SMPROGRAMS\Equilibra.lnk"
  Delete "$DESKTOP\Equilibra.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Equilibra"
  !include "remove.nsh"
  Delete "$INSTDIR\Disinstalla.exe"
  RMDir "$INSTDIR"
SectionEnd
