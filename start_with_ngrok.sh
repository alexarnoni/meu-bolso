#!/bin/bash

# Cores para output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================"
echo -e "    MEU BOLSO - Iniciando com ngrok"
echo -e "========================================${NC}"
echo

# Verificar se ngrok está instalado
if ! command -v ngrok &> /dev/null; then
    echo -e "${YELLOW}ngrok não encontrado. Instalando...${NC}"
    
    # Baixar ngrok
    wget https://bin.equinox.io/c/bNyj1mQVY4c/ngrok-v3-stable-linux-amd64.tgz
    tar -xzf ngrok-v3-stable-linux-amd64.tgz
    sudo mv ngrok /usr/local/bin/
    rm ngrok-v3-stable-linux-amd64.tgz
    
    echo -e "${GREEN}ngrok instalado!${NC}"
    echo -e "${YELLOW}IMPORTANTE: Configure sua authtoken do ngrok:${NC}"
    echo "ngrok config add-authtoken SEU_TOKEN_AQUI"
    echo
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

echo -e "${GREEN}Iniciando aplicação na porta 5000...${NC}"
echo -e "${BLUE}Usuário: admin${NC}"
echo -e "${BLUE}Senha: admin123${NC}"
echo

# Iniciar aplicação em background
python3 app.py &
APP_PID=$!

# Aguardar aplicação iniciar
sleep 3

echo -e "${GREEN}Aplicação iniciada! PID: $APP_PID${NC}"
echo

# Iniciar ngrok na porta 5000
echo -e "${BLUE}Iniciando ngrok na porta 5000...${NC}"
echo -e "${YELLOW}URL pública será exibida abaixo:${NC}"
echo

ngrok http 5000 --log=stdout

# Função de limpeza ao sair
cleanup() {
    echo
    echo -e "${YELLOW}Parando aplicação...${NC}"
    kill $APP_PID 2>/dev/null
    echo -e "${GREEN}Aplicação parada!${NC}"
    exit 0
}

# Capturar Ctrl+C
trap cleanup SIGINT SIGTERM