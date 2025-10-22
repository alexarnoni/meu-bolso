# -*- coding: utf-8 -*-
from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for, g, current_app
import os # Para ler variáveis de ambiente
import psycopg2 # Para PostgreSQL (Neon DB)
from psycopg2.extras import DictCursor # Para resultados como dicionário
from datetime import datetime
import time
from urllib.parse import urlparse
import secrets # Para gerar tokens CSRF

# Importar o novo db_core (que usa psycopg2)
# init_db_app é a antiga 'init_app' de db_core
from db_core import get_db, close_db, init_app as init_db_app

# Importar blueprints (sem mudanças aqui)
from routes.graficos import graficos_bp
from routes.transacoes import transacoes_bp
from routes.contas import contas_bp
from routes.usuarios import usuarios_bp
from routes.resumo import resumo_bp
from routes.metas import metas_bp
from routes.orcamentos import orcamentos_bp
from routes.transferencias import transferencias_bp
from routes.temas import temas_bp
from routes.relatorios import relatorios_bp
from routes.alertas import alertas_bp
from routes.admin import admin_bp
from routes.perfil import perfil_bp
from routes.investimentos import investimentos_bp

# Importar utils (sem mudanças)
from utils.security import csrf_protect, hash_password, login_required, verify_password

app = Flask(__name__)

# === CONFIGURAÇÃO DE SEGURANÇA PARA DEPLOY ===
# Lê a SECRET_KEY de uma variável de ambiente. ESSENCIAL para produção.
# Use uma chave longa e aleatória no Cloud Run
app.secret_key = os.environ.get('SECRET_KEY', 'uma-chave-secreta-padrao-para-desenvolvimento')

# Configurações de Cookie (como estavam)
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'True').lower() == 'true'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# === INICIALIZAÇÃO DO BANCO DE DADOS ===
# Registra as funções get_db e close_db com o app Flask
init_db_app(app)

# === REGISTRO DOS BLUEPRINTS ===
app.register_blueprint(graficos_bp)
app.register_blueprint(transacoes_bp)
app.register_blueprint(contas_bp)
app.register_blueprint(usuarios_bp)
app.register_blueprint(resumo_bp)
app.register_blueprint(metas_bp)
app.register_blueprint(orcamentos_bp)
app.register_blueprint(transferencias_bp)
app.register_blueprint(temas_bp)
app.register_blueprint(relatorios_bp)
app.register_blueprint(alertas_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(perfil_bp)
app.register_blueprint(investimentos_bp)


# === MIDDLEWARE DE SEGURANÇA GLOBAL ===
@app.before_request
def before_request_funcs():
    # Honeypots (como estava)
    honeypot_paths = ['/wp-admin', '/phpmyadmin', '/.env', '/api/debug', '/api/test']
    # Não bloquear /admin ou /api/admin, deixar @login_required cuidar disso
    if any(honeypot in request.path for honeypot in honeypot_paths):
        app.logger.warning(f"HONEYPOT ATIVADO: {request.path} de IP {request.remote_addr}")
        return "Not Found", 404

    # Rotação de sessão (como estava)
    if 'user_id' in session:
        now = time.time()
        last_activity = session.get('last_activity', now)
        if now - last_activity > 1800:  # 30 minutos
            session.clear()
            return redirect(url_for('login'))
        session['last_activity'] = now

    # Gerar token CSRF se não existir e adicionar ao 'g'
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_urlsafe(32)
    g.csrf_token = session.get('csrf_token')


# === HEADERS DE SEGURANÇA ===
@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    
    # CSP Básico (ajustado)
    csp_segments = [
        "default-src 'self'",
        "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdn.tailwindcss.com",
        "style-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com",
        "img-src 'self' data:",
        "font-src 'self' https://fonts.gstatic.com", # Se usar Google Fonts
        "connect-src 'self' https://cdn.jsdelivr.net",
        "frame-ancestors 'none'",
        "form-action 'self'",
        "base-uri 'self'",
        "object-src 'none'",
    ]
    response.headers['Content-Security-Policy'] = '; '.join(csp_segments)
    
    # CORS (simplificado, ajuste ALLOWED_ORIGINS no Cloud Run)
    allowed_origins_list = os.environ.get('ALLOWED_ORIGINS', '').split(',')
    origin = request.headers.get('Origin')
    if origin and (origin in allowed_origins_list or '*' in allowed_origins_list):
        response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
        response.headers['Vary'] = 'Origin'

    return response

# === ROTA DE HEALTH CHECK ===
@app.route('/healthz', methods=['GET'])
def healthz():
    """Verifica a saúde da aplicação e do banco de dados."""
    try:
        # Tenta pegar uma conexão e fazer uma query simples
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.close()
        # Não feche a conexão, o teardown cuida disso
        return jsonify({"status": "ok", "db_connection": "ok"}), 200
    except Exception as e:
        app.logger.error(f"Health check failed: DB connection error - {e}")
        return jsonify({"status": "error", "db_connection": "failed", "error": str(e)}), 503

# === FUNÇÕES DE BANCO (ADAPTADAS PARA POSTGRESQL) ===

def criar_dados_padrao_usuario(username, conn=None):
    """Cria categorias e conta padrão para novo usuário no PostgreSQL"""
    app.logger.info(f"Criando dados padrão para o usuário: {username}")
    
    # Garante que temos uma conexão
    created_internally = False
    if conn is None:
        conn = get_db()
        created_internally = True # Indica que precisamos commitar

    try:
        cursor = conn.cursor()

        # Categorias padrão (usando %s para placeholders)
        categorias_padrao = [
            'PIX', 'Parcelamento', 'Serviço', 'Variável', 'Receita', 'Imprevisto',
            'Alimentação', 'Transporte', 'Moradia', 'Lazer', 'Saúde', 'Educação'
        ]
        # ON CONFLICT previne duplicatas
        sql_cat = "INSERT INTO categorias (nome, user_id) VALUES (%s, %s) ON CONFLICT (nome, user_id) DO NOTHING"
        for categoria in categorias_padrao:
            cursor.execute(sql_cat, (categoria, username))
        app.logger.info(f"Categorias padrão inseridas/ignoradas para {username}")

        # Contas padrão (usando %s)
        contas_padrao = [
            ('Santander', 0.0, '#EC0000', 'corrente'),
            ('Nubank', 0.0, '#8A05BE', 'corrente'),
            ('Mercado Pago', 0.0, '#00B1EA', 'corrente'),
            ('Inter', 0.0, '#FF8C00', 'corrente')
        ]
        sql_conta = """
            INSERT INTO contas (nome, saldo_atual, cor, user_id, tipo_conta)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (nome, user_id) DO NOTHING
        """
        for nome, saldo, cor, tipo in contas_padrao:
            cursor.execute(sql_conta, (nome, saldo, cor, username, tipo))
        app.logger.info(f"Contas padrão inseridas/ignoradas para {username}")

        cursor.close()
        if created_internally:
            conn.commit() # Commit apenas se a conexão foi aberta aqui
            app.logger.info(f"Commit dos dados padrão para {username}")

    except Exception as e:
        app.logger.error(f"Erro ao criar dados padrão para {username}: {e}")
        if created_internally:
            conn.rollback() # Rollback em caso de erro
        # Não re-lança o erro para não quebrar o registro do usuário
        
def init_db():
    """
    Inicializa o esquema do banco de dados PostgreSQL.
    CRIA AS TABELAS SE NÃO EXISTIREM.
    """
    app.logger.info("Verificando/Inicializando esquema do banco de dados PostgreSQL...")
    try:
        conn = get_db() # Pega a conexão
        cursor = conn.cursor()

        # Tabela de usuários (DEVE SER CRIADA PRIMEIRO)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS usuarios (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                email TEXT,
                password_hash TEXT NOT NULL,
                salt TEXT DEFAULT '', 
                ativo BOOLEAN NOT NULL DEFAULT TRUE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                ultimo_login TIMESTAMP WITH TIME ZONE
            );
        ''')
        app.logger.info("Tabela 'usuarios' verificada/criada.")

        # Tabela de contas (com Foreign Key para usuarios)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contas (
                id SERIAL PRIMARY KEY,
                nome TEXT NOT NULL,
                saldo_atual REAL NOT NULL DEFAULT 0.0,
                cor TEXT NOT NULL DEFAULT '#3B82F6',
                ativo BOOLEAN NOT NULL DEFAULT TRUE,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                tipo_conta TEXT NOT NULL DEFAULT 'corrente' CHECK(tipo_conta IN ('corrente', 'cartao')),
                limite_total REAL,
                dia_fechamento INTEGER,
                dia_vencimento INTEGER,
                UNIQUE(nome, user_id)
            );
        ''')
        app.logger.info("Tabela 'contas' verificada/criada.")

        # Tabela de categorias (com Foreign Key para usuarios)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS categorias (
                id SERIAL PRIMARY KEY,
                nome TEXT NOT NULL,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(nome, user_id)
            );
        ''')
        app.logger.info("Tabela 'categorias' verificada/criada.")

        # Tabela de transações (com Foreign Keys)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transacoes (
                id SERIAL PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                tipo TEXT NOT NULL CHECK(tipo IN ('receita', 'despesa', 'transferencia_saida', 'transferencia_entrada', 'pagamento_fatura')),
                descricao TEXT NOT NULL,
                valor REAL NOT NULL,
                categoria TEXT, 
                conta_id INTEGER NOT NULL REFERENCES contas(id) ON DELETE CASCADE,
                conta_destino_id INTEGER REFERENCES contas(id) ON DELETE SET NULL,
                mes INTEGER NOT NULL,
                ano INTEGER NOT NULL,
                pago BOOLEAN NOT NULL DEFAULT FALSE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                is_parcelamento BOOLEAN NOT NULL DEFAULT FALSE,
                parcela_atual INTEGER,
                total_parcelas INTEGER,
                parcela_id UUID, 
                valor_original REAL 
            );
        ''')
        app.logger.info("Tabela 'transacoes' verificada/criada.")
        
        # Tabela de metas
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metas (
                id SERIAL PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                nome TEXT NOT NULL,
                valor_alvo REAL NOT NULL,
                valor_atual REAL DEFAULT 0.0,
                data_limite DATE NOT NULL,
                categoria TEXT DEFAULT 'geral',
                descricao TEXT,
                ativa BOOLEAN DEFAULT TRUE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        app.logger.info("Tabela 'metas' verificada/criada.")

        # Tabela de investimentos
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS investimentos (
                id SERIAL PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                nome TEXT NOT NULL,
                tipo TEXT NOT NULL CHECK(tipo IN ('renda_fixa', 'acoes', 'fundos', 'cripto')),
                valor_investido REAL NOT NULL,
                valor_atual REAL NOT NULL,
                data_investimento DATE NOT NULL,
                instituicao TEXT,
                observacoes TEXT,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        app.logger.info("Tabela 'investimentos' verificada/criada.")

        # Tabela de orcamentos
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orcamentos (
                id SERIAL PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                categoria TEXT NOT NULL, 
                limite_mensal REAL NOT NULL,
                mes INTEGER NOT NULL,
                ano INTEGER NOT NULL,
                ativo BOOLEAN DEFAULT TRUE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, categoria, mes, ano)
            );
        ''')
        app.logger.info("Tabela 'orcamentos' verificada/criada.")
        
        # Tabela de transferencias (se não for modelada em transacoes)
        # A sua estrutura de transacoes parece já cobrir isso.
        
        # Tabela de temas (se usar)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS temas (
                id SERIAL PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES usuarios (username) ON DELETE CASCADE,
                nome TEXT NOT NULL,
                cores TEXT NOT NULL,
                ativo BOOLEAN DEFAULT TRUE,
                criado_em TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        app.logger.info("Tabela 'temas' verificada/criada.")
        
        # Tabela de historico_saldos (para auditoria)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS historico_saldos (
                id SERIAL PRIMARY KEY,
                conta_id INTEGER NOT NULL REFERENCES contas(id) ON DELETE CASCADE,
                saldo_anterior REAL NOT NULL,
                saldo_novo REAL NOT NULL,
                motivo TEXT NOT NULL,
                data_alteracao TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
        ''')
        app.logger.info("Tabela 'historico_saldos' verificada/criada.")

        # Índices (PostgreSQL)
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_transacoes_user_mes_ano ON transacoes(user_id, ano, mes);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_contas_user ON contas(user_id);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_categorias_user ON categorias(user_id);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_metas_user ON metas(user_id);')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_investimentos_user ON investimentos(user_id);')
        app.logger.info("Índices verificados/criados.")

        # Criar usuário admin se não existir (usando %s)
        cursor.execute('SELECT COUNT(*) FROM usuarios WHERE username = %s', ('admin',))
        # fetchone() retorna uma tupla (ou DictRow), pegamos o primeiro item
        if cursor.fetchone()[0] == 0:
            app.logger.info("Usuário 'admin' não encontrado. Criando...")
            password_h = hash_password('admin123') # Defina uma senha forte aqui ou leia do ambiente
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, salt)
                VALUES (%s, %s, %s)
            ''', ('admin', password_h, ''))
            
            # Commit da criação do admin ANTES de criar dados padrão
            conn.commit() 
            app.logger.info("Usuário 'admin' criado. Criando dados padrão...")
            
            # Criar dados padrão para o admin (categorias, contas)
            criar_dados_padrao_usuario('admin', conn) # Passa a conexão
            app.logger.info("Dados padrão para 'admin' criados.")
        else:
             app.logger.info("Usuário 'admin' já existe.")

        cursor.close()
        conn.commit() # Commit final para todas as criações de tabela
        app.logger.info("Esquema do banco de dados inicializado com sucesso.")

    except psycopg2.Error as e:
        app.logger.error(f"Erro de PostgreSQL ao inicializar DB: {e}")
        if 'conn' in locals() and conn:
             conn.rollback() # Desfaz alterações em caso de erro
    except Exception as e:
        app.logger.error(f"Erro inesperado ao inicializar DB: {e}")
        if 'conn' in locals() and conn:
             conn.rollback()


def update_last_login(username):
    """Atualiza o timestamp de último login (PostgreSQL)"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        # CURRENT_TIMESTAMP é padrão SQL, funciona em PostgreSQL
        cursor.execute('UPDATE usuarios SET ultimo_login = CURRENT_TIMESTAMP WHERE username = %s', (username,))
        cursor.close()
        conn.commit()
    except Exception as e:
        app.logger.error(f"Erro ao atualizar último login para {username}: {e}")
        conn.rollback()

def calcular_resumo(mes=None, ano=None, user_id=None):
    """Calcula o resumo financeiro (PostgreSQL)"""
    if not user_id:
        return {'receitas': 0, 'despesas': 0, 'saldo': 0, 'economia': 0, 'contas': []}

    conn = get_db()
    # A conexão já usa DictCursor (definido em db_core.py)
    cursor = conn.cursor() 

    try:
        # Calcular receitas e despesas do período
        query_mov = '''
            SELECT tipo, SUM(valor) as total
            FROM transacoes
            WHERE user_id = %s AND tipo IN ('receita', 'despesa')
        '''
        params = [user_id]

        if mes and ano:
            query_mov += ' AND mes = %s AND ano = %s'
            params.extend([int(mes), int(ano)])
        elif ano:
             query_mov += ' AND ano = %s'
             params.append(int(ano))
        
        query_mov += " GROUP BY tipo"

        cursor.execute(query_mov, tuple(params))
        resultados = {row['tipo']: row['total'] for row in cursor.fetchall()}

        receitas = float(resultados.get('receita', 0.0))
        despesas = float(resultados.get('despesa', 0.0))

        # Buscar contas ATIVAS e seus saldos
        cursor.execute('''
            SELECT id, nome, saldo_atual, cor, tipo_conta, limite_total, dia_fechamento, dia_vencimento
            FROM contas
            WHERE user_id = %s AND ativo = TRUE
            ORDER BY nome
        ''', (user_id,))
        contas_raw = cursor.fetchall()

        # Calcular saldo total (somente contas correntes)
        saldo_total_corrente = sum(float(c['saldo_atual']) for c in contas_raw if c['tipo_conta'] == 'corrente')

        # Formatar contas (DictCursor já retorna dict-like)
        contas = []
        for c_row in contas_raw:
             conta_dict = dict(c_row) # Converte DictRow para dict padrão
             conta_dict['saldo_atual'] = float(conta_dict['saldo_atual'])
             
             # Adicionar lógica para buscar limite_usado/disponivel de cartões
             if conta_dict['tipo_conta'] == 'cartao':
                 # Este é um placeholder. A lógica real deve buscar faturas.
                 conta_dict['limite_usado'] = 0.0 
                 conta_dict['limite_disponivel'] = float(conta_dict.get('limite_total', 0.0))
             contas.append(conta_dict)

        resumo_final = {
            'receitas': receitas,
            'despesas': despesas,
            'saldo': saldo_total_corrente, # Saldo de contas correntes
            'economia': receitas - despesas, # Economia do período filtrado
            'contas': contas # Lista de contas
        }
        return resumo_final

    except psycopg2.Error as e:
        app.logger.error(f"Erro de DB ao calcular resumo para {user_id}: {e}")
        return {'receitas': 0, 'despesas': 0, 'saldo': 0, 'economia': 0, 'contas': [], 'error': str(e)}
    except Exception as e:
         app.logger.error(f"Erro inesperado ao calcular resumo: {e}")
         return {'receitas': 0, 'despesas': 0, 'saldo': 0, 'economia': 0, 'contas': [], 'error': str(e)}
    finally:
        if cursor:
            cursor.close()
        # Não fechar a conexão aqui, o teardown cuida disso

# === TEMPLATES HTML (COM CSRF) ===

LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Meu Bolso - Login</title>
    <link rel="stylesheet" href="/static/css/output.css">
    <style>
        .fade-in { animation: fadeIn 0.5s; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(20px); } to { opacity: 1; transform: translateY(0); } }
        .tab-content { display: none; }
        .tab-content.active { display: block; }
        .tab-button { transition: all 0.3s; }
        .tab-button.active { background-color: #3B82F6; color: white; }
    </style>
</head>
<body class="bg-gradient-to-br from-blue-50 to-indigo-100 min-h-screen flex items-center justify-center">
    <div class="bg-white rounded-2xl shadow-2xl p-8 w-full max-w-md fade-in">
        <div class="text-center mb-8">
            <div class="text-6xl mb-4">💰</div>
            <h1 class="text-3xl font-bold text-gray-800">Meu Bolso</h1>
            <p class="text-gray-600 mt-2">Controle Financeiro Pessoal</p>
        </div>
        
        {% if error %}
            <div class="mb-6 px-4 py-3 bg-red-50 text-red-700 border border-red-200 rounded-lg text-sm">
                {{ error }}
            </div>
        {% endif %}

        <div class="flex mb-6 bg-gray-100 rounded-lg p-1">
            <button onclick="showTab('login')" id="loginTab" class="tab-button flex-1 py-2 px-4 rounded-md text-sm font-medium text-gray-600 active">
                🔐 Entrar
            </button>
            <button onclick="showTab('register')" id="registerTab" class="tab-button flex-1 py-2 px-4 rounded-md text-sm font-medium text-gray-600">
                ➕ Criar Conta
            </button>
        </div>
        
        <div id="loginContent" class="tab-content active">
            <form method="POST" class="space-y-6">
                <input type="hidden" name="csrf_token" value="{{ g.csrf_token }}">
                <input type="hidden" name="action" value="login">
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Usuário</label>
                    <input type="text" name="username" required 
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="Digite seu usuário">
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Senha</label>
                    <input type="password" name="password" required 
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="Digite sua senha">
                </div>
                <button type="submit" 
                        class="w-full px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 font-semibold transition-colors">
                    🔐 Entrar
                </button>
            </form>
        </div>
        
        <div id="registerContent" class="tab-content">
            <form method="POST" class="space-y-6">
                <input type="hidden" name="csrf_token" value="{{ g.csrf_token }}">
                <input type="hidden" name="action" value="register">
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Nome de Usuário</label>
                    <input type="text" name="new_username" required 
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="Escolha um nome de usuário">
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Email</label>
                    <input type="email" name="new_email" 
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="seu@email.com (opcional)">
                    <p class="text-xs text-gray-500 mt-1">📧 Usado para recuperação de senha</p>
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Senha</label>
                    <input type="password" name="new_password" required minlength="6"
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="Digite uma senha (mín. 6 caracteres)">
                </div>
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Confirmar Senha</label>
                    <input type="password" name="confirm_password" required minlength="6"
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="Confirme sua senha">
                </div>
                <button type="submit" 
                        class="w-full px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-semibold transition-colors">
                    ➕ Criar Conta
                </button>
            </form>
        </div>
        
        <div class="mt-6 pt-4 border-t border-gray-200 text-center">
            <p class="text-xs text-gray-500">
                © 2025 <strong class="text-gray-700">Meu Bolso</strong>
            </p>
        </div>
    </div>
    
    <script>
        function showTab(tabName) {
            document.querySelectorAll('.tab-content').forEach(content => content.classList.remove('active'));
            document.querySelectorAll('.tab-button').forEach(button => button.classList.remove('active'));
            document.getElementById(tabName + 'Content').classList.add('active');
            document.getElementById(tabName + 'Tab').classList.add('active');
        }
        // Mostrar a aba de login por padrão
        document.addEventListener('DOMContentLoaded', () => showTab('login'));
    </script>
</body>
</html>
'''

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta name="csrf-token" content="{{ g.csrf_token }}">
    <title>Controle de Finanças</title>
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>💰</text></svg>">
    <link rel="stylesheet" href="/static/css/output.css">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        /* (Cole seu CSS do HTML_TEMPLATE original aqui) */
        /* ... .fade-in, .dark-mode, .tabs-container, etc ... */
        .fade-in { animation: fadeIn 0.3s; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
        /* Estilos para abas */
        .tabs-container { background: white; border-radius: 12px; box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1); margin-bottom: 2rem; overflow: hidden; }
        .dark-mode .tabs-container { background: #2d3748 !important; border-color: #4a5568 !important; }
        .tabs-header { display: flex; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); padding: 0; overflow-x: auto; }
        .tab-button { flex: 1; padding: 1.25rem 2rem; background: transparent; border: none; color: rgba(255, 255, 255, 0.7); font-weight: 600; font-size: 1rem; cursor: pointer; transition: all 0.3s ease; border-bottom: 3px solid transparent; white-space: nowrap; min-width: fit-content; }
        .tab-button:hover { background: rgba(255, 255, 255, 0.1); color: white; }
        .tab-button.active { background: rgba(255, 255, 255, 0.15); color: white; border-bottom-color: white; }
        .tab-content { display: none; animation: fadeIn 0.3s ease; }
        .tab-content.active { display: block; }
        /* ... outros estilos ... */
    </style>
</head>
<body class="bg-gradient-to-br from-slate-50 to-slate-100 min-h-screen dark:from-slate-900 dark:to-slate-800">
    <div class="container mx-auto p-4 md:p-8 max-w-7xl">
        <div class="bg-white dark:bg-slate-800 rounded-lg shadow-lg p-6 mb-6">
            <div class="flex flex-wrap items-center justify-between gap-4 mb-4">
                <h1 class="text-3xl font-bold text-slate-800 dark:text-slate-200">💰 Meu Bolso</h1>
                <div class="flex items-center gap-2 sm:gap-4 flex-wrap">
                    <div class="text-sm text-slate-600 dark:text-slate-400 bg-blue-50 dark:bg-slate-700 px-3 py-1.5 rounded-lg order-last sm:order-first">
                        <span class="font-semibold">👤 <span id="usernameDisplay">Carregando...</span></span>
                    </div>
                    <button onclick="toggleDarkMode()" id="darkModeToggle" class="px-3 py-1.5 bg-slate-600 text-white rounded-lg hover:bg-slate-700 text-sm transition-colors whitespace-nowrap">
                        🌙 Modo Noturno
                    </button>
                    <a href="{{ url_for('perfil_bp.perfil') }}" class="px-3 py-1.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm whitespace-nowrap">
                        ⚙️ Perfil
                    </a>
                    <a href="{{ url_for('admin_bp.admin_dashboard') }}" id="btnAdmin" class="px-3 py-1.5 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors text-sm whitespace-nowrap hidden">
                        🔐 Admin
                    </a>
                    <form id="logoutForm" action="{{ url_for('logout') }}" method="POST" style="display: inline;">
                         <input type="hidden" name="csrf_token" value="{{ g.csrf_token }}">
                         <button type="button" onclick="confirmLogout()" class="px-3 py-1.5 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors text-sm whitespace-nowrap">
                            🚪 Sair
                        </button>
                    </form>
                </div>
            </div>
        </div>

        <div class="tabs-container">
            <div class="tabs-header">
                <button class="tab-button active" onclick="switchTab('resumo')" id="tab-resumo">💵 Resumo</button>
                <button class="tab-button" onclick="switchTab('contas')" id="tab-contas">💳 Contas & Trans.</button>
                <button class="tab-button" onclick="switchTab('investimentos')" id="tab-investimentos">📈 Investimentos</button>
                <button class="tab-button" onclick="switchTab('relatorios')" id="tab-relatorios">📊 Relatórios</button>
            </div>
            <div class="p-4 sm:p-6">
                <div id="content-resumo" class="tab-content active">
                    <h2 class="text-2xl font-bold text-slate-800 dark:text-slate-200 mb-6">📊 Visão Geral</h2>
                     </div>

                <div id="content-contas" class="tab-content">
                    </div>

                <div id="content-investimentos" class="tab-content">
                    </div>

                <div id="content-relatorios" class="tab-content">
                    </div>
            </div>
        </div>
    </div>

    <script src="/static/js/main.js" defer></script>
    
    <script>
        function confirmLogout() {
            if (confirm("Deseja realmente sair?")) {
                document.getElementById('logoutForm').submit();
            }
        }
    </script>

    <footer class="mt-16 bg-gradient-to-r from-slate-800 to-slate-900 text-white dark-mode:from-slate-900 dark-mode:to-slate-800">
        </footer>
</body>
</html>
'''


# === ROTAS DE AUTENTICAÇÃO (ADAPTADAS PARA POSTGRESQL) ===

@app.route('/login', methods=['GET', 'POST'])
@csrf_protect # Protege a rota contra CSRF
def login():
    error = None
    status = 200

    if request.method == 'POST':
        action = request.form.get('action', 'login').lower()
        conn = get_db()
        cursor = conn.cursor()

        try:
            if action == 'register':
                # --- Lógica de Registro ---
                username = request.form.get('new_username', '').strip()
                email = request.form.get('new_email', '').strip()
                password = request.form.get('new_password')
                confirm_password = request.form.get('confirm_password')

                if not username or not password or not confirm_password:
                    error, status = 'Preencha todos os campos do cadastro.', 400
                elif password != confirm_password:
                    error, status = 'As senhas informadas não conferem.', 400
                elif len(password) < 6:
                    error, status = 'A senha deve conter pelo menos 6 caracteres.', 400
                # elif not email or '@' not in email: # Email é opcional
                #     error, status = 'Informe um email válido.', 400
                else:
                    # Verificar se usuário já existe
                    cursor.execute('SELECT 1 FROM usuarios WHERE username = %s', (username,))
                    if cursor.fetchone():
                        error, status = 'Usuário já existe.', 409 # 409 Conflict
                    else:
                        # Criar novo usuário
                        password_hash = hash_password(password)
                        cursor.execute(
                            '''
                            INSERT INTO usuarios (username, email, password_hash, salt)
                            VALUES (%s, %s, %s, %s)
                            ''',
                            (username, email if email else None, password_hash, '')
                        )
                        # *IMPORTANTE*: Criar dados padrão APENAS no registro
                        criar_dados_padrao_usuario(username, conn) # Passa a conexão
                        
                        conn.commit() # Salva o usuário e os dados padrão
                        
                        # Logar o usuário recém-criado
                        session['user_id'] = username
                        session['last_activity'] = time.time()
                        update_last_login(username) # Atualiza login (commita separado)
                        return redirect(url_for('index'))

            else:
                # --- Lógica de Login ---
                username = request.form.get('username', '').strip()
                password = request.form.get('password')

                if not username or not password:
                    error, status = 'Informe usuário e senha.', 400
                else:
                    cursor.execute(
                        'SELECT username, password_hash FROM usuarios WHERE username = %s AND ativo = TRUE',
                        (username,)
                    )
                    user = cursor.fetchone()
                    
                    if user and verify_password(password, user['password_hash']):
                        session['user_id'] = user['username']
                        session['last_activity'] = time.time()
                        update_last_login(user['username']) # Atualiza login
                        # *CORREÇÃO*: Não chamar criar_dados_padrao_usuario aqui
                        return redirect(url_for('index'))
                    else:
                        error, status = 'Usuário ou senha inválidos.', 401
                        
        except (psycopg2.Error, Exception) as e:
            conn.rollback() # Desfaz qualquer mudança em caso de erro
            app.logger.error(f"Erro no login/registro: {e}")
            error, status = 'Erro interno do servidor ao processar sua solicitação.', 500
        finally:
            cursor.close()
            # Não fechar conn, o teardown cuida disso

    # GET request ou falha no POST
    # Passar 'g' para o template ter acesso a g.csrf_token
    response = render_template_string(LOGIN_TEMPLATE, error=error, g=g)
    return (response, status) if status != 200 else response


@app.route('/logout', methods=['POST'])
@login_required
@csrf_protect # Protege o logout
def logout():
    session.clear() # Limpa toda a sessão
    return redirect(url_for('login'))


# === ROTA PRINCIPAL ===
@app.route('/')
@login_required
def index():
    # Passar 'g' para o template ter acesso a g.csrf_token
    return render_template_string(HTML_TEMPLATE, g=g)

# === ROTAS DE API (ADAPTADAS PARA POSTGRESQL) ===

@app.route('/api/user-info')
@login_required
def api_user_info():
    """Retorna o nome do usuário logado."""
    user_id = session.get('user_id')
    return jsonify({'username': user_id, 'is_admin': user_id == 'admin'})

@app.route('/api/csrf', methods=['GET'])
@login_required
def api_csrf_token():
    """Fornece o token CSRF para requisições JS (Fetch/AJAX)."""
    return jsonify({'csrf': g.csrf_token})


@app.route('/api/categorias', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_categorias():
    user_id = session.get('user_id')
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        if request.method == 'POST':
            nome = (request.json or {}).get('nome')
            if not nome:
                return jsonify({'success': False, 'error': 'Nome da categoria é obrigatório'}), 400

            # ON CONFLICT (PostgreSQL) é melhor que SELECT + INSERT
            cursor.execute(
                "INSERT INTO categorias (nome, user_id) VALUES (%s, %s) ON CONFLICT (nome, user_id) DO NOTHING",
                (nome, user_id)
            )
            conn.commit()
            
            # rowcount dirá se algo foi inserido (1) ou se houve conflito (0)
            if cursor.rowcount == 0:
                 return jsonify({'success': False, 'error': 'Categoria já existe'}), 409 # Conflict
            
            return jsonify({'success': True})

        # GET
        cursor.execute('SELECT nome FROM categorias WHERE user_id = %s ORDER BY nome', (user_id,))
        categorias = [row['nome'] for row in cursor.fetchall()]
        return jsonify(categorias)
        
    except (psycopg2.Error, Exception) as e:
        conn.rollback()
        app.logger.error(f"Erro em /api/categorias: {e}")
        return jsonify({'success': False, 'error': 'Erro no servidor'}), 500
    finally:
        cursor.close()


@app.route('/api/contas/saldos', methods=['POST'])
@login_required
@csrf_protect
def api_atualizar_saldos():
    """Atualiza saldos manualmente (usado pelo modal antigo) - PostgreSQL"""
    dados = request.json
    alteracoes = dados.get('alteracoes', [])
    user_id = session.get('user_id')
    
    if not alteracoes:
         return jsonify({'success': False, 'error': 'Nenhuma alteração fornecida'}), 400

    conn = get_db()
    cursor = conn.cursor()
    try:
        for alteracao in alteracoes:
            conta_id = alteracao.get('id')
            novo_saldo = alteracao.get('saldo_atual')

            if conta_id is None or novo_saldo is None:
                raise ValueError("ID da conta ou novo saldo faltando")
            
            novo_saldo_float = float(novo_saldo)

            # Buscar saldo anterior para log (usando FOR UPDATE para travar a linha)
            cursor.execute(
                'SELECT saldo_atual FROM contas WHERE id = %s AND user_id = %s FOR UPDATE', 
                (conta_id, user_id)
            )
            res = cursor.fetchone()
            if not res:
                raise ValueError(f"Conta {conta_id} não encontrada ou não pertence ao usuário")
            
            saldo_anterior = float(res['saldo_atual'])

            # Atualizar saldo
            cursor.execute(
                'UPDATE contas SET saldo_atual = %s WHERE id = %s AND user_id = %s',
                (novo_saldo_float, conta_id, user_id)
            )

            # Registrar no histórico
            cursor.execute(
                '''
                INSERT INTO historico_saldos (conta_id, saldo_anterior, saldo_novo, motivo)
                VALUES (%s, %s, %s, %s)
                ''', 
                (conta_id, saldo_anterior, novo_saldo_float, 'Ajuste manual')
            )
        
        conn.commit()
        return jsonify({'success': True})
    except (psycopg2.Error, ValueError, Exception) as e:
        conn.rollback()
        app.logger.error(f"Erro em /api/contas/saldos: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        cursor.close()


@app.route('/api/change-password', methods=['POST'])
@login_required
@csrf_protect
def api_change_password():
    """Altera a senha do usuário logado (PostgreSQL)"""
    dados = request.json
    senha_atual = dados.get('senha_atual')
    nova_senha = dados.get('nova_senha')
    confirmar_senha = dados.get('confirmar_senha')
    
    if not all([senha_atual, nova_senha, confirmar_senha]):
        return jsonify({'success': False, 'error': 'Todos os campos são obrigatórios'}), 400
    if nova_senha != confirmar_senha:
        return jsonify({'success': False, 'error': 'Nova senha e confirmação não coincidem'}), 400
    if len(nova_senha) < 6:
        return jsonify({'success': False, 'error': 'Nova senha deve ter pelo menos 6 caracteres'}), 400
    
    user_id = session.get('user_id')
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # Verificar senha atual
        cursor.execute(
            'SELECT password_hash FROM usuarios WHERE username = %s AND ativo = TRUE', 
            (user_id,)
        )
        user = cursor.fetchone()
        
        if not user or not verify_password(senha_atual, user['password_hash']):
            return jsonify({'success': False, 'error': 'Senha atual incorreta'}), 401

        # Atualizar senha
        password_hash = hash_password(nova_senha)
        cursor.execute(
            '''
            UPDATE usuarios SET password_hash = %s, salt = ''
            WHERE username = %s
            ''', 
            (password_hash, user_id)
        )
        conn.commit()
        return jsonify({'success': True})
        
    except (psycopg2.Error, Exception) as e:
        conn.rollback()
        app.logger.error(f"Erro em /api/change-password: {e}")
        return jsonify({'success': False, 'error': 'Erro no servidor'}), 500
    finally:
        cursor.close()


@app.route('/api/usuarios', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_usuarios():
    """Gerenciamento de usuários (só admin) - PostgreSQL"""
    if session.get('user_id') != 'admin':
        return jsonify({'error': 'Acesso negado - apenas administradores'}), 403

    conn = get_db()
    cursor = conn.cursor()

    try:
        if request.method == 'POST':
            dados = request.json
            username = dados.get('username')
            senha = dados.get('senha')
            
            if not username or not senha:
                return jsonify({'success': False, 'error': 'Username e senha são obrigatórios'}), 400
            
            # ON CONFLICT é mais seguro
            password_hash = hash_password(senha)
            cursor.execute(
                "INSERT INTO usuarios (username, password_hash, salt) VALUES (%s, %s, %s) ON CONFLICT (username) DO NOTHING",
                (username, password_hash, '')
            )
            
            if cursor.rowcount == 0:
                 return jsonify({'success': False, 'error': 'Usuário já existe'}), 409
            
            # Criar dados padrão para o novo usuário
            criar_dados_padrao_usuario(username, conn)
            conn.commit()
            
            return jsonify({'success': True, 'message': 'Usuário criado com sucesso!'})

        # GET - listar usuários
        cursor.execute('SELECT id, username, email, ativo, criado_em, ultimo_login FROM usuarios ORDER BY username')
        # Converter DictRow para dict padrão para serialização JSON
        usuarios = [dict(row) for row in cursor.fetchall()]
        return jsonify(usuarios)
        
    except (psycopg2.Error, Exception) as e:
        conn.rollback()
        app.logger.error(f"Erro em /api/usuarios: {e}")
        return jsonify({'success': False, 'error': 'Erro no servidor'}), 500
    finally:
        cursor.close()


@app.route('/api/usuarios/<int:id>', methods=['DELETE'])
@login_required
@csrf_protect
def api_deletar_usuario(id):
    """Deleta um usuário (só admin) - PostgreSQL"""
    if session.get('user_id') != 'admin':
        return jsonify({'error': 'Acesso negado - apenas administradores'}), 403
    
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute('DELETE FROM usuarios WHERE id = %s AND username != %s', (id, 'admin')) # Proteger admin
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify({'success': False, 'error': 'Usuário não encontrado ou é o admin'}), 404
        return jsonify({'success': True})
    except (psycopg2.Error, Exception) as e:
        conn.rollback()
        return jsonify({'success': False, 'error': 'Erro no servidor'}), 500
    finally:
        cursor.close()


@app.route('/api/usuarios/<int:id>/toggle', methods=['POST'])
@login_required
@csrf_protect
def api_toggle_usuario(id):
    """Ativa/desativa um usuário (só admin) - PostgreSQL"""
    if session.get('user_id') != 'admin':
        return jsonify({'error': 'Acesso negado - apenas administradores'}), 403
    
    conn = get_db()
    cursor = conn.cursor()
    try:
        # 'NOT ativo' é booleano, funciona em PostgreSQL
        cursor.execute('UPDATE usuarios SET ativo = NOT ativo WHERE id = %s AND username != %s', (id, 'admin'))
        conn.commit()
        if cursor.rowcount == 0:
             return jsonify({'success': False, 'error': 'Usuário não encontrado ou é o admin'}), 404
        return jsonify({'success': True})
    except (psycopg2.Error, Exception) as e:
        conn.rollback()
        return jsonify({'success': False, 'error': 'Erro no servidor'}), 500
    finally:
        cursor.close()

# === ROTA PARA INICIALIZAR O DB (APENAS PRIMEIRO SETUP) ===
@app.route('/admin/init-db')
@login_required
def init_db_route():
    """Rota protegida para admin inicializar o DB no deploy."""
    if session.get('user_id') != 'admin':
         return jsonify({"error": "Acesso negado. Somente 'admin' pode inicializar o banco."}), 403
    try:
        init_db() # Chama a função que cria as tabelas
        return jsonify({"message": "Banco de dados inicializado com sucesso!"}), 200
    except Exception as e:
        app.logger.error(f"Erro ao tentar inicializar DB via rota: {e}")
        return jsonify({"error": f"Erro ao inicializar banco: {str(e)}"}), 500


# === INICIALIZAÇÃO DA APLICAÇÃO ===
if __name__ == '__main__':
    # NÃO chame init_db() aqui em produção
    # O ideal é rodar 'flask init-db' (se vc criar o comando) ou acessar /admin/init-db uma vez
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 8080)), debug=False)
    # Debug=False é crucial para produção
    # Usar a porta 8080 que o Cloud Run espera
```eof
