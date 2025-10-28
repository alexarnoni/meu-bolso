from flask import Flask, render_template, render_template_string, request, jsonify, session, redirect, url_for, g
import sqlite3
from datetime import datetime
import time
from urllib.parse import urlparse
import secrets

from core import settings
from db_core import get_db

# Importar blueprints
from routes.graficos import graficos_bp
from routes.transacoes import transacoes_bp, normalizar_categoria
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
from routes.planos import bp as planos_bp
from utils.security import csrf_protect, hash_password, login_required, verify_password

# CSRF exemptions for unauthenticated endpoints
ALLOW_NO_CSRF = {
    ("POST", "/login"),
    ("POST", "/register"),
    ("GET", "/api/csrf"),
    ("GET", "/healthz"),
}

def _skip_csrf(method, path):
    """Check if CSRF should be skipped for this method/path combination"""
    # exact match first
    if (method, path) in ALLOW_NO_CSRF:
        return True
    # optionally allow prefix-based GETs for static assets
    if method == "GET" and (path.startswith("/static/") or path == "/favicon.ico"):
        return True
    return False

app = Flask(__name__)

# CSP Nonce generation
@app.before_request
def _csp_nonce():
    if not hasattr(g, "csp_nonce"):
        g.csp_nonce = secrets.token_urlsafe(16)

# Ensure session cookies work over HTTP during local/dev usage
# Some environments set SESSION_COOKIE_SECURE=true via env; that breaks login over http.
@app.before_request
def _ensure_cookie_not_secure_on_http():
    try:
        # If the request is NOT HTTPS and the cookie is marked secure, disable it for this process
        if not request.is_secure and app.config.get('SESSION_COOKIE_SECURE'):
            app.config['SESSION_COOKIE_SECURE'] = False
    except Exception:
        # best-effort guard; never block the request
        pass

# Configurações de segurança
# Para implantações no Cloud Run o origin esperado é https://<app>.run.app, que deve
# ser incluído em ALLOWED_ORIGINS para alinhar CORS e CSP.
app.secret_key = settings.SECRET_KEY
app.config['SESSION_COOKIE_SECURE'] = settings.SESSION_COOKIE_SECURE

# Registrar blueprints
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
app.register_blueprint(planos_bp)
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Middleware de Segurança Global
@app.before_request
def security_middleware():
    """
    Middleware de segurança com honeypots inteligentes
    Permite acesso legítimo ao admin, mas bloqueia scanners/bots
    """
    
    # Lista de honeypots para detectar scanners/bots
    honeypot_paths = ['/admin', '/wp-admin', '/phpmyadmin', '/.env', '/api/admin', '/api/debug', '/api/test']
    
    # EXCEÇÃO: Permitir acesso legítimo ao nosso painel admin
    if request.path.startswith('/admin'):
        # Se está logado como admin, permitir acesso total
        if session.get('user_id') == 'admin':
            pass  # Acesso legítimo - continuar
        # Se não está logado, deixar o @admin_required redirecionar
        elif 'user_id' not in session:
            pass  # Blueprint cuida do redirecionamento
        # Se está logado mas NÃO é admin - TENTATIVA SUSPEITA
        else:
            # Registrar tentativa de acesso não autorizado
            print(f"🚨 ALERTA: Usuário '{session.get('user_id')}' tentou acessar {request.path} de {request.remote_addr}")
            return jsonify({'error': 'Acesso negado - apenas administradores'}), 403
    # Para outros honeypots, sempre bloquear
    elif any(honeypot in request.path for honeypot in honeypot_paths):
        # Registrar tentativa de scan/ataque
        print(f"🚨 HONEYPOT ATIVADO: {request.path} de IP {request.remote_addr}")
        return "Endpoint não encontrado", 404
    
    # Rotação de sessões (expira após 30 minutos de inatividade)
    if 'user_id' in session:
        if 'last_activity' not in session:
            session['last_activity'] = time.time()
        elif time.time() - session['last_activity'] > 1800:  # 30 minutos
            session.clear()
            return redirect(url_for('login'))
        else:
            session['last_activity'] = time.time()

# Headers de Segurança
def _build_csp_policy():
    """Build Content Security Policy with nonce and safe fallbacks for local dev"""
    # Filter ALLOWED_ORIGINS to remove empty strings and placeholders
    valid_origins = []
    for origin in settings.ALLOWED_ORIGINS:
        origin = (origin or '').strip()
        if origin and '<' not in origin and '>' not in origin:
            valid_origins.append(origin.rstrip('/'))
    
    # Add local dev fallbacks if no valid origins or in development
    local_dev_origins = []
    if not valid_origins or settings.FLASK_ENV != "production":
        local_dev_origins = [
            "http://127.0.0.1:5000",
            "http://localhost:5000"
        ]
    
    # Combine all allowed origins
    all_origins = valid_origins + local_dev_origins
    
    def _directive(name, base_sources):
        """Create CSP directive with allowed origins"""
        sources = base_sources.copy()
        if all_origins:
            sources.extend(all_origins)
        return f"{name} {' '.join(dict.fromkeys(sources))}"
    
    # Build script sources with nonce
    script_sources = ["'self'", f"'nonce-{g.csp_nonce}'"]
    if local_dev_origins:
        script_sources.extend(local_dev_origins)
    
    # Build CSP segments
    csp_segments = [
        _directive("default-src", ["'self'"]),
        f"script-src {' '.join(script_sources)}",
        _directive("style-src", ["'self'", "'unsafe-inline'"]),
        _directive("img-src", ["'self'", "data:"]),
        _directive("font-src", ["'self'", "data:"]),
        _directive("connect-src", ["'self'"]),
        _directive("base-uri", ["'self'"]),
        _directive("frame-ancestors", ["'self'"]),
    ]
    
    return '; '.join(csp_segments)

@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'

    # Apply dynamic CSP
    response.headers['Content-Security-Policy'] = _build_csp_policy()
    
    # Handle CORS for valid origins
    if settings.ALLOWED_ORIGINS:
        origin = request.headers.get('Origin')
        if origin and (origin in settings.ALLOWED_ORIGINS or '*' in settings.ALLOWED_ORIGINS):
            response.headers['Access-Control-Allow-Origin'] = origin if origin in settings.ALLOWED_ORIGINS else '*'
            vary_header = response.headers.get('Vary')
            response.headers['Vary'] = 'Origin' if not vary_header else f"{vary_header}, Origin"
            response.headers['Access-Control-Allow-Credentials'] = 'true'
            response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
            requested_headers = request.headers.get('Access-Control-Request-Headers', 'Authorization, Content-Type')
            response.headers['Access-Control-Allow-Headers'] = requested_headers
    return response


@app.route('/healthz', methods=['GET'])
def healthz():
    return jsonify({"status": "ok"}), 200

def criar_dados_padrao_usuario(username, conn=None):
    """Cria categorias e conta padrão para novo usuário"""
    
    def _criar(conn):
        cursor = conn.cursor()
        
        # Categorias padrão (já normalizadas)
        categorias_padrao = [
            'Pix',
            'Parcelamento', 
            'Servico',  # Sem acento
            'Variavel',  # Sem acento
            'Receita',
            'Imprevisto',
            'Alimentacao',  # Sem acento
            'Transporte',
            'Moradia',
            'Lazer',
            'Saude',  # Sem acento
            'Educacao'  # Sem acento
        ]
        
        for categoria in categorias_padrao:
            # Normalizar antes de inserir (garante consistência)
            categoria_norm = normalizar_categoria(categoria)
            cursor.execute('''
                INSERT OR IGNORE INTO categorias (nome, user_id) 
                VALUES (?, ?)
            ''', (categoria_norm, username))
        
        # Contas padrão (somente se o usuário ainda não tiver contas ativas)
        cursor.execute('SELECT COUNT(1) as qtd FROM contas WHERE user_id = ? AND ativo = 1', (username,))
        tem_contas = (cursor.fetchone()[0] or 0) > 0
        if not tem_contas:
            contas_padrao = [
                ('Santander', 0.0, '#EC0000'),
                ('Nubank', 0.0, '#8A05BE'),
                ('Mercado Pago', 0.0, '#00B1EA'),
                ('Inter', 0.0, '#FF8C00')
            ]
            for nome, saldo, cor in contas_padrao:
                # Evitar duplicidade por nome/usuário
                cursor.execute('SELECT 1 FROM contas WHERE user_id = ? AND nome = ? AND ativo = 1', (username, nome))
                existe = cursor.fetchone()
                if not existe:
                    cursor.execute('''
                        INSERT INTO contas (nome, saldo_atual, cor, user_id) 
                        VALUES (?, ?, ?, ?)
                    ''', (nome, saldo, cor, username))
    
    if conn:
        _criar(conn)
    else:
        with get_db() as conn:
            _criar(conn)

# Inicializar banco de dados
def init_db():
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Tabela de contas bancárias
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS contas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                saldo_atual REAL NOT NULL DEFAULT 0.0,
                cor TEXT NOT NULL DEFAULT '#3B82F6',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                user_id TEXT NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username),
                UNIQUE(nome, user_id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS metas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                nome TEXT NOT NULL,
                valor_alvo REAL NOT NULL,
                valor_atual REAL DEFAULT 0.0,
                data_limite DATE NOT NULL,
                categoria TEXT DEFAULT 'geral',
                descricao TEXT,
                ativa BOOLEAN DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS orcamentos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                categoria TEXT NOT NULL,
                limite_mensal REAL NOT NULL,
                mes INTEGER NOT NULL,
                ano INTEGER NOT NULL,
                ativo BOOLEAN DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transferencias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                conta_origem INTEGER NOT NULL,
                conta_destino INTEGER NOT NULL,
                valor REAL NOT NULL,
                descricao TEXT,
                data_transferencia DATE NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username),
                FOREIGN KEY (conta_origem) REFERENCES contas (id),
                FOREIGN KEY (conta_destino) REFERENCES contas (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS temas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                nome TEXT NOT NULL,
                cores TEXT NOT NULL,
                ativo BOOLEAN DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username)
            )
        ''')
        
        # IMPORTANTE: Não criar mais categorias/contas padrão aqui!
        # Elas serão criadas quando o usuário se registrar
        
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
                nome TEXT NOT NULL,
                user_id TEXT NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username)
            )
        ''')
        
        
        # Tabela de transações (versão simplificada)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transacoes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL, -- SEGREGAÇÃO POR USUÁRIO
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
                -- Campos para parcelamentos
                is_parcelamento BOOLEAN NOT NULL DEFAULT 0,
                parcela_atual INTEGER DEFAULT 1,
                total_parcelas INTEGER DEFAULT 1,
                parcela_id TEXT, -- ID único para agrupar parcelas
                valor_original REAL, -- Valor total original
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
                email TEXT,
                password_hash TEXT NOT NULL,
                salt TEXT DEFAULT '',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ultimo_login TIMESTAMP
            )
        ''')

        # Garantir colunas de planos (retrocompatibilidade se DB já existir)
        try:
            cursor.execute("PRAGMA table_info(usuarios)")
            cols = [row['name'] if isinstance(row, sqlite3.Row) or hasattr(row, 'keys') else row[1] for row in cursor.fetchall()]
            if 'plan' not in cols:
                cursor.execute("ALTER TABLE usuarios ADD COLUMN plan TEXT DEFAULT 'free'")
            if 'plan_expires_at' not in cols:
                cursor.execute("ALTER TABLE usuarios ADD COLUMN plan_expires_at TIMESTAMP")
        except Exception:
            # Evita quebrar init em ambientes onde permissões ou migradores externos controlam o schema
            pass
        
        # Criar usuário admin se não existir
        cursor.execute('SELECT COUNT(*) FROM usuarios')
        if cursor.fetchone()[0] == 0:
            from utils.security import hash_password
            password_hash = hash_password('admin123')
            cursor.execute('''
                INSERT INTO usuarios (username, password_hash, salt) 
                VALUES (?, ?, ?)
            ''', ('admin', password_hash, ''))
            
            # Criar dados padrão para o admin
            criar_dados_padrao_usuario('admin', conn)
        
        # Índices para melhor performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_mes_ano ON transacoes(mes, ano)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_tipo ON transacoes(tipo)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_pago ON transacoes(pago)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_categoria ON transacoes(categoria)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_conta_id ON transacoes(conta_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_historico_conta ON historico_saldos(conta_id)')

# Inicializar banco ao iniciar a aplicação
init_db()

# Funções de autenticação
# Função verify_password foi movida para utils/security.py e está sendo importada no topo do arquivo

def update_last_login(username):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ultimo_login = CURRENT_TIMESTAMP WHERE username = ?', (username,))

def calcular_resumo(mes=None, ano=None, user_id=None):
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Buscar saldo inicial
        cursor.execute('SELECT valor FROM config WHERE chave = ?', ('saldo_inicial',))
        saldo_inicial = cursor.fetchone()['valor']
        
        # Query base com filtro por usuário
        query = '''
            SELECT tipo, SUM(valor) as total 
            FROM transacoes 
            WHERE user_id = ?
        '''
        params = [user_id]
        
        # Filtrar por mês/ano se especificado
        if mes and ano:
            query += ' AND mes = ? AND ano = ?'
            params.extend([mes, ano])
        
        query += ' GROUP BY tipo'
        
        cursor.execute(query, params)
        resultados = {row['tipo']: row['total'] for row in cursor.fetchall()}
        
        receitas = resultados.get('receita', 0.0)
        despesas = resultados.get('despesa', 0.0)
        
        # Buscar saldos por conta do usuário
        cursor.execute('SELECT id, nome, saldo_atual, cor FROM contas WHERE ativo = 1 AND user_id = ? ORDER BY nome', (user_id,))
        contas = [dict(row) for row in cursor.fetchall()]
        
        # Calcular saldo total (soma de todas as contas)
        saldo_total = sum(conta['saldo_atual'] for conta in contas)
        
        return {
            'receitas': receitas,
            'despesas': despesas,
            'saldo': saldo_total,
            'economia': receitas - despesas,
            'contas': contas
        }

LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Meu Bolso - Login</title>
    <link rel="stylesheet" href="/static/css/output.css">
    <!-- Tailwind CSS local -->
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

        <!-- Tabs -->
        <div class="flex mb-6 bg-gray-100 rounded-lg p-1">
            <button onclick="showTab('login')" id="loginTab" class="tab-button flex-1 py-2 px-4 rounded-md text-sm font-medium text-gray-600 active">
                🔐 Entrar
            </button>
            <button onclick="showTab('register')" id="registerTab" class="tab-button flex-1 py-2 px-4 rounded-md text-sm font-medium text-gray-600">
                ➕ Criar Conta
            </button>
        </div>
        
        <!-- Login Form -->
        <div id="loginContent" class="tab-content active">
        <form method="POST" class="space-y-6">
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
        
        <!-- Register Form -->
        <div id="registerContent" class="tab-content">
            <form method="POST" class="space-y-6">
                <input type="hidden" name="action" value="register">
                <div>
                    <label class="block text-sm font-medium text-gray-700 mb-2">Nome de Usuário</label>
                    <input type="text" name="new_username" required 
                           class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                           placeholder="Escolha um nome de usuário">
        </div>
        
        <div>
            <label class="block text-sm font-medium text-gray-700 mb-2">Email</label>
            <input type="email" name="new_email" required 
                   class="w-full px-4 py-3 border-2 border-gray-300 rounded-lg focus:border-blue-500 focus:outline-none transition-colors"
                   placeholder="seu@email.com">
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
        
        
        <div class="mt-6 text-center">
            <p class="text-xs text-gray-500">
                🔒 Conexão segura com criptografia
            </p>
        </div>
        
        <!-- Rodapé discreto -->
        <div class="mt-6 pt-4 border-t border-gray-200 text-center">
            <p class="text-xs text-gray-500">
                © 2025 <strong class="text-gray-700">Meu Bolso</strong> - Desenvolvido por <strong class="text-blue-600">Alexandre Arnoni</strong>
            </p>
    </div>
    </div>
    
    <script nonce="{{ csp_nonce }}">
        function showTab(tabName) {
            // Esconder todos os conteúdos
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            
            // Remover active de todos os botões
            document.querySelectorAll('.tab-button').forEach(button => {
                button.classList.remove('active');
            });
            
            // Mostrar conteúdo selecionado
            document.getElementById(tabName + 'Content').classList.add('active');
            document.getElementById(tabName + 'Tab').classList.add('active');
        }
    </script>
</body>
</html>
'''


# HTML_TEMPLATE removed - now using templates/index.html


@app.route('/')
def landing():
    """Landing page pública"""
    # Se já estiver logado, redireciona para o app
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template("landing.html", csp_nonce=getattr(g, "csp_nonce", None))

@app.route('/app')
@login_required
def dashboard():
    """Dashboard principal (antigo index)"""
    return render_template("index.html", csp_nonce=getattr(g, "csp_nonce", None))

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    status = 200

    if request.method == 'POST':
        action = (request.args.get('action') or request.form.get('action') or 'login').lower()

        if action == 'register':
            username = (request.form.get('new_username') or '').strip()
            email = (request.form.get('new_email') or '').strip()
            password = request.form.get('new_password')
            confirm_password = request.form.get('confirm_password')

            if not username or not password or not confirm_password:
                error = 'Preencha todos os campos do cadastro.'
                status = 400
            elif password != confirm_password:
                error = 'As senhas informadas não conferem.'
                status = 400
            elif len(password) < 6:
                error = 'A senha deve conter pelo menos 6 caracteres.'
                status = 400
            elif not email or '@' not in email:
                error = 'Informe um email válido.'
                status = 400
            else:
                try:
                    with get_db() as conn:
                        cursor = conn.cursor()
                        cursor.execute('SELECT 1 FROM usuarios WHERE username = ?', (username,))
                        if cursor.fetchone():
                            error = 'Usuário já existe.'
                            status = 400
                        else:
                            password_hash = hash_password(password)
                            cursor.execute(
                                '''
                                INSERT INTO usuarios (username, email, password_hash, salt)
                                VALUES (?, ?, ?, ?)
                                ''',
                                (username, email, password_hash, '')
                            )
                            criar_dados_padrao_usuario(username, conn)
                except sqlite3.Error:
                    error = 'Não foi possível criar o usuário.'
                    status = 400

                if not error:
                    session['user_id'] = username
                    session['csrf_token'] = secrets.token_urlsafe(32)
                    update_last_login(username)
                    return redirect(url_for('dashboard'))
        else:
            username = (request.form.get('username') or '').strip()
            password = request.form.get('password')

            if not username or not password:
                error = 'Informe usuário e senha.'
                status = 400
            else:
                try:
                    with get_db() as conn:
                        cursor = conn.cursor()
                        cursor.execute(
                            'SELECT username, password_hash FROM usuarios WHERE username = ? AND ativo = 1',
                            (username,)
                        )
                        user = cursor.fetchone()
                except sqlite3.Error:
                    user = None
                    error = 'Erro ao validar credenciais.'
                    status = 400
                else:
                    if user and verify_password(password, user['password_hash']):
                        session['user_id'] = username
                        session['csrf_token'] = secrets.token_urlsafe(32)
                        update_last_login(username)
                        return redirect(url_for('dashboard'))
                    else:
                        error = 'Usuário ou senha inválidos.'
                        status = 401

    else:
        # Generate CSRF token for GET requests if not already present
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)

    response = render_template_string(
        LOGIN_TEMPLATE,
        error=error,
        csp_nonce=getattr(g, "csp_nonce", None)
    )
    return (response, status) if status != 200 else response

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Página de registro de novos usuários"""
    error = None
    selected_plan = request.args.get('plan', 'free')
    
    if request.method == 'POST':
        username = (request.form.get('new_username') or '').strip()
        email = (request.form.get('new_email') or '').strip()
        password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        selected_plan = request.form.get('selected_plan', 'free')
        
        # Validações
        if not username or not password or not confirm_password:
            error = 'Preencha todos os campos obrigatórios.'
        elif password != confirm_password:
            error = 'As senhas não conferem.'
        elif len(password) < 6:
            error = 'A senha deve ter no mínimo 6 caracteres.'
        elif not email or '@' not in email:
            error = 'Email inválido.'
        else:
            try:
                with get_db() as conn:
                    cursor = conn.cursor()
                    
                    # Verificar se usuário já existe
                    cursor.execute('SELECT 1 FROM usuarios WHERE username = ?', (username,))
                    if cursor.fetchone():
                        error = 'Nome de usuário já existe.'
                    else:
                        # Criar usuário
                        password_hash = hash_password(password)
                        
                        # Se escolheu plano PRO, dar 7 dias de trial
                        plan_expires_at = None
                        if selected_plan == 'pro':
                            from datetime import timedelta
                            plan_expires_at = (datetime.now() + timedelta(days=7)).isoformat()
                        
                        cursor.execute('''
                            INSERT INTO usuarios (username, email, password_hash, salt, plan, plan_expires_at)
                            VALUES (?, ?, ?, ?, ?, ?)
                        ''', (username, email, password_hash, '', selected_plan, plan_expires_at))
                        
                        # Criar dados padrão
                        criar_dados_padrao_usuario(username, conn)
                        
                        # Login automático
                        session['user_id'] = username
                        session['username'] = username
                        session['csrf_token'] = secrets.token_urlsafe(32)
                        update_last_login(username)
                        
                        return redirect(url_for('dashboard'))
                        
            except sqlite3.Error as e:
                error = f'Erro ao criar usuário: {str(e)}'
    
    return render_template('register.html', error=error, selected_plan=selected_plan)

@app.route('/logout', methods=['POST'])
@login_required
@csrf_protect
def logout():
    session.pop('user_id', None)
    session.pop('csrf_token', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard_index():
    return render_template("index.html", csp_nonce=getattr(g, "csp_nonce", None))

@app.route('/api/user-info')
@login_required
def api_user_info():
    user_id = session.get('user_id')
    return jsonify({'username': user_id})


@app.route('/api/csrf', methods=['GET'])
def api_csrf_token():
    token = session.get('csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['csrf_token'] = token
    return jsonify({'csrf_token': token})




@app.route('/api/categorias', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_categorias():
    user_id = session.get('user_id')

    if request.method == 'POST':
        nome = (request.json or {}).get('nome')

        if not nome:
            return jsonify({'success': False, 'error': 'Nome da categoria é obrigatório'}), 400

        try:
            with get_db() as conn:
                cursor = conn.cursor()
                # Verificar se já existe para este usuário
                cursor.execute('SELECT id FROM categorias WHERE nome = ? AND user_id = ?', (nome, user_id))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Categoria já existe'}), 400
                
                cursor.execute('INSERT INTO categorias (nome, user_id) VALUES (?, ?)', (nome, user_id))
            return jsonify({'success': True})
        except sqlite3.IntegrityError:
            return jsonify({'success': False, 'error': 'Categoria já existe'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT nome FROM categorias WHERE user_id = ? ORDER BY nome', (user_id,))
        categorias = [row['nome'] for row in cursor.fetchall()]
        print(f"Categorias encontradas: {categorias}")  # Debug
    
    return jsonify(categorias)


@app.route('/api/contas/saldos', methods=['POST'])
@login_required
@csrf_protect
def api_atualizar_saldos():
    dados = request.get_json(silent=True) or {}
    alteracoes = dados.get('alteracoes', [])
    user_id = session.get('user_id')

    with get_db() as conn:
        cursor = conn.cursor()

        for alteracao in alteracoes:
            # Buscar saldo anterior
            cursor.execute('SELECT saldo_atual FROM contas WHERE id = ? AND user_id = ?', (alteracao['id'], user_id))
            saldo_anterior = cursor.fetchone()['saldo_atual']

            # Atualizar saldo
            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ? AND user_id = ?',
                         (alteracao['saldo_atual'], alteracao['id'], user_id))

            # Registrar no histórico
            cursor.execute('''
                INSERT INTO historico_saldos (conta_id, saldo_anterior, saldo_novo, motivo)
                VALUES (?, ?, ?, ?)
            ''', (alteracao['id'], saldo_anterior, alteracao['saldo_atual'], 'Ajuste manual'))
    
    return jsonify({'success': True})

@app.route('/api/change-password', methods=['POST'])
@login_required
@csrf_protect
def api_change_password():
    dados = request.get_json(silent=True) or {}
    senha_atual = dados.get('senha_atual')
    nova_senha = dados.get('nova_senha')
    confirmar_senha = dados.get('confirmar_senha')
    
    if not senha_atual or not nova_senha or not confirmar_senha:
        return jsonify({'success': False, 'error': 'Todos os campos são obrigatórios'}), 400
    
    if nova_senha != confirmar_senha:
        return jsonify({'success': False, 'error': 'Nova senha e confirmação não coincidem'}), 400
    
    if len(nova_senha) < 6:
        return jsonify({'success': False, 'error': 'Nova senha deve ter pelo menos 6 caracteres'}), 400
    
    user_id = session.get('user_id')
    
    # Verificar senha atual
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT password_hash FROM usuarios WHERE username = ? AND ativo = 1', (user_id,))
        user = cursor.fetchone()
        
        if not user or not verify_password(senha_atual, user['password_hash']):
            return jsonify({'success': False, 'error': 'Senha atual incorreta'}), 401
    
    # Atualizar senha com hash correto
    with get_db() as conn:
        cursor = conn.cursor()
        password_hash = hash_password(nova_senha)
        cursor.execute('''
            UPDATE usuarios 
            SET password_hash = ?, salt = ''
            WHERE username = ?
        ''', (password_hash, user_id))
    
    return jsonify({'success': True})

@app.route('/api/usuarios', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_usuarios():
    if session.get('user_id') != 'admin':
        return jsonify({'error': 'Acesso negado - apenas administradores'}), 403

    if request.method == 'POST':
        dados = request.get_json(silent=True) or {}
        username = dados.get('username')
        senha = dados.get('senha')
        
        if not username or not senha:
            return jsonify({'success': False, 'error': 'Username e senha são obrigatórios'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se usuário já existe
                cursor.execute('SELECT id FROM usuarios WHERE username = ?', (username,))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Usuário já existe'}), 400
                
                # Criar novo usuário
                password_hash = hash_password(senha)
                cursor.execute('''
                    INSERT INTO usuarios (username, password_hash, salt)
                    VALUES (?, ?, ?)
                ''', (username, password_hash, ''))
                
            return jsonify({'success': True, 'message': 'Usuário criado com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao criar usuário'}), 500
    
    # GET - listar usuários
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, ativo, criado_em FROM usuarios ORDER BY username')
        usuarios = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(usuarios)

@app.route('/api/usuarios/<int:id>', methods=['DELETE'])
@login_required
@csrf_protect
def api_deletar_usuario(id):
    if session.get('user_id') != 'admin':
        return jsonify({'error': 'Acesso negado - apenas administradores'}), 403

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM usuarios WHERE id = ?', (id,))

    return jsonify({'success': True})

@app.route('/api/usuarios/<int:id>/toggle', methods=['POST'])
@login_required
@csrf_protect
def api_toggle_usuario(id):
    if session.get('user_id') != 'admin':
        return jsonify({'error': 'Acesso negado - apenas administradores'}), 403

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ativo = NOT ativo WHERE id = ?', (id,))

    return jsonify({'success': True})

# API de contas movida para routes/contas.py


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
