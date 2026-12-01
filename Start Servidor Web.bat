@echo off
REM Inicia CallCenterParte2 con su propio entorno virtual (.venv)
REM La terminal queda abierta al final para poder leer cualquier error.
REM Usa el puerto 8001 porque el 8000 lo ocupa otro proyecto en este equipo.

REM Trabajar siempre en la carpeta de este archivo
cd /d "%~dp0"
echo Carpeta del proyecto: %CD%

if not exist ".venv\Scripts\python.exe" (
    echo Creando el entorno virtual .venv con Python 3.13...
    py -3.13 -m venv .venv
)

".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
".venv\Scripts\python.exe" manage.py migrate
".venv\Scripts\python.exe" manage.py preparar_demo
".venv\Scripts\python.exe" manage.py check

echo.
echo ==========================================================
echo  Abra en el navegador:  http://127.0.0.1:8001/
echo  API REST:               http://127.0.0.1:8001/api/
echo  Documentacion Swagger:  http://127.0.0.1:8001/api/docs/
echo  Para detener el servidor presione Ctrl+C
echo ==========================================================
echo.
".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8001

echo.
echo El servidor se detuvo. Revise los mensajes de arriba.
pause
