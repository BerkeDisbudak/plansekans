@echo off
chcp 65001 >nul
:menu
echo.
echo 1. Yerel sesler, OpenMontage ve YouTube araştırma araçlarını kur
echo 2. Kurulum durumunu göster
echo 3. Azure Neural hesabını bağla
echo 4. ElevenLabs hesabını bağla
echo 5. YouTube Studio hesabını bağla
echo 6. YouTube Data API anahtarını bağla
echo 7. Çık
choice /C 1234567 /N /M "Seçim: "
if errorlevel 7 exit /b
if errorlevel 6 goto data
if errorlevel 5 goto studio
if errorlevel 4 goto elevenlabs
if errorlevel 3 goto azure
if errorlevel 2 goto status
py -3 -X utf8 -B "%~dp0setup_studio.py" install --all
goto end
:status
py -3 -X utf8 -B "%~dp0setup_studio.py" status
goto end
:azure
py -3 -X utf8 -B "%~dp0setup_studio.py" connect azure
goto end
:elevenlabs
py -3 -X utf8 -B "%~dp0setup_studio.py" connect elevenlabs
goto end
:studio
py -3 -X utf8 -B "%~dp0setup_studio.py" connect youtube-studio
goto end
:data
py -3 -X utf8 -B "%~dp0setup_studio.py" connect youtube-data
:end
if errorlevel 1 echo İşlem tamamlanamadı. Yukarıdaki mesajı kontrol et.
pause
goto menu
