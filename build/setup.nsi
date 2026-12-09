Unicode true
!include "MUI2.nsh"
Name "FORJA 3D 0.5"
OutFile "${OUT}/FORJA_3D_0.5_Setup_x64.exe"
InstallDir "$LOCALAPPDATA\Programs\FORJA 3D"
RequestExecutionLevel user
!define MUI_ICON "..\assets\forja.ico"
!define MUI_UNICON "..\assets\forja.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"
Section
 SetOutPath "$INSTDIR"
 File /r "${PAYLOAD}\*"
 WriteUninstaller "$INSTDIR\Desinstalar.exe"
 CreateShortcut "$DESKTOP\FORJA 3D.lnk" "$INSTDIR\FORJA 3D.exe"
 CreateShortcut "$SMPROGRAMS\FORJA 3D.lnk" "$INSTDIR\FORJA 3D.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Forja3D" "DisplayName" "FORJA 3D"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Forja3D" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
SectionEnd
Section "Uninstall"
 !include "${OUT}/remove.nsh"
 Delete "$DESKTOP\FORJA 3D.lnk"
 Delete "$SMPROGRAMS\FORJA 3D.lnk"
 Delete "$INSTDIR\Desinstalar.exe"
 RMDir "$INSTDIR"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Forja3D"
SectionEnd
