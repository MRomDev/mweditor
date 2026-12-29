@echo off
setlocal
rem Builds ..\mod\MWELiveView.dll, the MSCLoader mod the Corris Live plugin installs, against
rem a My Winter Car folder with MSCLoader installed (its Managed assemblies are referenced only,
rem nothing from the game is copied).
rem   build.bat "D:\Games\My Winter Car"      or: set MWC_GAME=... and run build.bat
rem Needs the .NET Framework 3.5 compiler (csc.exe) that comes with Windows.
set "HERE=%~dp0"
set "GAME=%~1"
if "%GAME%"=="" set "GAME=%MWC_GAME%"
if "%GAME%"=="" (echo Usage: build.bat "path\to\My Winter Car" & exit /b 2)
set "M=%GAME%\mywintercar_Data\Managed"
if not exist "%M%\MSCLoader.dll" (echo MSCLoader.dll not found in "%M%" & exit /b 2)
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v3.5\csc.exe"
rem the mod targets plain .NET 3.5 like MSCLoader itself (System.Core 3.5.0.0); Mono maps it at run time
"%CSC%" -nologo -target:library -optimize+ -noconfig -nowarn:1701,1702 "-out:%HERE%..\mod\MWELiveView.dll" ^
  "-r:%WINDIR%\Microsoft.NET\Framework64\v2.0.50727\System.dll" ^
  "-r:%ProgramFiles(x86)%\Reference Assemblies\Microsoft\Framework\v3.5\System.Core.dll" ^
  "-r:%M%\UnityEngine.dll" "-r:%M%\PlayMaker.dll" "-r:%M%\MSCLoader.dll" ^
  "%HERE%MweLive.cs" "%HERE%MweLiveMod.cs" || exit /b 1
echo Built ..\mod\MWELiveView.dll
