@echo off
choice /C ADC /N /M "[A] Activar restauracion de luz  [D] Desactivar  [C] Cancelar: "
if errorlevel 3 exit /b
if errorlevel 2 (
    python -B "%~dp0Restaurar luz.pyw" desactivar
) else (
    python -B "%~dp0Restaurar luz.pyw" activar
)
pause
