@echo off
REM ---- one-push deploy helper (Group ATS) ----
set MSG=%*
if "%MSG%"=="" set MSG=update
git add -A
git commit -m "%MSG%"
git push
echo.
echo Pushed. Render will redeploy automatically.
