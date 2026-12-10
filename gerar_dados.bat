@echo off
REM Gera os dados ficticios de simulacao (100 usuarios e 500 solicitacoes) para o dashboard.
REM Os testes feitos pelo site sao mantidos.
cd /d "%~dp0"
echo Feche as janelas do iniciar.bat antes de continuar.
pause
py -m banco.gerar_dados
echo.
echo Pronto. Abra o iniciar.bat para ver o painel.
pause
