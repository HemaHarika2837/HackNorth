@echo off
rem Starts the TrueTag demo at http://localhost:8501
cd /d "%~dp0"
set PYTHONPATH=
.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501
