@echo off
chcp 65001 >nul
cd /d "%~dp0"
python news_parser.py --open %*
pause
