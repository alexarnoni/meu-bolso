#!/bin/bash

# Script para iniciar o servidor da porta 80
# Este script deve ser executado com privilégios de root

echo "=== Iniciando Servidor Porta 80 ==="

# Verifica se está rodando como root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Este script precisa ser executado como root (sudo)"
    echo "Execute: sudo ./start_port_80.sh"
    exit 1
fi

# Verifica se o Python está disponível
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 não encontrado"
    exit 1
fi

# Verifica se o arquivo do servidor existe
if [ ! -f "port_80_server.py" ]; then
    echo "❌ Arquivo port_80_server.py não encontrado"
    exit 1
fi

# Mata processos existentes na porta 80 (se houver)
echo "🔍 Verificando processos na porta 80..."
if lsof -ti:80 > /dev/null 2>&1; then
    echo "⚠️  Encontrados processos na porta 80, finalizando..."
    lsof -ti:80 | xargs kill -9 2>/dev/null || true
    sleep 2
fi

# Inicia o servidor
echo "🚀 Iniciando servidor na porta 80..."
python3 port_80_server.py

echo "✓ Servidor finalizado"