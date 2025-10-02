#!/bin/bash

# Cores para output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

show_menu() {
    clear
    echo -e "${BLUE}========================================"
    echo -e "    MEU BOLSO - Controle Financeiro"
    echo -e "========================================${NC}"
    echo
    echo "Escolha uma opcao:"
    echo
    echo -e "${GREEN}DESENVOLVIMENTO:${NC}"
    echo "1. Testar localmente"
    echo "2. Fazer commit e push"
    echo "3. Deploy para VM"
    echo
    echo -e "${YELLOW}CONFIGURACAO:${NC}"
    echo "4. Configurar GitHub"
    echo "5. Configurar seguranca"
    echo "6. Configurar HTTPS"
    echo "7. Instalar como servico"
    echo "8. Configurar tudo (primeira vez)"
    echo
    echo -e "${RED}MANUTENCAO:${NC}"
    echo "9. Ver status do servico"
    echo "10. Ver logs"
    echo "11. Reiniciar servico"
    echo "12. Parar servico"
    echo
    echo "0. Sair"
    echo
}

test_local() {
    echo -e "${BLUE}Testando aplicacao localmente...${NC}"
    echo
    
    if [ ! -d "venv" ]; then
        echo "Criando ambiente virtual..."
        python3 -m venv venv
    fi
    
    source venv/bin/activate
    pip install -r requirements.txt
    
    echo
    echo -e "${GREEN}Aplicacao iniciada!${NC}"
    echo "Acesse: http://localhost:5000"
    echo "Login: admin / admin123"
    echo "Para parar: Ctrl+C"
    echo
    
    python app.py
}

commit_push() {
    echo -e "${BLUE}Fazendo commit e push...${NC}"
    echo
    
    if [ -z "$(git status --porcelain)" ]; then
        echo "Nenhuma mudanca para commitar"
        read -p "Pressione Enter para continuar..."
        return
    fi
    
    git status
    echo
    read -p "Digite a mensagem do commit: " commit_message
    if [ -z "$commit_message" ]; then
        commit_message="Atualizacao automatica"
    fi
    
    git add .
    git commit -m "$commit_message"
    git push origin main
    
    echo -e "${GREEN}Commit e push concluidos!${NC}"
    read -p "Pressione Enter para continuar..."
}

deploy_vm() {
    echo -e "${BLUE}Deploy para VM...${NC}"
    echo
    
    VM_IP="144.22.239.128"
    VM_USER="usuario"
    
    echo "Fazendo upload..."
    scp -r . $VM_USER@$VM_IP:/home/usuario/meu-bolso/
    
    echo "Configurando na VM..."
    ssh $VM_USER@$VM_IP "cd /home/usuario/meu-bolso && source venv/bin/activate 2>/dev/null || python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt && chmod +x setup_security.sh && sudo ./setup_security.sh && chmod +x install_service.sh && sudo ./install_service.sh && sudo systemctl start financas && sudo systemctl enable financas"
    
    echo
    echo -e "${GREEN}Deploy concluido!${NC}"
    echo "Acesse: http://144.22.239.128:5000"
    read -p "Pressione Enter para continuar..."
}

setup_github() {
    echo -e "${BLUE}Configurando GitHub...${NC}"
    echo
    
    if [ ! -d ".git" ]; then
        git init
    fi
    
    read -p "Digite seu usuario do GitHub: " github_user
    read -p "Digite o nome do repositorio (padrao: meu-bolso): " repo_name
    if [ -z "$repo_name" ]; then
        repo_name="meu-bolso"
    fi
    
    git remote add origin "https://github.com/$github_user/$repo_name.git" 2>/dev/null || git remote set-url origin "https://github.com/$github_user/$repo_name.git"
    
    git add .
    git commit -m "Initial commit: Sistema de controle financeiro"
    
    read -p "Fazer push para GitHub? (y/N): " push_choice
    if [[ $push_choice =~ ^[Yy]$ ]]; then
        git push -u origin main
    fi
    
    echo -e "${GREEN}GitHub configurado!${NC}"
    read -p "Pressione Enter para continuar..."
}

setup_security() {
    echo -e "${BLUE}Configurando seguranca...${NC}"
    echo
    
    if [ ! -f "setup_security.sh" ]; then
        echo -e "${RED}Arquivo setup_security.sh nao encontrado${NC}"
        read -p "Pressione Enter para continuar..."
        return
    fi
    
    chmod +x setup_security.sh
    sudo ./setup_security.sh
    
    echo -e "${GREEN}Seguranca configurada!${NC}"
    read -p "Pressione Enter para continuar..."
}

setup_https() {
    echo -e "${BLUE}Configurando HTTPS...${NC}"
    echo
    
    if [ ! -f "setup_https.py" ]; then
        echo -e "${RED}Arquivo setup_https.py nao encontrado${NC}"
        read -p "Pressione Enter para continuar..."
        return
    fi
    
    python3 setup_https.py
    
    echo -e "${GREEN}HTTPS configurado!${NC}"
    read -p "Pressione Enter para continuar..."
}

install_service() {
    echo -e "${BLUE}Instalando como servico...${NC}"
    echo
    
    if [ ! -f "install_service.sh" ]; then
        echo -e "${RED}Arquivo install_service.sh nao encontrado${NC}"
        read -p "Pressione Enter para continuar..."
        return
    fi
    
    chmod +x install_service.sh
    sudo ./install_service.sh
    
    echo -e "${GREEN}Servico instalado!${NC}"
    read -p "Pressione Enter para continuar..."
}

setup_all() {
    echo -e "${BLUE}Configuracao completa (primeira vez)...${NC}"
    echo
    
    # Verificar se esta no diretorio correto
    if [ ! -f "app.py" ]; then
        echo -e "${RED}Execute este script no diretorio do projeto${NC}"
        read -p "Pressione Enter para continuar..."
        return
    fi
    
    # Python
    if [ ! -d "venv" ]; then
        echo "Criando ambiente virtual..."
        python3 -m venv venv
    fi
    source venv/bin/activate
    pip install -r requirements.txt
    
    # Git
    if ! command -v git &> /dev/null; then
        echo "Instalando Git..."
        sudo apt update && sudo apt install -y git
    fi
    
    # SSH
    if ! command -v ssh &> /dev/null; then
        echo "Instalando SSH..."
        sudo apt update && sudo apt install -y openssh-client
    fi
    
    echo
    echo -e "${GREEN}Configuracao basica concluida!${NC}"
    echo
    echo "Proximos passos:"
    echo "1. Configure GitHub (opcao 4)"
    echo "2. Configure seguranca (opcao 5)"
    echo "3. Instale como servico (opcao 7)"
    echo
    read -p "Pressione Enter para continuar..."
}

show_status() {
    echo -e "${BLUE}Status do servico:${NC}"
    echo
    sudo systemctl status financas --no-pager
    echo
    read -p "Pressione Enter para continuar..."
}

show_logs() {
    echo -e "${BLUE}Logs do servico:${NC}"
    echo
    sudo journalctl -u financas -n 20 --no-pager
    echo
    read -p "Pressione Enter para continuar..."
}

restart_service() {
    echo -e "${BLUE}Reiniciando servico...${NC}"
    echo
    sudo systemctl restart financas
    echo -e "${GREEN}Servico reiniciado!${NC}"
    read -p "Pressione Enter para continuar..."
}

stop_service() {
    echo -e "${BLUE}Parando servico...${NC}"
    echo
    sudo systemctl stop financas
    echo -e "${GREEN}Servico parado!${NC}"
    read -p "Pressione Enter para continuar..."
}

# Loop principal
while true; do
    show_menu
    read -p "Digite sua escolha (0-12): " choice
    
    case $choice in
        1) test_local ;;
        2) commit_push ;;
        3) deploy_vm ;;
        4) setup_github ;;
        5) setup_security ;;
        6) setup_https ;;
        7) install_service ;;
        8) setup_all ;;
        9) show_status ;;
        10) show_logs ;;
        11) restart_service ;;
        12) stop_service ;;
        0) 
            echo
            echo -e "${GREEN}Ate logo!${NC}"
            exit 0
            ;;
        *)
            echo -e "${RED}Opcao invalida. Tente novamente.${NC}"
            read -p "Pressione Enter para continuar..."
            ;;
    esac
done
