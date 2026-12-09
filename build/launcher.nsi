Unicode true
Name "FORJA 3D"
OutFile "${OUT}/FORJA 3D.exe"
Icon "..\assets\forja.ico"
RequestExecutionLevel user
SilentInstall silent
AutoCloseWindow true
Section
 SetOutPath "$EXEDIR"
 Exec '"$EXEDIR\runtime\pythonw.exe" "$EXEDIR\app\bootstrap.py"'
 IfErrors 0 done
 MessageBox MB_ICONSTOP "Falha ao abrir o runtime. Extraia toda a pasta do FORJA 3D."
 done:
SectionEnd
