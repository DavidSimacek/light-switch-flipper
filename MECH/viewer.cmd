@echo off
rem Regenerates MECH\out\viewer.html (interactive three.js assembly viewer). Runs the build checks too.
set FC="C:\Program Files\FreeCAD 1.0\bin\freecadcmd.exe"
%FC% -c "import sys; sys.path.insert(0, r'%~dp0.'); import viewer; viewer.main()"
