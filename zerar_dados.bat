@echo off
REM Apaga os dados ficticios de simulacao e mantem os testes feitos pelo site.
cd /d "%~dp0"
echo Feche as janelas do iniciar.bat antes de continuar.
echo.
echo  1 - Apagar so a simulacao (mantem os testes feitos pelo site)
echo  2 - Apagar TODAS as solicitacoes (inclusive os testes)
echo.
set /p OPCAO=Escolha 1 ou 2 e tecle Enter: 
if "%OPCAO%"=="1" py -m banco.zerar_dados
if "%OPCAO%"=="2" py -m banco.zerar_dados --tudo
if not "%OPCAO%"=="1" if not "%OPCAO%"=="2" echo Opcao invalida. Nada foi apagado.
echo.
pause
