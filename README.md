# 💰 Meu Bolso - Controle Financeiro Pessoal

Sistema completo de controle financeiro com múltiplas contas bancárias, autenticação segura, dark mode e interface moderna.

![Meu Bolso - Light Mode](docs/screenshot-light.png)
![Meu Bolso - Dark Mode](docs/screenshot-dark.png)

## ⚡ Quick Start

```bash
# 1. Clone o repositório
git clone https://github.com/alexarnoni/meu-bolso.git
cd meu-bolso

# 2. Instale as dependências Python
pip install -r requirements.txt

# 3. Instale Node.js (se não tiver) e compile o CSS
npm install
npm run build

# 4. Inicie o servidor
python app.py

# 5. Acesse no navegador
# http://localhost:5000
# Usuário: admin | Senha: admin123
```

⚠️ **IMPORTANTE**: Altere as credenciais após o primeiro acesso!

## 🚀 Funcionalidades

- ✅ **Múltiplas Contas** (Corrente, Cartão de Crédito)
- ✅ **Transações Categorizadas** (receitas, despesas)
- ✅ **Dashboard Visual** com gráficos e resumo
- ✅ **Dark Mode** com animação suave
- ✅ **Autenticação Segura** com criptografia
- ✅ **Interface Responsiva** e acessível
- ✅ **Acesso Remoto** de qualquer lugar

## 🔐 Segurança

- **Autenticação obrigatória** para acesso
- **Senhas criptografadas** com PBKDF2 + salt
- **Sessões seguras** com cookies HTTPOnly
- **Rate limiting** para proteção contra ataques
- **Firewall configurado** automaticamente
- **HTTPS/SSL** opcional

### Cookies seguros e HTTPS

Quando servir a aplicação sobre HTTPS, defina a variável de ambiente `FLASK_SESSION_COOKIE_SECURE` como `1`, `true`, `on` ou `yes` antes de iniciar o servidor. Isso garante que o cookie de sessão só será transmitido por conexões seguras. Em ambientes HTTP (como desenvolvimento local sem TLS), mantenha essa variável desativada ou não definida para evitar problemas de autenticação.

Exemplos de configuração:

```bash
# Linux/Mac
export FLASK_SESSION_COOKIE_SECURE=1
python app.py
```

```powershell
# Windows (PowerShell)
$env:FLASK_SESSION_COOKIE_SECURE = "1"
python app.py
```

## 📱 Acesso

### Local
```
http://localhost:5000
```

### Remoto
```
http://SEU_IP:5000
```

### Credenciais Padrão
```
Usuário: admin
Senha: admin123
```

⚠️ **IMPORTANTE**: Altere as credenciais após o primeiro acesso!

## 🌐 Modos de Execução: HTTP x HTTPS

A aplicação detecta automaticamente quando deve proteger os cookies de sessão com base na variável de ambiente `MEU_BOLSO_USE_HTTPS`.

### Quando usar HTTP (desenvolvimento/local)

1. **Não** defina `MEU_BOLSO_USE_HTTPS` ou configure-a como `0`/`false`.
2. Inicie normalmente com:
   ```bash
   python app.py
   ```
3. Acesse pelo navegador em `http://...`.

### Quando usar HTTPS (produção/seguro)

1. Gere/atualize os certificados executando:
   ```bash
   python setup_https.py
   ```
2. O script cria `app_https.py` e força `MEU_BOLSO_USE_HTTPS=1` para ativar `SESSION_COOKIE_SECURE`.
3. Inicie o servidor seguro com:
   ```bash
   python app_https.py
   ```
4. Acesse a aplicação via `https://...`.

#### Rodando como serviço (systemd ou similares)

- Altere o comando de inicialização para usar `app_https.py` **e** inclua `MEU_BOLSO_USE_HTTPS=1` no ambiente. Exemplo no `financas.service`:
  ```ini
  Environment=MEU_BOLSO_USE_HTTPS=1
  ExecStart=/home/usuario/meu-bolso/venv/bin/python app_https.py
  ```
- Reinicie o serviço após as alterações (`sudo systemctl daemon-reload` e `sudo systemctl restart financas`).

### Voltando para HTTP

1. Pare o servidor HTTPS/serviço.
2. Remova ou defina `MEU_BOLSO_USE_HTTPS=0`.
3. Volte a iniciar com `python app.py` e acesse via `http://...`.

## 🛠️ Instalação

### Windows (Cursor)
```bash
# 1. Clonar repositório
git clone https://github.com/SEU_USUARIO/meu-bolso.git
cd meu-bolso

# 2. Executar script único
meu-bolso.bat
```

### Linux/Mac (Ubuntu)
```bash
# 1. Clonar repositório
git clone https://github.com/SEU_USUARIO/meu-bolso.git
cd meu-bolso

# 2. Executar script único
chmod +x meu-bolso.sh
./meu-bolso.sh
```

### Linux/Mac (Manual)
```bash
# 1. Clonar repositório
git clone https://github.com/SEU_USUARIO/meu-bolso.git
cd meu-bolso

# 2. Instalar dependências
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Executar
python app.py
```

## 🚀 Deploy na VM

### Windows (Automático)
```bash
# Use o script único
meu-bolso.bat
# Escolha opção 3: Deploy para VM
```

### Linux/Mac (Automático)
```bash
# Use o script único
./meu-bolso.sh
# Escolha opção 3: Deploy para VM
```

### Linux/Mac (Manual)
```bash
# 1. Upload para VM
scp -r . usuario@144.22.239.128:/home/usuario/meu-bolso/

# 2. Conectar e configurar
ssh usuario@144.22.239.128
cd meu-bolso
chmod +x setup_security.sh install_service.sh
sudo ./setup_security.sh
sudo ./install_service.sh
sudo systemctl start financas
```

## 📊 Comandos Úteis

### Windows (Script Único)
```bash
# Menu interativo com todas as opções
meu-bolso.bat
```

### Linux/Mac (Script Único)
```bash
# Menu interativo com todas as opções
./meu-bolso.sh
```

### Linux/Mac (Manual)
```bash
# Executar localmente
python app.py

# Status do serviço
sudo systemctl status financas

# Logs do serviço
sudo journalctl -u financas -f
```

### Backup
```bash
# Backup manual
cp financas.db financas_backup_$(date +%Y%m%d).db

# Restaurar backup
cp financas_backup_20241201.db financas.db
```

## 🔧 Estrutura do Projeto

```
meu-bolso/
├── app.py                 # Aplicação principal
├── meu-bolso.bat         # Script único (Windows)
├── meu-bolso.sh          # Script único (Linux/Mac)
├── requirements.txt      # Dependências Python
├── setup_https.py       # Configurar HTTPS
├── setup_security.sh    # Configurar segurança
├── install_service.sh   # Instalar como serviço
├── financas.service     # Configuração do serviço
├── GITHUB_WORKFLOW.md   # Guia do workflow
├── GUIA_SEGURANCA.md    # Guia de segurança
└── README.md            # Este arquivo
```

## 🛡️ Segurança

### Configurações Automáticas
- **Firewall** configurado (apenas porta 5000)
- **Rate limiting** (5 tentativas/min para login)
- **Fail2ban** para proteção contra ataques
- **Backup automático** diário
- **Logs de segurança** monitorados

### Configurações Manuais
- **Alterar senha padrão** após primeiro acesso
- **Configurar backup remoto** (opcional)
- **Monitorar logs** regularmente
- **Atualizar sistema** periodicamente

## 📱 Mobile

A aplicação é totalmente responsiva e funciona perfeitamente no celular:
- Interface adaptada para touch
- Funciona offline após carregar
- Acesso seguro com HTTPS

## 🔄 Workflow de Desenvolvimento

### 1. Desenvolvimento Local
```bash
# Fazer alterações no código
# Testar localmente
python app.py

# Commit e push
git add .
git commit -m "Nova funcionalidade"
git push origin main
```

### 2. Deploy na VM
```bash
# Conectar na VM
ssh usuario@IP_DA_VM

# Atualizar código
cd meu-bolso
git pull origin main

# Reiniciar serviço
sudo systemctl restart financas
```

## � Deploy

### Opção 1: Local (Desenvolvimento)
```bash
python app.py
# Acesse: http://localhost:5000
```

### Opção 2: Docker (Recomendado para Produção)
```dockerfile
# Dockerfile (criar na raiz do projeto)
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 5000
CMD ["python", "app.py"]
```

```bash
# Criar imagem
docker build -t meu-bolso .

# Executar container
docker run -d -p 5000:5000 \
  -v $(pwd)/financas.db:/app/financas.db \
  --name meu-bolso \
  meu-bolso

# Acesse: http://SEU_IP:5000
```

### Opção 3: VM/VPS (Linux)
```bash
# 1. Upload para servidor
scp -r . usuario@SEU_IP:/home/usuario/meu-bolso/

# 2. Conectar e configurar
ssh usuario@SEU_IP
cd meu-bolso

# 3. Instalar como serviço (systemd)
sudo cp financas.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable financas
sudo systemctl start financas

# 4. Configurar firewall (opcional)
sudo ufw allow 5000/tcp
```

### Opção 4: Heroku / Railway / Render
```bash
# Procfile já incluído (criar se necessário)
web: python app.py

# Configure as variáveis de ambiente no painel da plataforma
# Deploy via Git push
```

## 🧪 Testes

```bash
# Executar testes
pytest

# Com cobertura
pytest --cov=. --cov-report=html

# Testes específicos
pytest tests/test_auth.py
```

## �🐛 Solução de Problemas

### Aplicação não inicia
```bash
# Verificar dependências
pip install -r requirements.txt

# Verificar logs
tail -f app.log

# Verificar porta
netstat -tlnp | grep 5000
```

### Não consegue acessar externamente
```bash
# Verificar firewall
sudo ufw status

# Verificar se está rodando
ps aux | grep python

# Testar localmente
curl http://localhost:5000
```

### Problemas de autenticação
```bash
# Verificar banco de dados
sqlite3 financas.db
SELECT * FROM usuarios;

# Resetar senha (se necessário)
# Editar diretamente no banco
```

## 📞 Suporte

Se tiver problemas:
1. Verifique os logs
2. Teste localmente primeiro
3. Verifique firewall e rede
4. Confirme que todas as dependências estão instaladas

## 📄 Licença

Este projeto é de uso pessoal. Sinta-se livre para usar e modificar conforme necessário.

---

**Desenvolvido com ❤️ para controle financeiro pessoal**
