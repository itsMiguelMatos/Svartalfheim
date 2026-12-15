@echo off
if not defined FORJA_HOME set "FORJA_HOME=D:\Forja"
if exist "%FORJA_HOME%\dist\Forja3D\Forja3D.exe" (start "" "%FORJA_HOME%\dist\Forja3D\Forja3D.exe") else (echo Execute INSTALAR.cmd primeiro. & pause)
