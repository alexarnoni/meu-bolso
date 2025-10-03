#!/bin/bash

# Script para gerenciar o serviço da porta 80

SERVICE_NAME="port-80-server"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
WORKSPACE_PATH="/workspace"

show_help() {
    echo "=== Gerenciador do Servidor Porta 80 ==="
    echo ""
    echo "Uso: $0 [comando]"
    echo ""
    echo "Comandos disponíveis:"
    echo "  install    - Instala o serviço systemd"
    echo "  start      - Inicia o serviço"
    echo "  stop       - Para o serviço"
    echo "  restart    - Reinicia o serviço"
    echo "  status     - Mostra status do serviço"
    echo "  enable     - Habilita inicialização automática"
    echo "  disable    - Desabilita inicialização automática"
    echo "  uninstall  - Remove o serviço"
    echo "  logs       - Mostra logs do serviço"
    echo "  test       - Testa se a porta 80 está respondendo"
    echo ""
}

check_root() {
    if [ "$EUID" -ne 0 ]; then
        echo "❌ Este script precisa ser executado como root (sudo)"
        echo "Execute: sudo $0 $1"
        exit 1
    fi
}

install_service() {
    check_root
    echo "📦 Instalando serviço systemd..."
    
    # Copia o arquivo de serviço
    cp "${WORKSPACE_PATH}/port-80-server.service" "$SERVICE_FILE"
    
    # Recarrega systemd
    systemctl daemon-reload
    
    echo "✓ Serviço instalado com sucesso!"
    echo "Execute '$0 enable' para habilitar inicialização automática"
    echo "Execute '$0 start' para iniciar o serviço"
}

start_service() {
    check_root
    echo "🚀 Iniciando serviço..."
    systemctl start "$SERVICE_NAME"
    systemctl status "$SERVICE_NAME" --no-pager
}

stop_service() {
    check_root
    echo "⏹️  Parando serviço..."
    systemctl stop "$SERVICE_NAME"
    echo "✓ Serviço parado"
}

restart_service() {
    check_root
    echo "🔄 Reiniciando serviço..."
    systemctl restart "$SERVICE_NAME"
    systemctl status "$SERVICE_NAME" --no-pager
}

show_status() {
    echo "📊 Status do serviço:"
    systemctl status "$SERVICE_NAME" --no-pager
}

enable_service() {
    check_root
    echo "✅ Habilitando inicialização automática..."
    systemctl enable "$SERVICE_NAME"
    echo "✓ Serviço habilitado para inicialização automática"
}

disable_service() {
    check_root
    echo "❌ Desabilitando inicialização automática..."
    systemctl disable "$SERVICE_NAME"
    echo "✓ Inicialização automática desabilitada"
}

uninstall_service() {
    check_root
    echo "🗑️  Removendo serviço..."
    
    # Para o serviço se estiver rodando
    systemctl stop "$SERVICE_NAME" 2>/dev/null || true
    
    # Desabilita o serviço
    systemctl disable "$SERVICE_NAME" 2>/dev/null || true
    
    # Remove o arquivo de serviço
    rm -f "$SERVICE_FILE"
    
    # Recarrega systemd
    systemctl daemon-reload
    
    echo "✓ Serviço removido com sucesso!"
}

show_logs() {
    echo "📋 Logs do serviço:"
    journalctl -u "$SERVICE_NAME" -f --no-pager
}

test_port() {
    echo "🧪 Testando porta 80..."
    
    if curl -s -I http://localhost:80 > /dev/null 2>&1; then
        echo "✅ Porta 80 está respondendo!"
        echo "Resposta:"
        curl -s -I http://localhost:80
    else
        echo "❌ Porta 80 não está respondendo"
    fi
}

# Verifica se o comando foi fornecido
if [ $# -eq 0 ]; then
    show_help
    exit 1
fi

# Processa o comando
case "$1" in
    install)
        install_service
        ;;
    start)
        start_service
        ;;
    stop)
        stop_service
        ;;
    restart)
        restart_service
        ;;
    status)
        show_status
        ;;
    enable)
        enable_service
        ;;
    disable)
        disable_service
        ;;
    uninstall)
        uninstall_service
        ;;
    logs)
        show_logs
        ;;
    test)
        test_port
        ;;
    help|--help|-h)
        show_help
        ;;
    *)
        echo "❌ Comando desconhecido: $1"
        show_help
        exit 1
        ;;
esac