import sqlite3
import os
from contextlib import contextmanager

DATABASE_PATH = 'financas.db'

def get_db():
    """Retorna conexão com o banco de dados"""
    return sqlite3.connect(DATABASE_PATH)

@contextmanager
def get_db():
    """Context manager para conexão com banco de dados"""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

def init_database():
    """Inicializa o banco de dados com todas as tabelas"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Tabela de configurações
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                chave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            )
        ''')
        
        # Tabela de usuários
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT DEFAULT '',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                plan TEXT DEFAULT 'free',
                plan_expires_at TIMESTAMP,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ultimo_login TIMESTAMP
            )
        ''')
        
        # Tabela de categorias
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                nome TEXT PRIMARY KEY,
                cor TEXT DEFAULT '#6B7280'
            )
        ''')
        
        # Tabela de contas
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                saldo_atual REAL DEFAULT 0.0,
                cor TEXT DEFAULT '#6B7280',
                ativo BOOLEAN DEFAULT 1
            )
        ''')
        
        # Tabela de transações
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
        
        # Tabela de histórico de saldos
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS historico_saldos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conta_id INTEGER NOT NULL,
                saldo_anterior REAL NOT NULL,
                saldo_novo REAL NOT NULL,
                data_mudanca TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conta_id) REFERENCES contas(id)
            )
        ''')
        
        # Inserir dados padrão
        cursor.execute('INSERT OR IGNORE INTO config (chave, valor) VALUES (?, ?)', ('saldo_inicial', '0.0'))
        
        # Usuário padrão admin
        cursor.execute('SELECT id FROM usuarios WHERE username = ?', ('admin',))
        if not cursor.fetchone():
            from utils.security import hash_password
            password_hash = hash_password('admin123')
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, salt)
                VALUES (?, ?, ?)
            ''', ('admin', password_hash, ''))
        
        # Categorias padrão
        categorias_padrao = ['PIX', 'Parcelamento', 'Serviço', 'Variável', 'Receita', 'Imprevisto']
        for cat in categorias_padrao:
            cursor.execute('INSERT OR IGNORE INTO categorias (nome) VALUES (?)', (cat,))
        
        # Conta padrão
        cursor.execute('SELECT id FROM contas WHERE nome = ?', ('Conta Principal',))
        if not cursor.fetchone():
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor)
                VALUES (?, ?, ?)
            ''', ('Conta Principal', 0.0, '#3B82F6'))
        
        conn.commit()
