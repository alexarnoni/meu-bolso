from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
import sqlite3
from datetime import datetime
from contextlib import contextmanager
import hashlib
import secrets
import os

app = Flask(__name__)

# =======================
# Configurações de segurança
# =======================
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))

# Define se o cookie de sessão deve ser enviado apenas por HTTPS
app.config['SESSION_COOKIE_SECURE'] = os.getenv('FLASK_SESSION_COOKIE_SECURE', '').strip().lower() in {
    '1', 'true', 'yes', 'on'
}
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Arquivo do banco de dados
DB_FILE = 'financas.db'

# Context manager para conexão com o banco
@contextmanager
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row  # Retorna resultados como dicionários
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

# =======================
# Inicializar banco de dados
# =======================
def init_db():
    with get_db() as conn:
        cursor = conn.cursor()

        # Tabela de contas bancárias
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

        # Inserir contas padrão
        contas_padrao = [
            ('Santander', 0.0, '#EC0000'),
            ('Nubank', 0.0, '#8A05BE'),
            ('Mercado Pago', 0.0, '#00B1EA'),
            ('Inter', 0.0, '#FF8C00')
        ]
        for nome, saldo, cor in contas_padrao:
            cursor.execute('INSERT OR IGNORE INTO contas (nome, saldo_atual, cor) VALUES (?, ?, ?)', (nome, saldo, cor))

        # Tabela de configurações
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                chave TEXT PRIMARY KEY,
                valor REAL
            )
        ''')

        # Inserir saldo inicial se não existir
        cursor.execute('''
            INSERT OR IGNORE INTO config (chave, valor) 
            VALUES ('saldo_inicial', 885.00)
        ''')

        # Tabela de categorias
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT UNIQUE NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        # Categorias padrão
        categorias_padrao = ['PIX', 'Parcelamento', 'Serviço', 'Variável', 'Receita', 'Imprevisto']
        for cat in categorias_padrao:
            cursor.execute('INSERT OR IGNORE INTO categorias (nome) VALUES (?)', (cat,))

        # Tabela de transações
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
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
                FOREIGN KEY (categoria) REFERENCES categorias(nome),
                FOREIGN KEY (conta_id) REFERENCES contas(id),
                FOREIGN KEY (conta_destino_id) REFERENCES contas(id)
            )
        ''')

        # Tabela de histórico de saldos
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS historico_saldos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conta_id INTEGER NOT NULL,
                saldo_anterior REAL NOT NULL,
                saldo_novo REAL NOT NULL,
                motivo TEXT NOT NULL,
                data_alteracao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conta_id) REFERENCES contas(id)
            )
        ''')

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

        # Criar usuário padrão se não existir
        cursor.execute('SELECT COUNT(*) FROM usuarios')
        if cursor.fetchone()[0] == 0:
            salt = secrets.token_hex(16)
            password_hash = hashlib.pbkdf2_hmac('sha256', b'admin123', salt.encode(), 100000).hex()
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, salt) 
                VALUES (?, ?, ?)
            ''', ('admin', password_hash, salt))

        # Índices
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_mes_ano ON transacoes(mes, ano)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tipo ON transacoes(tipo)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pago ON transacoes(pago)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_categoria ON transacoes(categoria)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_conta_id ON transacoes(conta_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_historico_conta ON historico_saldos(conta_id)')

# Inicializar banco ao iniciar
init_db()

# =======================
# Funções de autenticação
# =======================
def hash_password(password, salt):
    return hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000).hex()

def verify_password(username, password):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT password_hash, salt FROM usuarios WHERE username = ? AND ativo = 1', (username,))
        result = cursor.fetchone()
        if result:
            stored_hash, salt = result
            password_hash = hash_password(password, salt)
            return password_hash == stored_hash
        return False

def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

def update_last_login(username):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ultimo_login = CURRENT_TIMESTAMP WHERE username = ?', (username,))

# =======================
# Rotas e templates
# =======================
# (mantém exatamente como você já tem — LOGIN_TEMPLATE, HTML_TEMPLATE, rotas /login, /logout, /api/... etc.)
# Não há mais conflitos nessa parte.
# =======================

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
