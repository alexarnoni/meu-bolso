#!/bin/bash

# Cores para output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Seu domínio ngrok
NGROK_DOMAIN="spiflicated-michele-uninferentially.ngrok-free.dev"

echo -e "${BLUE}========================================"
echo -e "    MEU BOLSO - Iniciando com ngrok"
echo -e "========================================${NC}"
echo -e "${YELLOW}Domínio: $NGROK_DOMAIN${NC}"
echo

# Verificar se ngrok está instalado
if ! command -v ngrok &> /dev/null; then
    echo -e "${RED}ngrok não encontrado!${NC}"
    echo "Instale o ngrok primeiro:"
    echo "1. Acesse: https://ngrok.com/download"
    echo "2. Baixe e instale"
    echo "3. Configure sua authtoken"
    exit 1
fi

# Verificar se o banco de dados existe e está inicializado
if [ ! -f "financas.db" ] || [ ! -s "financas.db" ]; then
    echo -e "${YELLOW}Inicializando banco de dados...${NC}"
    python3 -c "
import sqlite3
import hashlib
import secrets

def get_db():
    conn = sqlite3.connect('financas.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Tabela de usuários
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                ativo BOOLEAN NOT NULL DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ultimo_login TIMESTAMP
            )
        ''')
        
        # Outras tabelas necessárias
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT UNIQUE NOT NULL,
                saldo_atual REAL NOT NULL DEFAULT 0.0,
                cor TEXT NOT NULL DEFAULT '#3B82F6',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT UNIQUE NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('receita', 'despesa', 'transferencia')),
                descricao TEXT NOT NULL,
                valor REAL NOT NULL,
                categoria TEXT NOT NULL,
                conta_id INTEGER DEFAULT 1,
                conta_destino_id INTEGER,
                mes INTEGER NOT NULL,
                ano INTEGER NOT NULL,
                pago BOOLEAN NOT NULL DEFAULT 0,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_parcelamento BOOLEAN NOT NULL DEFAULT 0,
                parcela_atual INTEGER DEFAULT 1,
                total_parcelas INTEGER DEFAULT 1,
                parcela_id TEXT,
                valor_original REAL,
                FOREIGN KEY (categoria) REFERENCES categorias(nome),
                FOREIGN KEY (conta_id) REFERENCES contas(id),
                FOREIGN KEY (conta_destino_id) REFERENCES contas(id),
                FOREIGN KEY (user_id) REFERENCES usuarios(username)
            )
        ''')
        
        # Inserir dados padrão
        contas_padrao = [
            ('Santander', 0.0, '#EC0000'),
            ('Nubank', 0.0, '#8A05BE'),
            ('Mercado Pago', 0.0, '#00B1EA'),
            ('Inter', 0.0, '#FF8C00')
        ]
        for nome, saldo, cor in contas_padrao:
            cursor.execute('INSERT OR IGNORE INTO contas (nome, saldo_atual, cor) VALUES (?, ?, ?)', (nome, saldo, cor))
        
        categorias_padrao = ['PIX', 'Parcelamento', 'Serviço', 'Variável', 'Receita', 'Imprevisto']
        for cat in categorias_padrao:
            cursor.execute('INSERT OR IGNORE INTO categorias (nome) VALUES (?)', (cat,))
        
        # Criar usuário admin se não existir
        cursor.execute('SELECT COUNT(*) FROM usuarios')
        if cursor.fetchone()[0] == 0:
            salt = secrets.token_hex(16)
            password_hash = hashlib.sha256(('admin123' + salt).encode()).hexdigest()
            full_hash = f'{salt}:{password_hash}'
            
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, salt) 
                VALUES (?, ?, ?)
            ''', ('admin', full_hash, salt))
            
            print('Usuário admin criado: username=admin, password=admin123')

init_db()
print('Banco de dados inicializado!')
"
fi

# Instalar dependências se necessário
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}Criando ambiente virtual...${NC}"
    python3 -m venv venv
fi

source venv/bin/activate
pip install -r requirements.txt > /dev/null 2>&1

echo -e "${GREEN}Banco de dados e dependências OK!${NC}"
echo

# Verificar se já existe um processo na porta 80
if lsof -Pi :80 -sTCP:LISTEN -t >/dev/null ; then
    echo -e "${YELLOW}Porta 80 já está em uso. Parando processo anterior...${NC}"
    sudo pkill -f "python.*app.py" 2>/dev/null || true
    sleep 2
fi

echo -e "${GREEN}Iniciando aplicação na porta 80...${NC}"
echo -e "${BLUE}Usuário: admin${NC}"
echo -e "${BLUE}Senha: admin123${NC}"
echo

# Iniciar aplicação em background com sudo (necessário para porta 80)
sudo python3 app.py &
APP_PID=$!

# Aguardar aplicação iniciar
sleep 3

echo -e "${GREEN}Aplicação iniciada! PID: $APP_PID${NC}"
echo

# Verificar se ngrok já está rodando
if pgrep -f "ngrok" > /dev/null; then
    echo -e "${YELLOW}ngrok já está rodando. Parando processo anterior...${NC}"
    pkill -f "ngrok" 2>/dev/null || true
    sleep 2
fi

echo -e "${BLUE}Iniciando ngrok com domínio: $NGROK_DOMAIN${NC}"
echo -e "${YELLOW}Aguarde alguns segundos para o ngrok inicializar...${NC}"
echo

# Iniciar ngrok com domínio específico
ngrok http 80 --domain=$NGROK_DOMAIN --log=stdout &
NGROK_PID=$!

# Aguardar ngrok inicializar
sleep 5

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}    APLICAÇÃO RODANDO!${NC}"
echo -e "${GREEN}========================================${NC}"
echo -e "${BLUE}URL Pública: https://$NGROK_DOMAIN${NC}"
echo -e "${BLUE}URL Local: http://localhost:80${NC}"
echo
echo -e "${YELLOW}Credenciais:${NC}"
echo -e "  Usuário: ${GREEN}admin${NC}"
echo -e "  Senha: ${GREEN}admin123${NC}"
echo
echo -e "${YELLOW}Para parar: Ctrl+C${NC}"
echo

# Função de limpeza ao sair
cleanup() {
    echo
    echo -e "${YELLOW}Parando aplicação e ngrok...${NC}"
    sudo kill $APP_PID 2>/dev/null || true
    kill $NGROK_PID 2>/dev/null || true
    sudo pkill -f "python.*app.py" 2>/dev/null || true
    pkill -f "ngrok" 2>/dev/null || true
    echo -e "${GREEN}Aplicação e ngrok parados!${NC}"
    exit 0
}

# Capturar Ctrl+C
trap cleanup SIGINT SIGTERM

# Manter script rodando
while true; do
    sleep 1
done