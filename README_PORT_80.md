# Servidor Porta 80 - Solução Completa

Este projeto mantém a porta 80 sempre ocupada com um servidor HTTP simples.

## 📁 Arquivos Criados

- `port_80_server.py` - Servidor Python que ocupa a porta 80
- `start_port_80.sh` - Script para iniciar o servidor manualmente
- `manage_port_80.sh` - Script para gerenciar o serviço systemd
- `port-80-server.service` - Arquivo de configuração do systemd
- `README_PORT_80.md` - Este arquivo de documentação

## 🚀 Como Usar

### Opção 1: Execução Manual (Temporária)

```bash
# Executa o servidor diretamente (precisa de sudo)
sudo python3 port_80_server.py
```

### Opção 2: Script de Inicialização

```bash
# Usa o script de inicialização
sudo ./start_port_80.sh
```

### Opção 3: Serviço Systemd (Recomendado)

```bash
# Instala o serviço
sudo ./manage_port_80.sh install

# Habilita inicialização automática
sudo ./manage_port_80.sh enable

# Inicia o serviço
sudo ./manage_port_80.sh start

# Verifica status
sudo ./manage_port_80.sh status
```

## 🛠️ Comandos Disponíveis

O script `manage_port_80.sh` oferece os seguintes comandos:

- `install` - Instala o serviço systemd
- `start` - Inicia o serviço
- `stop` - Para o serviço
- `restart` - Reinicia o serviço
- `status` - Mostra status do serviço
- `enable` - Habilita inicialização automática
- `disable` - Desabilita inicialização automática
- `uninstall` - Remove o serviço
- `logs` - Mostra logs do serviço
- `test` - Testa se a porta 80 está respondendo

## 🧪 Testando

Para verificar se a porta 80 está funcionando:

```bash
# Teste simples
curl http://localhost:80

# Ou use o comando de teste do script
./manage_port_80.sh test
```

## 📋 Características

- ✅ Mantém a porta 80 sempre ocupada
- ✅ Responde a requisições HTTP básicas
- ✅ Reinicia automaticamente em caso de falha
- ✅ Logs detalhados via systemd
- ✅ Fácil instalação e gerenciamento
- ✅ Suporte a múltiplas conexões simultâneas

## ⚠️ Requisitos

- Python 3.x
- Privilégios de root (sudo) para usar a porta 80
- Sistema Linux com systemd (para o serviço)

## 🔧 Solução de Problemas

### Erro de Permissão
```
❌ Erro: Precisa de privilégios de root para usar a porta 80
```
**Solução:** Execute com `sudo`

### Porta já em uso
```
❌ Erro ao fazer bind na porta 80: [Errno 98] Address already in use
```
**Solução:** O script `start_port_80.sh` mata processos existentes automaticamente

### Serviço não inicia
```bash
# Verifique os logs
sudo ./manage_port_80.sh logs

# Verifique o status
sudo ./manage_port_80.sh status
```

## 🎯 Objetivo Alcançado

Com esta solução, a porta 80 ficará sempre ocupada, impedindo que outros serviços tentem usar essa porta. O servidor responde com uma página simples confirmando que a porta está ativa.