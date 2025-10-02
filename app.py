from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
import sqlite3
from datetime import datetime
from contextlib import contextmanager
import hashlib
import secrets
import os
import math

app = Flask(__name__)

# =======================
# Configurações de segurança
# =======================
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))

app.config['SESSION_COOKIE_SECURE'] = os.getenv('FLASK_SESSION_COOKIE_SECURE', '').strip().lower() in {
    '1', 'true', 'yes', 'on'
}
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Arquivo do banco de dados
DB_FILE = 'financas.db'

# Context manager
@contextmanager
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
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

        contas_padrao = [
            ('Santander', 0.0, '#EC0000'),
            ('Nubank', 0.0, '#8A05BE'),
            ('Mercado Pago', 0.0, '#00B1EA'),
            ('Inter', 0.0, '#FF8C00')
        ]
        for nome, saldo, cor in contas_padrao:
            cursor.execute('INSERT OR IGNORE INTO contas (nome, saldo_atual, cor) VALUES (?, ?, ?)', (nome, saldo, cor))

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS config (
                chave TEXT PRIMARY KEY,
                valor REAL
            )
        ''')
        cursor.execute('''
            INSERT OR IGNORE INTO config (chave, valor) 
            VALUES ('saldo_inicial', 885.00)
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT UNIQUE NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        for cat in ['PIX', 'Parcelamento', 'Serviço', 'Variável', 'Receita', 'Imprevisto']:
            cursor.execute('INSERT OR IGNORE INTO categorias (nome) VALUES (?)', (cat,))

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
        cursor.execute('SELECT COUNT(*) FROM usuarios')
        if cursor.fetchone()[0] == 0:
            salt = secrets.token_hex(16)
            password_hash = hashlib.pbkdf2_hmac('sha256', b'admin123', salt.encode(), 100000).hex()
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, salt) 
                VALUES (?, ?, ?)
            ''', ('admin', password_hash, salt))

        cursor.execute('CREATE INDEX IF NOT EXISTS idx_mes_ano ON transacoes(mes, ano)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tipo ON transacoes(tipo)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pago ON transacoes(pago)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_categoria ON transacoes(categoria)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_conta_id ON transacoes(conta_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_historico_conta ON historico_saldos(conta_id)')

init_db()

# =======================
# Autenticação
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
            return hash_password(password, salt) == stored_hash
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
# Função de resumo
# =======================
def calcular_resumo(mes=None, ano=None):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT valor FROM config WHERE chave = ?', ('saldo_inicial',))
        saldo_inicial = cursor.fetchone()['valor']

        query = 'SELECT tipo, SUM(valor) as total FROM transacoes WHERE 1=1'
        params = []
        if mes and ano:
            query += ' AND mes = ? AND ano = ?'
            params.extend([mes, ano])
        query += ' GROUP BY tipo'

        cursor.execute(query, params)
        resultados = {row['tipo']: row['total'] for row in cursor.fetchall()}

        receitas = resultados.get('receita', 0.0)
        despesas = resultados.get('despesa', 0.0)

        cursor.execute('SELECT id, nome, saldo_atual, cor FROM contas WHERE ativo = 1 ORDER BY nome')
        contas = [dict(row) for row in cursor.fetchall()]

        saldo_total = sum(conta['saldo_atual'] for conta in contas)

        return {
            'receitas': receitas,
            'despesas': despesas,
            'saldo': saldo_total,
            'economia': receitas - despesas,
            'contas': contas
        }

# =======================
# Rotas principais e APIs
# =======================
# (templates e rotas /login, /logout, /api/... ficam iguais ao que você já tem)

@app.route('/api/contas/saldos', methods=['POST'])
@login_required
def api_atualizar_saldos():
    dados = request.get_json(silent=True) or {}
    alteracoes = dados.get('alteracoes')

    if not isinstance(alteracoes, list):
        return jsonify({'success': False, 'error': 'Lista de alterações inválida.'}), 400

    entradas_normalizadas = []
    for indice, alteracao in enumerate(alteracoes, start=1):
        if not isinstance(alteracao, dict):
            return jsonify({'success': False, 'error': f'Alteração #{indice} em formato inválido.'}), 400

        conta_id = alteracao.get('id')
        saldo_atual = alteracao.get('saldo_atual')

        if conta_id is None:
            return jsonify({'success': False, 'error': f'Conta inválida na alteração #{indice}.'}), 400
        if saldo_atual is None:
            return jsonify({'success': False, 'error': f'O saldo da conta {conta_id} não pode ser vazio.'}), 400

        try:
            saldo_normalizado = float(saldo_atual)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'error': f'O saldo da conta {conta_id} deve ser numérico.'}), 400

        if math.isnan(saldo_normalizado):
            return jsonify({'success': False, 'error': f'O saldo da conta {conta_id} não pode ser NaN.'}), 400

        entradas_normalizadas.append({'id': conta_id, 'saldo_atual': saldo_normalizado})

    with get_db() as conn:
        cursor = conn.cursor()
        for alteracao in entradas_normalizadas:
            cursor.execute('SELECT saldo_atual FROM contas WHERE id = ?', (alteracao['id'],))
            saldo_anterior = cursor.fetchone()['saldo_atual']

            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ?', 
                           (alteracao['saldo_atual'], alteracao['id']))

            cursor.execute('''
                INSERT INTO historico_saldos (conta_id, saldo_anterior, saldo_novo, motivo)
                VALUES (?, ?, ?, ?)
            ''', (alteracao['id'], saldo_anterior, alteracao['saldo_atual'], 'Ajuste manual'))

    return jsonify({'success': True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
