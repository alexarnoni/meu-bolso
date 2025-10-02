# 🖥️ Guia Cursor + Windows + Ubuntu - Meu Bolso

## 🎯 **Configuração para seu Ambiente**

### **Seu Setup:**
- **IDE**: Cursor (Windows)
- **VM**: Ubuntu (144.22.239.128)
- **Desenvolvimento**: Local no Windows
- **Produção**: VM Ubuntu

## 🚀 **Configuração Inicial**

### **1. No Cursor (Windows)**

#### **Instalar Extensões Recomendadas:**
- **Python** (Microsoft)
- **GitLens** (Eric Amodio)
- **Remote - SSH** (Microsoft)
- **Thunder Client** (para testar APIs)

#### **Configurar Git:**
```bash
# No terminal do Cursor
git config --global user.name "Seu Nome"
git config --global user.email "seu@email.com"
```

### **2. Configurar SSH para VM**

#### **Gerar Chave SSH (se não tiver):**
```bash
# No terminal do Cursor
ssh-keygen -t rsa -b 4096 -C "seu@email.com"
```

#### **Copiar Chave para VM:**
```bash
# Copiar chave pública para VM
ssh-copy-id usuario@144.22.239.128
```

#### **Testar Conexão:**
```bash
ssh usuario@144.22.239.128
```

### **3. Configurar GitHub**

#### **Executar Script de Configuração:**
```bash
# No terminal do Cursor
.\setup_github_windows.bat
```

## 🔄 **Workflow de Desenvolvimento**

### **Desenvolvimento Local (Cursor)**

#### **1. Fazer Alterações**
- Edite arquivos no Cursor
- Use o terminal integrado para comandos

#### **2. Testar Localmente**
```bash
# No terminal do Cursor
python app.py
```

#### **3. Commit e Push**
```bash
# Usar script automatizado
.\dev_workflow_windows.bat

# Ou manualmente
git add .
git commit -m "Nova funcionalidade"
git push origin main
```

### **Deploy para VM**

#### **Script Automático:**
```bash
# No terminal do Cursor
.\deploy_windows.bat
```

#### **Manual:**
```bash
# Upload para VM
scp -r . usuario@144.22.239.128:/home/usuario/meu-bolso/

# Conectar e configurar
ssh usuario@144.22.239.128
cd meu-bolso
git pull origin main
sudo systemctl restart financas
```

## 🛠️ **Scripts Disponíveis**

### **Windows (.bat)**
- `setup_github_windows.bat` - Configurar GitHub
- `deploy_windows.bat` - Deploy para VM
- `dev_workflow_windows.bat` - Menu interativo
- `run_24h.bat` - Testar localmente
- `stop_app.bat` - Parar aplicação local

### **Linux (.sh)**
- `setup_security.sh` - Configurar segurança na VM
- `setup_https.py` - Configurar HTTPS
- `run_24h.sh` - Rodar 24h na VM
- `install_service.sh` - Instalar como serviço

## 📱 **Acesso**

### **Desenvolvimento (Local)**
```
http://localhost:5000
```

### **Produção (VM)**
```
http://144.22.239.128:5000
```

### **Credenciais**
```
Usuário: admin
Senha: admin123
```

## 🔧 **Configuração do Cursor**

### **Settings.json Recomendado:**
```json
{
    "python.defaultInterpreterPath": "./venv/Scripts/python.exe",
    "python.terminal.activateEnvironment": true,
    "files.exclude": {
        "**/__pycache__": true,
        "**/*.pyc": true,
        "**/venv": true,
        "**/*.db": true
    },
    "git.enableSmartCommit": true,
    "git.confirmSync": false,
    "terminal.integrated.defaultProfile.windows": "PowerShell"
}
```

### **Launch.json para Debug:**
```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python: Flask",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/app.py",
            "console": "integratedTerminal",
            "env": {
                "FLASK_ENV": "development"
            }
        }
    ]
}
```

## 🚀 **Comandos Úteis no Cursor**

### **Terminal Integrado:**
```bash
# Ativar ambiente virtual
venv\Scripts\activate

# Instalar dependências
pip install -r requirements.txt

# Executar aplicação
python app.py

# Git
git status
git add .
git commit -m "Mensagem"
git push origin main
```

### **Atalhos do Cursor:**
- `Ctrl + Shift + P` - Command Palette
- `Ctrl + `` - Terminal integrado
- `Ctrl + Shift + G` - Git
- `F5` - Debug
- `Ctrl + F5` - Run without debug

## 🔄 **Workflow Completo**

### **1. Desenvolvimento**
```bash
# No Cursor
# 1. Editar código
# 2. Testar localmente
python app.py

# 3. Commit
git add .
git commit -m "Nova funcionalidade"
git push origin main
```

### **2. Deploy**
```bash
# Script automático
.\deploy_windows.bat

# Ou manual
scp -r . usuario@144.22.239.128:/home/usuario/meu-bolso/
ssh usuario@144.22.239.128 "cd meu-bolso && git pull && sudo systemctl restart financas"
```

### **3. Monitoramento**
```bash
# Ver logs da VM
ssh usuario@144.22.239.128 "sudo journalctl -u financas -f"

# Ver status
ssh usuario@144.22.239.128 "sudo systemctl status financas"
```

## 🛡️ **Segurança**

### **Configurações Automáticas:**
- Firewall configurado na VM
- Rate limiting para login
- Fail2ban para proteção
- Backup automático

### **Configurações Manuais:**
- Alterar senha padrão
- Configurar backup remoto
- Monitorar logs regularmente

## 🐛 **Solução de Problemas**

### **Cursor não reconhece Python:**
```bash
# Verificar interpretador
Ctrl + Shift + P → "Python: Select Interpreter"
# Escolher: ./venv/Scripts/python.exe
```

### **SSH não funciona:**
```bash
# Verificar chave SSH
ssh-add -l

# Regenerar se necessário
ssh-keygen -t rsa -b 4096
ssh-copy-id usuario@144.22.239.128
```

### **Deploy falha:**
```bash
# Verificar conexão
ssh usuario@144.22.239.128

# Verificar permissões
chmod +x *.sh
```

### **Aplicação não inicia:**
```bash
# Verificar dependências
pip install -r requirements.txt

# Verificar logs
tail -f app.log
```

## 📊 **Monitoramento**

### **Local (Cursor):**
```bash
# Ver processos Python
tasklist | findstr python

# Ver logs
type app.log
```

### **VM:**
```bash
# Status do serviço
ssh usuario@144.22.239.128 "sudo systemctl status financas"

# Logs em tempo real
ssh usuario@144.22.239.128 "sudo journalctl -u financas -f"
```

## 🎉 **Vantagens do Setup**

- ✅ **Desenvolvimento local** no Cursor (Windows)
- ✅ **Produção na VM** (Ubuntu)
- ✅ **Sincronização automática** via GitHub
- ✅ **Scripts automatizados** para deploy
- ✅ **Debug integrado** no Cursor
- ✅ **Terminal integrado** para comandos
- ✅ **Git integrado** com interface visual

## 📞 **Suporte**

Se tiver problemas:
1. Verifique a conexão SSH
2. Confirme se o Git está configurado
3. Use os scripts automatizados
4. Verifique os logs da VM

**Seu ambiente de desenvolvimento está pronto!** 🚀
