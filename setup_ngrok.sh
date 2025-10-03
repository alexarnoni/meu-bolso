#!/bin/bash

echo "🌐 Configuração para Ngrok HTTPS - Meu Bolso"
echo "=============================================="
echo ""

# Parar aplicação
echo "⏹️  Parando aplicação..."
sudo systemctl stop financas 2>/dev/null || pkill -f "python.*app.py"
sleep 2

# Backup do banco se existir
if [ -f "financas.db" ]; then
    echo "📦 Criando backup do banco..."
    cp financas.db "financas_backup_$(date +%Y%m%d_%H%M%S).db"
    echo "✅ Backup criado"
fi

# Deletar banco antigo
echo "🗑️  Removendo banco antigo..."
rm -f financas.db
echo "✅ Banco removido"
echo ""

# Configurar app.py para HTTPS
echo "🔧 Configurando app.py para HTTPS..."

# Backup do app.py
cp app.py app.py.backup

# Ajustar SESSION_COOKIE_SECURE
if grep -q "SESSION_COOKIE_SECURE.*False" app.py; then
    sed -i "s/app.config\['SESSION_COOKIE_SECURE'\] = False/app.config['SESSION_COOKIE_SECURE'] = True/g" app.py
    echo "✅ SESSION_COOKIE_SECURE = True"
else
    echo "⚠️  SESSION_COOKIE_SECURE já está correto ou não encontrado"
fi

# Verificar se tem a detecção de HTTPS
if ! grep -q "MEU_BOLSO_USE_HTTPS" app.py; then
    echo "⚠️  Adicionando detecção automática de HTTPS..."
    
    # Adicionar após as configurações de sessão
    sed -i "/SESSION_COOKIE_SAMESITE/a\\
\\
# Detectar HTTPS automaticamente\\
if os.environ.get('MEU_BOLSO_USE_HTTPS', '').lower() in ('1', 'true', 'yes', 'on'):\\
    app.config['SESSION_COOKIE_SECURE'] = True\\
    print('🔒 Modo HTTPS ativado via variável de ambiente')
" app.py
fi

echo "✅ app.py configurado"
echo ""

# Configurar serviço systemd
echo "🔧 Configurando serviço systemd..."

sudo tee /etc/systemd/system/financas.service > /dev/null << EOF
[Unit]
Description=Meu Bolso - Aplicação de Controle Financeiro
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=$(pwd)
Environment=PATH=$(pwd)/venv/bin
Environment=MEU_BOLSO_USE_HTTPS=1
Environment=PYTHONUNBUFFERED=1
ExecStart=$(pwd)/venv/bin/python app.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

echo "✅ Serviço configurado"
echo ""

# Recarregar systemd
echo "🔄 Recarregando systemd..."
sudo systemctl daemon-reload

# Habilitar e iniciar serviço
echo "🚀 Iniciando serviço..."
sudo systemctl enable financas
sudo systemctl start financas

echo ""
echo "⏳ Aguardando inicialização..."
sleep 3

# Verificar status
echo ""
echo "📊 Status do serviço:"
sudo systemctl status financas --no-pager -l

echo ""
echo "🎉 Configuração concluída!"
echo ""
echo "🌐 Seu domínio ngrok: https://spiflicated-michele-uninferentially.ngrok-free.dev/"
echo ""
echo "🔐 Credenciais:"
echo "   Username: admin"
echo "   Password: admin123"
echo ""
echo "⚠️  IMPORTANTE: Altere a senha após primeiro login!"
echo ""
echo "📋 Comandos úteis:"
echo "   Ver logs:      sudo journalctl -u financas -f"
echo "   Reiniciar:     sudo systemctl restart financas"
echo "   Parar:         sudo systemctl stop financas"
echo "   Status:        sudo systemctl status financas"
echo ""
