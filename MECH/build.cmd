@echo off
rem Regenerates all parts, runs the checks and writes MECH\out\ (STEP, STL, FCStd, images).
set FC="C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe"
%FC% -c "import sys; sys.path.insert(0, r'%~dp0.'); import build; build.main()"
