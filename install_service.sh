#!/bin/bash

echo "🚀 Instalando serviço Meu Bolso para rodar 24h..."

# Verificar se está rodando como root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Execute como root: sudo ./install_service.sh"
    exit 1
fi

# Obter o diretório atual
CURRENT_DIR=$(pwd)
USER=$(whoami)

echo "📁 Diretório: $CURRENT_DIR"
echo "👤 Usuário: $USER"

# Atualizar o arquivo de serviço com os caminhos corretos
sed -i "s|/home/usuario/meu-bolso|$CURRENT_DIR|g" financas.service
sed -i "s|usuario|$USER|g" financas.service

# Copiar o arquivo de serviço
cp financas.service /etc/systemd/system/

# Recarregar systemd
systemctl daemon-reload

# Habilitar o serviço
systemctl enable financas.service

echo "✅ Serviço instalado com sucesso!"
echo ""
echo "🎯 Comandos úteis:"
echo "   Iniciar:    sudo systemctl start financas"
echo "   Parar:      sudo systemctl stop financas"
echo "   Status:     sudo systemctl status financas"
echo "   Logs:       sudo journalctl -u financas -f"
echo "   Reiniciar:  sudo systemctl restart financas"
echo ""
echo "🌐 A aplicação estará disponível em: http://localhost:5000"
echo "   (ou no IP da sua VM)"
