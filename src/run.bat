@echo off
echo Compressing file!
@REM Print the file being converted
python "%~dp0compress.py" %*
ping 127.0.0.1 -n 4 > nul