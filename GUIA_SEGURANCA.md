# 🔒 Guia de Segurança - Meu Bolso

## 🎯 **Configuração Segura para Acesso Externo**

### 📍 **Seu IP da VM**: `144.22.239.128:5000`

## 🚀 **Passo a Passo Completo**

### **1. Upload dos Arquivos para a VM**

```bash
# No Windows (PowerShell)
scp -r C:\projetos\meu-bolso\* usuario@144.22.239.128:/home/usuario/meu-bolso/
```

### **2. Conectar na VM**

```bash
ssh usuario@144.22.239.128
```

### **3. Instalar Dependências**

```bash
cd /home/usuario/meu-bolso

# Criar ambiente virtual
python3 -m venv venv
source venv/bin/activate

# Instalar dependências
pip install -r requirements.txt
```

### **4. Configurar Segurança (IMPORTANTE!)**

```bash
# Dar permissão de execução
chmod +x setup_security.sh

# Executar configuração de segurança
sudo ./setup_security.sh
```

### **5. Configurar HTTPS (Recomendado)**

```bash
# Configurar certificado SSL
python3 setup_https.py

# Executar versão HTTPS
python3 app_https.py
```

### **6. Rodar 24h**

```bash
# Método 1: Script simples
chmod +x run_24h.sh
./run_24h.sh

# Método 2: Como serviço
sudo ./install_service.sh
sudo systemctl start financas
```

## 🔐 **Recursos de Segurança Implementados**

### **✅ Autenticação**
- **Login obrigatório** para acessar qualquer funcionalidade
- **Senhas criptografadas** com PBKDF2 + salt
- **Sessões seguras** com cookies HTTPOnly
- **Usuário padrão**: `admin` / `admin123`

### **✅ Proteção de Dados**
- **Criptografia de senhas** com hash seguro
- **Sessões com timeout** automático
- **Cookies seguros** (HTTPS only)
- **Proteção CSRF** básica

### **✅ Firewall e Rede**
- **Porta 5000** liberada para acesso externo
- **Outras portas bloqueadas** por segurança
- **Rate limiting** (5 tentativas/min para login)
- **Fail2ban** para proteção contra ataques

### **✅ Monitoramento**
- **Logs de acesso** e tentativas de login
- **Backup automático** diário do banco
- **Rotação de logs** para economizar espaço
- **Monitoramento de falhas**

## 🌐 **Como Acessar**

### **De Casa (Rede Local)**
```
http://144.22.239.128:5000
```

### **De Qualquer Lugar (Internet)**
```
http://144.22.239.128:5000
```

### **Com HTTPS (Mais Seguro)**
```
https://144.22.239.128:5000
```

## 🔑 **Credenciais Padrão**

```
Usuário: admin
Senha: admin123
```

**⚠️ IMPORTANTE**: Altere essas credenciais após o primeiro acesso!

## 📱 **Acesso Mobile**

A aplicação funciona perfeitamente no celular:
- Interface responsiva
- Funciona offline após carregar
- Acesso seguro com HTTPS

## 🛡️ **Medidas de Segurança Adicionais**

### **1. Alterar Senha Padrão**
```bash
# Conectar na VM e editar o banco
sqlite3 financas.db
UPDATE usuarios SET password_hash = 'novo_hash' WHERE username = 'admin';
```

### **2. Configurar Backup Remoto**
```bash
# Adicionar ao crontab
0 3 * * * rsync -av /opt/meu-bolso/backups/ usuario@seu-servidor:/backup/meu-bolso/
```

### **3. Monitorar Logs**
```bash
# Ver logs de acesso
tail -f /var/log/nginx/access.log

# Ver logs de segurança
tail -f /var/log/fail2ban.log
```

### **4. Atualizar Regularmente**
```bash
# Atualizar sistema
sudo apt update && sudo apt upgrade

# Atualizar dependências Python
pip install --upgrade -r requirements.txt
```

## 🚨 **Solução de Problemas**

### **"Não consigo acessar externamente"**
```bash
# Verificar firewall
sudo ufw status

# Verificar se está rodando
ps aux | grep python

# Testar localmente
curl http://localhost:5000
```

### **"Certificado SSL inválido"**
- É normal para certificado auto-assinado
- Clique em "Avançado" → "Continuar para o site"
- Ou use HTTP temporariamente

### **"Muitas tentativas de login"**
```bash
# Verificar fail2ban
sudo fail2ban-client status flask

# Desbloquear IP se necessário
sudo fail2ban-client set flask unbanip SEU_IP
```

### **"Aplicação não inicia"**
```bash
# Verificar logs
tail -f app.log

# Verificar dependências
pip list

# Reinstalar se necessário
pip install -r requirements.txt
```

## 📊 **Monitoramento e Manutenção**

### **Comandos Úteis**
```bash
# Status da aplicação
sudo systemctl status financas

# Logs em tempo real
sudo journalctl -u financas -f

# Verificar espaço em disco
df -h

# Verificar uso de memória
free -h

# Verificar processos
ps aux | grep python
```

### **Backup Manual**
```bash
# Fazer backup
cp financas.db financas_backup_$(date +%Y%m%d).db

# Restaurar backup
cp financas_backup_20241201.db financas.db
```

## 🎉 **Pronto!**

Sua aplicação agora está:
- ✅ **Segura** com autenticação
- ✅ **Protegida** com firewall
- ✅ **Monitorada** com logs
- ✅ **Acessível** de qualquer lugar
- ✅ **Backup automático** configurado

## 📞 **Suporte**

Se tiver problemas:
1. Verifique os logs
2. Teste localmente primeiro
3. Verifique firewall e rede
4. Confirme que todas as dependências estão instaladas

**Sua aplicação financeira está pronta para uso seguro!** 🚀
