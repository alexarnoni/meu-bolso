@echo off
setlocal enabledelayedexpansion

:menu
cls
echo ========================================
echo    MEU BOLSO - Controle Financeiro
echo ========================================
echo.
echo Escolha uma opcao:
echo.
echo DESENVOLVIMENTO:
echo 1. Testar localmente
echo 2. Fazer commit e push
echo 3. Deploy para VM
echo.
echo CONFIGURACAO:
echo 4. Configurar GitHub
echo 5. Configurar tudo (primeira vez)
echo.
echo 0. Sair
echo.

set /p choice="Digite sua escolha (0-5): "

if "%choice%"=="1" goto test_local
if "%choice%"=="2" goto commit_push
if "%choice%"=="3" goto deploy_vm
if "%choice%"=="4" goto setup_github
if "%choice%"=="5" goto setup_all
if "%choice%"=="0" goto exit
echo Opcao invalida. Tente novamente.
pause
goto menu

:test_local
echo.
echo Testando aplicacao localmente...
echo.

if not exist "venv" (
    echo Criando ambiente virtual...
    python -m venv venv
)

call venv\Scripts\activate.bat
pip install -r requirements.txt

echo.
echo Aplicacao iniciada!
echo Acesse: http://localhost:5000
echo Login: admin / admin123
echo Para parar: Ctrl+C
echo.

python app.py
pause
goto menu

:commit_push
echo.
echo Fazendo commit e push...
echo.

git status --porcelain >nul 2>&1
if errorlevel 1 (
    echo Nenhuma mudanca para commitar
    pause
    goto menu
)

git status
echo.
set /p commit_message="Digite a mensagem do commit: "
if "%commit_message%"=="" set commit_message=Atualizacao automatica

git add .
git commit -m "%commit_message%"
git push origin main

echo Commit e push concluidos!
pause
goto menu

:deploy_vm
echo.
echo Deploy para VM...
echo.

set VM_IP=144.22.239.128
set VM_USER=usuario

echo Fazendo upload...
scp -r . %VM_USER%@%VM_IP%:/home/usuario/meu-bolso/

echo Configurando na VM...
ssh %VM_USER%@%VM_IP% "cd /home/usuario/meu-bolso && source venv/bin/activate 2>/dev/null || python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt && chmod +x setup_security.sh && sudo ./setup_security.sh && chmod +x install_service.sh && sudo ./install_service.sh && sudo systemctl start financas && sudo systemctl enable financas"

echo.
echo Deploy concluido!
echo Acesse: http://144.22.239.128:5000
pause
goto menu

:setup_github
echo.
echo Configurando GitHub...
echo.

if not exist ".git" (
    git init
)

set /p github_user="Digite seu usuario do GitHub: "
set /p repo_name="Digite o nome do repositorio (padrao: meu-bolso): "
if "%repo_name%"=="" set repo_name=meu-bolso

git remote add origin "https://github.com/%github_user%/%repo_name%.git" 2>nul || git remote set-url origin "https://github.com/%github_user%/%repo_name%.git"

git add .
git commit -m "Initial commit: Sistema de controle financeiro"

set /p push_choice="Fazer push para GitHub? (y/N): "
if /i "%push_choice%"=="y" (
    git push -u origin main
)

echo GitHub configurado!
pause
goto menu

:setup_all
echo.
echo Configuracao completa (primeira vez)...
echo.

REM Git
git --version >nul 2>&1
if errorlevel 1 (
    echo Git nao encontrado. Instale: https://git-scm.com/download/win
    pause
    goto menu
)

REM Python
if not exist "venv" (
    python -m venv venv
)
call venv\Scripts\activate.bat
pip install -r requirements.txt

REM SSH
ssh -V >nul 2>&1
if errorlevel 1 (
    echo SSH nao encontrado. Instale Git Bash
    pause
    goto menu
)

echo.
echo Configuracao basica concluida!
echo.
echo Proximos passos:
echo 1. Configure GitHub (opcao 4)
echo 2. Teste localmente (opcao 1)
echo 3. Deploy para VM (opcao 3)
echo.
pause
goto menu

:exit
echo.
echo Ate logo!
exit /b 0
