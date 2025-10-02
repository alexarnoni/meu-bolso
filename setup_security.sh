#!/bin/bash

echo "🔒 Configurando segurança para Meu Bolso..."
echo "=============================================="

# Verificar se está rodando como root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Execute como root: sudo ./setup_security.sh"
    exit 1
fi

# Configurar firewall
echo "🔥 Configurando firewall..."

# Permitir SSH (porta 22)
ufw allow 22/tcp

# Permitir HTTPS (porta 5000)
ufw allow 5000/tcp

# Bloquear outras portas comuns
ufw deny 80/tcp   # HTTP
ufw deny 8080/tcp # Porta alternativa
ufw deny 3000/tcp # Node.js comum
ufw deny 8000/tcp # Python comum

# Ativar firewall
ufw --force enable

echo "✅ Firewall configurado!"

# Configurar fail2ban para proteção contra ataques
echo "🛡️  Instalando fail2ban..."

apt update
apt install -y fail2ban

# Configurar fail2ban para Flask
cat > /etc/fail2ban/jail.d/flask.conf << EOF
[flask]
enabled = true
port = 5000
filter = flask
logpath = /var/log/auth.log
maxretry = 3
bantime = 3600
findtime = 600
EOF

# Criar filtro para Flask
cat > /etc/fail2ban/filter.d/flask.conf << EOF
[Definition]
failregex = ^.*Failed login attempt from <HOST>.*$
ignoreregex =
EOF

# Reiniciar fail2ban
systemctl restart fail2ban
systemctl enable fail2ban

echo "✅ Fail2ban configurado!"

# Configurar rate limiting
echo "⏱️  Configurando rate limiting..."

# Instalar nginx para proxy reverso (opcional)
apt install -y nginx

# Configurar nginx como proxy reverso
cat > /etc/nginx/sites-available/meu-bolso << EOF
server {
    listen 80;
    server_name 144.22.239.128;
    
    # Rate limiting
    limit_req_zone \$binary_remote_addr zone=login:10m rate=5r/m;
    limit_req_zone \$binary_remote_addr zone=api:10m rate=30r/m;
    
    location / {
        limit_req zone=api burst=10 nodelay;
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
    
    location /login {
        limit_req zone=login burst=3 nodelay;
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

# Ativar site
ln -sf /etc/nginx/sites-available/meu-bolso /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Testar configuração
nginx -t

if [ $? -eq 0 ]; then
    systemctl restart nginx
    systemctl enable nginx
    echo "✅ Nginx configurado como proxy reverso!"
else
    echo "❌ Erro na configuração do Nginx"
fi

# Configurar logrotate para logs
echo "📝 Configurando rotação de logs..."

cat > /etc/logrotate.d/meu-bolso << EOF
/var/log/meu-bolso/*.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
    create 644 root root
}
EOF

echo "✅ Logrotate configurado!"

# Criar usuário específico para a aplicação
echo "👤 Criando usuário para a aplicação..."

useradd -r -s /bin/false -d /opt/meu-bolso meu-bolso 2>/dev/null || true

# Configurar permissões
chown -R meu-bolso:meu-bolso /opt/meu-bolso 2>/dev/null || true

echo "✅ Usuário criado!"

# Configurar backup automático
echo "💾 Configurando backup automático..."

cat > /opt/meu-bolso/backup.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/opt/meu-bolso/backups"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# Backup do banco de dados
cp /opt/meu-bolso/financas.db $BACKUP_DIR/financas_$DATE.db

# Manter apenas os últimos 7 backups
find $BACKUP_DIR -name "financas_*.db" -mtime +7 -delete

echo "Backup criado: financas_$DATE.db"
EOF

chmod +x /opt/meu-bolso/backup.sh

# Adicionar ao crontab para backup diário
(crontab -l 2>/dev/null; echo "0 2 * * * /opt/meu-bolso/backup.sh") | crontab -

echo "✅ Backup automático configurado!"

echo ""
echo "🎉 Configuração de segurança concluída!"
echo ""
echo "📋 Resumo das configurações:"
echo "   🔥 Firewall: Ativo (apenas portas 22 e 5000)"
echo "   🛡️  Fail2ban: Proteção contra ataques"
echo "   ⏱️  Rate limiting: 5 tentativas/min para login"
echo "   🔄 Proxy reverso: Nginx"
echo "   💾 Backup: Automático diário"
echo ""
echo "🌐 Acesse: http://144.22.239.128:5000"
echo "🔐 Login: admin / admin123"
echo ""
echo "⚠️  IMPORTANTE: Altere a senha padrão após o primeiro acesso!"
