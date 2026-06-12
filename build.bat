@echo off
REM FilterFlash Build Script (Windows)

echo FilterFlash v7.0.0 Build
echo ========================

REM Detect architecture
for /f "tokens=2 delims= " %%A in ('wmic os get osarchitecture') do set ARCH=%%A
echo Target: Windows %ARCH%

REM Build Go library
echo Building Go FFI library...
go build -buildmode=c-shared -o filterflash.dll filterflash.go

if exist filterflash.dll (
    echo OK: Built filterflash.dll
    dir filterflash.dll
) else (
    echo ERROR: Build failed
    exit /b 1
)

echo.
echo Ready to use:
echo   Python: python filterflash.py
echo   Go:     import 'filterflash'
echo   C/FFI:  LoadLibrary('filterflash.dll')
