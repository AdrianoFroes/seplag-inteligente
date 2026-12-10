@echo off
REM Sobe a API (FastAPI) e o site (Streamlit) em duas janelas.
REM Uso: clique duas vezes neste arquivo ou rode "iniciar.bat" no terminal.
cd /d "%~dp0"
start "SEPLAG - API (porta 8000)" cmd /k py -m uvicorn backend.main:app --reload
timeout /t 3 /nobreak >nul
start "SEPLAG - Site (porta 8501)" cmd /k py -m streamlit run frontend/app.py
echo.
echo API:  http://localhost:8000/docs
echo Site: http://localhost:8501
echo Para parar, feche as duas janelas (ou Ctrl+C em cada uma).
