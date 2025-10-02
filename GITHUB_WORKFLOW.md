# 🔄 Workflow GitHub - Meu Bolso

## 🎯 **Configuração Inicial**

### 1. Criar Repositório no GitHub
1. Acesse [GitHub](https://github.com)
2. Clique em "New repository"
3. Nome: `meu-bolso`
4. Descrição: "Sistema de controle financeiro pessoal"
5. Marque como **Private** (recomendado para dados financeiros)
6. Clique em "Create repository"

### 2. Configurar Git Local
```bash
# Inicializar repositório
git init

# Adicionar remote
git remote add origin https://github.com/SEU_USUARIO/meu-bolso.git

# Configurar usuário (se não configurado)
git config user.name "Seu Nome"
git config user.email "seu@email.com"
```

### 3. Primeiro Commit
```bash
# Adicionar todos os arquivos
git add .

# Fazer commit inicial
git commit -m "Initial commit: Sistema de controle financeiro"

# Fazer push para GitHub
git push -u origin main
```

## 🚀 **Workflow de Desenvolvimento**

### **Desenvolvimento Local**
```bash
# 1. Fazer alterações no código
# 2. Testar localmente
python app.py

# 3. Commit e push
git add .
git commit -m "Nova funcionalidade: descrição"
git push origin main
```

### **Deploy na VM**
```bash
# Opção 1: Script automático
chmod +x deploy.sh
./deploy.sh

# Opção 2: Manual
ssh usuario@144.22.239.128
cd meu-bolso
git pull origin main
sudo systemctl restart financas
```

## 🔄 **Scripts de Automação**

### **Script de Deploy (`deploy.sh`)**
- Upload automático para VM
- Configuração de segurança
- Instalação de dependências
- Inicialização do serviço

### **Script de Desenvolvimento (`dev_workflow.sh`)**
- Menu interativo
- Commit e push automático
- Deploy para VM
- Sincronização bidirecional
- Testes locais

## 📋 **Comandos Úteis**

### **Git Básico**
```bash
# Ver status
git status

# Ver mudanças
git diff

# Ver histórico
git log --oneline

# Desfazer último commit
git reset --soft HEAD~1

# Ver branches
git branch -a
```

### **Sincronização com VM**
```bash
# Atualizar VM com código local
ssh usuario@144.22.239.128 'cd meu-bolso && git pull && sudo systemctl restart financas'

# Baixar mudanças da VM
scp -r usuario@144.22.239.128:/home/usuario/meu-bolso/* ./

# Sincronização completa
./dev_workflow.sh
```

### **Backup e Restore**
```bash
# Backup do banco
scp usuario@144.22.239.128:/home/usuario/meu-bolso/financas.db ./backup_$(date +%Y%m%d).db

# Restore do banco
scp backup_20241201.db usuario@144.22.239.128:/home/usuario/meu-bolso/financas.db
```

## 🛡️ **Segurança no GitHub**

### **Repositório Privado**
- Mantenha o repositório como **Private**
- Não commite dados sensíveis
- Use `.gitignore` para excluir arquivos sensíveis

### **Arquivos Excluídos (.gitignore)**
```
# Banco de dados
*.db
*.sqlite

# Logs
*.log

# Certificados
certs/
*.pem
*.key

# Backups
backups/
```

### **Variáveis de Ambiente**
```bash
# Criar arquivo .env (não commitado)
SECRET_KEY=sua_chave_secreta_aqui
DB_PASSWORD=sua_senha_db_aqui
```

## 🔄 **Workflow Completo**

### **1. Desenvolvimento**
```bash
# Fazer alterações
# Testar localmente
python app.py

# Commit
git add .
git commit -m "Descrição da mudança"
git push origin main
```

### **2. Deploy**
```bash
# Deploy automático
./deploy.sh

# Ou manual
ssh usuario@144.22.239.128
cd meu-bolso
git pull origin main
sudo systemctl restart financas
```

### **3. Monitoramento**
```bash
# Ver logs
ssh usuario@144.22.239.128 'sudo journalctl -u financas -f'

# Ver status
ssh usuario@144.22.239.128 'sudo systemctl status financas'
```

## 📱 **Acesso**

### **Local (Desenvolvimento)**
```
http://localhost:5000
```

### **VM (Produção)**
```
http://144.22.239.128:5000
```

### **Credenciais**
```
Usuário: admin
Senha: admin123
```

## 🚨 **Solução de Problemas**

### **Git não funciona**
```bash
# Verificar configuração
git config --list

# Reconfigurar
git config user.name "Seu Nome"
git config user.email "seu@email.com"
```

### **Push rejeitado**
```bash
# Fazer pull primeiro
git pull origin main

# Resolver conflitos se necessário
# Fazer push novamente
git push origin main
```

### **VM não atualiza**
```bash
# Verificar conexão
ssh usuario@144.22.239.128

# Verificar repositório
cd meu-bolso
git status
git pull origin main
```

### **Serviço não inicia**
```bash
# Verificar logs
sudo journalctl -u financas -f

# Reiniciar serviço
sudo systemctl restart financas

# Verificar dependências
pip install -r requirements.txt
```

## 📊 **Monitoramento**

### **Status da Aplicação**
```bash
# Local
ps aux | grep python

# VM
ssh usuario@144.22.239.128 'sudo systemctl status financas'
```

### **Logs**
```bash
# Local
tail -f app.log

# VM
ssh usuario@144.22.239.128 'sudo journalctl -u financas -f'
```

### **Conectividade**
```bash
# Testar local
curl http://localhost:5000

# Testar VM
curl http://144.22.239.128:5000
```

## 🎉 **Vantagens do Workflow GitHub**

- ✅ **Versionamento** completo do código
- ✅ **Backup automático** no GitHub
- ✅ **Sincronização** entre local e VM
- ✅ **Histórico** de todas as mudanças
- ✅ **Colaboração** (se necessário)
- ✅ **Deploy automatizado** com scripts
- ✅ **Rollback** fácil se algo der errado

## 📞 **Suporte**

Se tiver problemas:
1. Verifique a conexão com GitHub
2. Confirme as credenciais SSH
3. Verifique se o repositório está configurado corretamente
4. Use os scripts de automação fornecidos

**Seu workflow de desenvolvimento está pronto!** 🚀
