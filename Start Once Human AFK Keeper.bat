@echo off
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw "%~dp0afk_clicker.py"
) else (
    start "" python "%~dp0afk_clicker.py"
)
