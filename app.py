from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
import sqlite3
from datetime import datetime
import time
from urllib.parse import urlparse

from core.settings import ALLOWED_ORIGINS, SECRET_KEY, SESSION_COOKIE_SECURE
from db_core import get_db

# Importar blueprints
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
from utils.security import csrf_protect, hash_password, login_required, verify_password

app = Flask(__name__)

# Configurações de segurança
# Para implantações no Cloud Run o origin esperado é https://<app>.run.app, que deve
# ser incluído em ALLOWED_ORIGINS para alinhar CORS e CSP.
app.secret_key = SECRET_KEY
app.config['SESSION_COOKIE_SECURE'] = SESSION_COOKIE_SECURE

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
@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'

    allowed_cloud_run_sources = []
    # Cloud Run domains listed em ALLOWED_ORIGINS são adicionados à CSP para permitir o host *.run.app.
    for origin in ALLOWED_ORIGINS:
        normalized_origin = (origin or '').strip().rstrip('/')
        if not normalized_origin:
            continue
        hostname = urlparse(normalized_origin).hostname or ''
        if hostname.endswith('.run.app'):
            allowed_cloud_run_sources.append(normalized_origin)

    def _directive(name, sources):
        if allowed_cloud_run_sources:
            combined_sources = sources + allowed_cloud_run_sources
        else:
            combined_sources = sources
        return f"{name} {' '.join(dict.fromkeys(combined_sources))}"

    csp_segments = [
        _directive("default-src", ["'self'"]),
        _directive("script-src", ["'self'", "'unsafe-inline'", "https://cdn.jsdelivr.net", "https://cdn.tailwindcss.com"]),
        _directive("style-src", ["'self'", "'unsafe-inline'", "https://cdn.tailwindcss.com"]),
        _directive("img-src", ["'self'", "data:"]),
        _directive("font-src", ["'self'", "https://fonts.gstatic.com"]),
        _directive("connect-src", ["'self'", "https://cdn.jsdelivr.net"]),
    ]
    response.headers['Content-Security-Policy'] = '; '.join(csp_segments)
    if ALLOWED_ORIGINS:
        origin = request.headers.get('Origin')
        if origin and (origin in ALLOWED_ORIGINS or '*' in ALLOWED_ORIGINS):
            response.headers['Access-Control-Allow-Origin'] = origin if origin in ALLOWED_ORIGINS else '*'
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
        
        # Categorias padrão
        categorias_padrao = [
            'PIX',
            'Parcelamento', 
            'Serviço',
            'Variável',
            'Receita',
            'Imprevisto',
            'Alimentação',
            'Transporte',
            'Moradia',
            'Lazer',
            'Saúde',
            'Educação'
        ]
        
        for categoria in categorias_padrao:
            cursor.execute('''
                INSERT OR IGNORE INTO categorias (nome, user_id) 
                VALUES (?, ?)
            ''', (categoria, username))
        
        # Contas padrão
        contas_padrao = [
            ('Santander', 0.0, '#EC0000'),
            ('Nubank', 0.0, '#8A05BE'),
            ('Mercado Pago', 0.0, '#00B1EA'),
            ('Inter', 0.0, '#FF8C00')
        ]
        
        for nome, saldo, cor in contas_padrao:
            cursor.execute('''
                INSERT OR IGNORE INTO contas (nome, saldo_atual, cor, user_id) 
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
    
    <script>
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

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Controle de Finanças</title>
    <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>💰</text></svg>">
    <link rel="stylesheet" href="/static/css/output.css">
    <!-- Tailwind CSS local -->
    <script>
        // Suprimir aviso do Tailwind CSS
        console.clear = function() {};
    </script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        .fade-in { animation: fadeIn 0.3s; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
        
        /* Animações para o rodapé */
        .footer-item { 
            animation: slideInUp 0.6s ease-out; 
            animation-fill-mode: both;
        }
        .footer-item:nth-child(1) { animation-delay: 0.1s; }
        .footer-item:nth-child(2) { animation-delay: 0.2s; }
        .footer-item:nth-child(3) { animation-delay: 0.3s; }
        .footer-item:nth-child(4) { animation-delay: 0.4s; }
        
        @keyframes slideInUp {
            from { 
                opacity: 0; 
                transform: translateY(30px); 
            }
            to { 
                opacity: 1; 
                transform: translateY(0); 
            }
        }
        
        .badge-hover {
            transition: all 0.3s ease;
        }
        .badge-hover:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
        }
        
        /* Animações para transição do modo noturno */
        * {
            transition: background-color 0.5s ease, color 0.5s ease, border-color 0.5s ease, box-shadow 0.5s ease;
        }
        
        .dark-mode-transition {
            transition: all 0.6s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .mode-toggle-animation {
            transition: transform 0.3s ease, background-color 0.3s ease;
        }
        
        .mode-toggle-animation:hover {
            transform: scale(1.05);
        }
        
        .mode-toggle-animation:active {
            transform: scale(0.95);
        }
        
        /* Animação de fade para elementos que mudam */
        .fade-transition {
            transition: opacity 0.4s ease, transform 0.4s ease;
        }
        
        /* Efeito de "ondulação" para o botão de modo noturno */
        .ripple-effect {
            position: relative;
            overflow: hidden;
        }
        
        .ripple-effect::before {
            content: '';
            position: absolute;
            top: 50%;
            left: 50%;
            width: 0;
            height: 0;
            border-radius: 50%;
            background: rgba(255, 255, 255, 0.3);
            transform: translate(-50%, -50%);
            transition: width 0.6s, height 0.6s;
        }
        
        .ripple-effect:active::before {
            width: 300px;
            height: 300px;
        }
        
        /* Animação de pulsação para indicadores */
        .pulse-animation {
            animation: pulse 2s infinite;
        }
        
        @keyframes pulse {
            0%, 100% {
                opacity: 1;
                transform: scale(1);
            }
            50% {
                opacity: 0.7;
                transform: scale(1.1);
            }
        }
        
        /* Animação de "fade in" para elementos que aparecem */
        .fade-in-slow {
            animation: fadeInSlow 0.8s ease-out;
        }
        
        @keyframes fadeInSlow {
            from {
                opacity: 0;
                transform: translateY(20px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }
        
        /* Modo Noturno - Versão Suave */
        .dark-mode {
            background: linear-gradient(to bottom right, #2d3748, #4a5568) !important;
            color: #f7fafc !important;
        }
        
        /* Animações específicas para elementos do modo noturno */
        .dark-mode .bg-white {
            background-color: #2d3748 !important;
            border-color: #4a5568 !important;
            transition: all 0.6s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .dark-mode .text-slate-800 {
            color: #f7fafc !important;
            transition: color 0.6s ease;
        }
        
        .dark-mode .text-slate-600 {
            color: #cbd5e0 !important;
            transition: color 0.6s ease;
        }
        
        .dark-mode .text-slate-700 {
            color: #e2e8f0 !important;
            transition: color 0.6s ease;
        }
        
        .dark-mode .border-slate-300 {
            border-color: #718096 !important;
            transition: border-color 0.6s ease;
        }
        
        .dark-mode .bg-slate-50 {
            background-color: #4a5568 !important;
            transition: background-color 0.6s ease;
        }
        
        .dark-mode .bg-white {
            background-color: #2d3748 !important;
            border-color: #4a5568 !important;
        }
        
        .dark-mode .text-slate-800 {
            color: #f7fafc !important;
        }
        
        .dark-mode .text-slate-600 {
            color: #cbd5e0 !important;
        }
        
        .dark-mode .text-slate-700 {
            color: #e2e8f0 !important;
        }
        
        .dark-mode .border-slate-300 {
            border-color: #718096 !important;
        }
        
        .dark-mode .bg-slate-50 {
            background-color: #4a5568 !important;
        }
        
        .dark-mode .bg-green-50 {
            background-color: #064e3b !important;
            border-color: #065f46 !important;
        }
        
        .dark-mode .bg-red-50 {
            background-color: #7f1d1d !important;
            border-color: #991b1b !important;
        }
        
        .dark-mode .bg-blue-50 {
            background-color: #1e3a8a !important;
            border-color: #1e40af !important;
        }
        
        .dark-mode .bg-purple-50 {
            background-color: #581c87 !important;
            border-color: #6b21a8 !important;
        }
        
        .dark-mode .bg-amber-50 {
            background-color: #78350f !important;
            border-color: #92400e !important;
        }
        
        /* Melhorar contraste dos botões */
        .dark-mode button {
            color: #f7fafc !important;
        }
        
        .dark-mode input {
            background-color: #4a5568 !important;
            border-color: #718096 !important;
            color: #f7fafc !important;
        }
        
        .dark-mode input::placeholder {
            color: #a0aec0 !important;
        }
        
        .dark-mode select {
            background-color: #4a5568 !important;
            border-color: #718096 !important;
            color: #f7fafc !important;
        }
        
        /* Melhorar contraste dos cards - Versão com melhor legibilidade */
        .dark-mode .bg-green-50 {
            background-color: #1a365d !important;
            border-color: #2c5282 !important;
        }
        
        .dark-mode .bg-red-50 {
            background-color: #742a2a !important;
            border-color: #9b2c2c !important;
        }
        
        /* Forçar texto branco nos cards para melhor contraste */
        .dark-mode .text-green-700 {
            color: #ffffff !important;
        }
        
        .dark-mode .text-red-700 {
            color: #ffffff !important;
        }
        
        .dark-mode .text-blue-700 {
            color: #ffffff !important;
        }
        
        .dark-mode .text-purple-700 {
            color: #ffffff !important;
        }
        
        .dark-mode .text-amber-700 {
            color: #ffffff !important;
        }
        
        /* Melhorar contraste dos títulos dos cards */
        .dark-mode .text-green-600 {
            color: #a7f3d0 !important;
        }
        
        .dark-mode .text-red-600 {
            color: #fca5a5 !important;
        }
        
        .dark-mode .text-blue-600 {
            color: #93c5fd !important;
        }
        
        .dark-mode .text-purple-600 {
            color: #c4b5fd !important;
        }
        
        .dark-mode .text-amber-600 {
            color: #fcd34d !important;
        }
        
        /* Melhorar contraste dos badges */
        .dark-mode .bg-slate-200 {
            background-color: #4a5568 !important;
            color: #f7fafc !important;
        }
        
        .dark-mode .bg-blue-200 {
            background-color: #2c5282 !important;
            color: #f7fafc !important;
        }
        
        /* Sistema de Abas */
        .tabs-container {
            background: white;
            border-radius: 12px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
            margin-bottom: 2rem;
            overflow: hidden;
        }

        .tabs-header {
            display: flex;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            padding: 0;
            overflow-x: auto;
        }

        .tab-button {
            flex: 1;
            padding: 1.25rem 2rem;
            background: transparent;
            border: none;
            color: rgba(255, 255, 255, 0.7);
            font-weight: 600;
            font-size: 1rem;
            cursor: pointer;
            transition: all 0.3s ease;
            border-bottom: 3px solid transparent;
            white-space: nowrap;
            min-width: fit-content;
        }

        .tab-button:hover {
            background: rgba(255, 255, 255, 0.1);
            color: white;
        }

        .tab-button.active {
            background: rgba(255, 255, 255, 0.15);
            color: white;
            border-bottom-color: white;
        }

        .tab-content {
            display: none;
            animation: fadeIn 0.3s ease;
        }

        .tab-content.active {
            display: block;
        }

        /* Modo escuro para abas */
        .dark-mode .tabs-container {
            background: #2d3748 !important;
            border-color: #4a5568 !important;
        }

        /* Responsivo */
        @media (max-width: 768px) {
            .tabs-header {
                flex-wrap: nowrap;
                overflow-x: auto;
            }
            
            .tab-button {
                font-size: 0.875rem;
                padding: 1rem 1.5rem;
            }
        }
    </style>
</head>
<body class="bg-gradient-to-br from-slate-50 to-slate-100 min-h-screen">
    <div class="container mx-auto p-4 md:p-8 max-w-7xl">
        <!-- Header -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
            <div class="flex items-center justify-between mb-4">
                <h1 class="text-3xl font-bold text-slate-800">💰 Controle de Finanças</h1>
                <div class="flex items-center gap-4">
                    <div class="text-sm text-slate-600 bg-blue-50 px-4 py-2 rounded-lg">
                        <span class="font-semibold">👤 <span id="usernameDisplay">Usuário</span></span>
                    </div>
                    <button onclick="toggleDarkMode()" id="darkModeToggle" class="px-4 py-2 bg-slate-600 text-white rounded-lg hover:bg-slate-700 mode-toggle-animation ripple-effect text-sm">
                        🌙 Modo Noturno
                    </button>
                    <a href="/perfil" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm">
                        ⚙️ Meu Perfil
                    </a>
                    <!-- BOTÃO ADMIN - só aparece para admin -->
                    <a href="/admin" id="btnAdmin" class="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors text-sm hidden">
                        🔐 Painel Admin
                    </a>
                    <button onclick="logout()" class="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors text-sm">
                        🚪 Sair
                    </button>
                </div>
            </div>
        </div>

        <!-- Sistema de Abas -->
        <div class="tabs-container">
            <!-- Header das Abas -->
            <div class="tabs-header">
                <button class="tab-button active" onclick="switchTab('resumo')" id="tab-resumo">
                    💵 Resumo
                </button>
                <button class="tab-button" onclick="switchTab('contas')" id="tab-contas">
                    💳 Contas & Transações
                </button>
                <button class="tab-button" onclick="switchTab('investimentos')" id="tab-investimentos">
                    📈 Investimentos
                </button>
                <button class="tab-button" onclick="switchTab('relatorios')" id="tab-relatorios">
                    📊 Relatórios
                </button>
            </div>

            <!-- Conteúdo das Abas -->
            <div class="p-6">
                <!-- ABA 1: RESUMO -->
                <div id="content-resumo" class="tab-content active">
                    <h2 class="text-2xl font-bold text-slate-800 mb-6">📊 Visão Geral</h2>
                    
                    <!-- Cards de Resumo -->
                    <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                        <div class="bg-green-50 p-4 rounded-lg border-2 border-green-200">
                            <p class="text-sm text-green-600 font-medium mb-1">💵 Receitas</p>
                            <p id="resumo-totalReceitas" class="text-2xl font-bold text-green-700">R$ 0,00</p>
                        </div>
                        <div class="bg-red-50 p-4 rounded-lg border-2 border-red-200">
                            <p class="text-sm text-red-600 font-medium mb-1">💸 Despesas</p>
                            <p id="resumo-totalDespesas" class="text-2xl font-bold text-red-700">R$ 0,00</p>
                        </div>
                        <div class="bg-blue-50 p-4 rounded-lg border-2 border-blue-200">
                            <p class="text-sm text-blue-600 font-medium mb-1">📊 Economia</p>
                            <p id="resumo-totalEconomia" class="text-2xl font-bold text-blue-700">R$ 0,00</p>
                        </div>
                        <div class="bg-purple-50 p-4 rounded-lg border-2 border-purple-200">
                            <p class="text-sm text-purple-600 font-medium mb-1">💰 Saldo Total</p>
                            <p id="resumo-saldoAtual" class="text-2xl font-bold text-purple-700">R$ 0,00</p>
                        </div>
                    </div>

                    <!-- Dashboard de Contas (Resumido) -->
                    <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
                        <div class="flex items-center justify-between mb-4">
                            <h3 class="text-lg font-bold text-slate-800">🏦 Minhas Contas</h3>
                            <a href="#" onclick="switchTab('contas'); return false;" class="text-blue-600 hover:text-blue-700 text-sm font-medium">
                                Ver todas →
                            </a>
                        </div>
                        <div id="resumo-dashboardContas" class="grid grid-cols-2 md:grid-cols-4 gap-4">
                            <!-- Será preenchido via JS -->
                        </div>
                    </div>

                    <!-- Últimas Transações -->
                    <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
                        <div class="flex items-center justify-between mb-4">
                            <h3 class="text-lg font-bold text-slate-800">📋 Últimas Transações</h3>
                            <a href="#" onclick="switchTab('contas'); return false;" class="text-blue-600 hover:text-blue-700 text-sm font-medium">
                                Ver todas →
                            </a>
                        </div>
                        <div id="resumo-ultimasTransacoes" class="space-y-2">
                            <!-- Será preenchido via JS -->
                        </div>
                    </div>

                    <!-- Gráfico Pizza -->
                    <div class="bg-white rounded-lg shadow-lg p-6">
                        <h3 class="text-lg font-semibold text-slate-800 mb-4">📊 Gastos por Categoria</h3>
                        <div class="relative h-64">
                            <canvas id="resumo-chartCategorias"></canvas>
                        </div>
                    </div>
                </div>

                <!-- ABA 2: CONTAS & TRANSAÇÕES -->
                <div id="content-contas" class="tab-content">
                    <!-- Filtro de mês -->
                    <div class="flex flex-wrap gap-4 mb-4">
                <select id="mesSelect" class="px-4 py-2 border-2 border-slate-300 rounded-lg">
                    <option value="">Todos os meses</option>
                    <option value="1">Janeiro</option>
                    <option value="2">Fevereiro</option>
                    <option value="3">Março</option>
                    <option value="4">Abril</option>
                    <option value="5">Maio</option>
                    <option value="6">Junho</option>
                    <option value="7">Julho</option>
                    <option value="8">Agosto</option>
                    <option value="9">Setembro</option>
                    <option value="10" selected>Outubro</option>
                    <option value="11">Novembro</option>
                    <option value="12">Dezembro</option>
                </select>
                <select id="anoSelect" class="px-4 py-2 border-2 border-slate-300 rounded-lg">
                    <option value="2024">2024</option>
                    <option value="2025" selected>2025</option>
                    <option value="2026">2026</option>
                </select>
                <button onclick="carregarDados()" class="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                    Filtrar
                </button>
                <button onclick="limparFiltros()" class="px-6 py-2 bg-slate-600 text-white rounded-lg hover:bg-slate-700 transition-colors">
                    Limpar Filtros
                </button>
            </div>

            <!-- Cards de resumo -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div class="bg-green-50 p-4 rounded-lg border-2 border-green-200">
                    <p class="text-sm text-green-600 font-medium mb-1">💵 Receitas</p>
                    <p id="totalReceitas" class="text-2xl font-bold text-green-700">R$ 0,00</p>
                </div>
                <div class="bg-red-50 p-4 rounded-lg border-2 border-red-200">
                    <p class="text-sm text-red-600 font-medium mb-1">💸 Despesas</p>
                    <p id="totalDespesas" class="text-2xl font-bold text-red-700">R$ 0,00</p>
                </div>
                <div class="bg-blue-50 p-4 rounded-lg border-2 border-blue-200">
                    <p class="text-sm text-blue-600 font-medium mb-1">📊 Economia</p>
                    <p id="totalEconomia" class="text-2xl font-bold text-blue-700">R$ 0,00</p>
                </div>
                <div class="bg-purple-50 p-4 rounded-lg border-2 border-purple-200">
                    <p class="text-sm text-purple-600 font-medium mb-1">💰 Saldo Total</p>
                    <p id="saldoAtual" class="text-2xl font-bold text-purple-700">R$ 0,00</p>
                </div>
            </div>

            <!-- Dashboard de Contas Bancárias -->
            <div class="mt-6">
                <div class="flex items-center justify-between mb-4">
                    <h3 class="text-lg font-bold text-slate-800">🏦 Contas Bancárias</h3>
                    <button onclick="abrirModalContas()" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm">
                        ✏️ Editar Saldos
                    </button>
                </div>
                <div id="dashboardContas" class="grid grid-cols-2 md:grid-cols-4 gap-4">
                    <!-- Será preenchido via JS -->
                </div>
            </div>

            <!-- Estatísticas extras -->
            <div class="mt-4 grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                <div class="bg-slate-50 p-3 rounded">
                    <p class="text-slate-600">Total Transações:</p>
                    <p id="totalTransacoes" class="font-bold text-slate-800">0</p>
                </div>
                <div class="bg-slate-50 p-3 rounded">
                    <p class="text-slate-600">Pendentes:</p>
                    <p id="totalPendentes" class="font-bold text-amber-600">0</p>
                </div>
                <div class="bg-slate-50 p-3 rounded">
                    <p class="text-slate-600">Pagas:</p>
                    <p id="totalPagas" class="font-bold text-green-600">0</p>
                </div>
                <div class="bg-slate-50 p-3 rounded">
                    <p class="text-slate-600">Categorias:</p>
                    <p id="totalCategorias" class="font-bold text-blue-600">0</p>
                </div>
            </div>
        </div>

        <div class="grid md:grid-cols-3 gap-6">
            <!-- Formulário -->
            <div class="bg-white rounded-lg shadow-lg p-6">
                <h2 class="text-xl font-bold text-slate-800 mb-4">➕ Nova Transação</h2>
                
                <form id="formTransacao" class="space-y-4">
                    <div>
                        <label class="block text-sm font-medium text-slate-700 mb-1">Tipo</label>
                        <select id="tipo" class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                            <option value="despesa">💸 Despesa</option>
                            <option value="receita">💰 Receita</option>
                        </select>
                    </div>

                    <div>
                        <label class="block text-sm font-medium text-slate-700 mb-1">Descrição</label>
                        <input type="text" id="descricao" required class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none" placeholder="Ex: Aluguel">
                    </div>

                    <div>
                        <label class="block text-sm font-medium text-slate-700 mb-1">Valor (R$)</label>
                        <input type="number" id="valor" step="0.01" required class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none" placeholder="0.00">
                    </div>

                    <div>
                        <label class="block text-sm font-medium text-slate-700 mb-1">Categoria</label>
                        <select id="categoria" class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                            <!-- Será preenchido via JS -->
                        </select>
                    </div>

                    <div>
                        <label class="block text-sm font-medium text-slate-700 mb-1">Conta</label>
                        <select id="conta" class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                            <!-- Será preenchido via JS -->
                        </select>
                    </div>

                    <div>
                        <label class="block text-sm font-medium text-slate-700 mb-1">Mês/Ano</label>
                        <div class="grid grid-cols-2 gap-2">
                            <select id="mesTransacao" class="px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                <option value="1">Janeiro</option>
                                <option value="2">Fevereiro</option>
                                <option value="3">Março</option>
                                <option value="4">Abril</option>
                                <option value="5">Maio</option>
                                <option value="6">Junho</option>
                                <option value="7">Julho</option>
                                <option value="8">Agosto</option>
                                <option value="9">Setembro</option>
                                <option value="10">Outubro</option>
                                <option value="11">Novembro</option>
                                <option value="12">Dezembro</option>
                            </select>
                            <select id="anoTransacao" class="px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                <option value="2024">2024</option>
                                <option value="2025">2025</option>
                                <option value="2026">2026</option>
                            </select>
                        </div>
                    </div>

                    <div class="flex items-center">
                        <input type="checkbox" id="pago" class="w-4 h-4 text-blue-600">
                        <label for="pago" class="ml-2 text-sm text-slate-700">✅ Já foi pago</label>
                    </div>

                    <div class="flex items-center">
                        <input type="checkbox" id="is_parcelamento" class="w-4 h-4 text-blue-600">
                        <label for="is_parcelamento" class="ml-2 text-sm text-slate-700">📅 É parcelamento</label>
                    </div>

                    <div id="parcelamento_fields" class="hidden space-y-4">
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Total de Parcelas</label>
                            <input type="number" id="total_parcelas" min="2" max="60" class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none" placeholder="Ex: 12">
                        </div>
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Valor Total (R$)</label>
                            <input type="number" id="valor_total" step="0.01" class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none" placeholder="Ex: 1200.00">
                        </div>
                    </div>

                    <button type="submit" class="w-full px-4 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-semibold transition-colors">
                        Adicionar Transação
                    </button>
                </form>

                <!-- Gerenciar categorias -->
                <div class="mt-6 pt-6 border-t border-slate-200">
                    <h3 class="font-bold text-slate-800 mb-3">📂 Gerenciar Categorias</h3>
                    <div class="flex gap-2">
                        <input type="text" id="novaCategoria" placeholder="Nova categoria" class="flex-1 px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                        <button onclick="adicionarCategoria()" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                            ➕
                        </button>
                    </div>
                    <div id="listaCategorias" class="mt-3 flex flex-wrap gap-2">
                        <!-- Será preenchido via JS -->
                    </div>
                </div>
            </div>

            <!-- Lista de transações -->
            <div class="md:col-span-2 space-y-4">
                <!-- Transações não pagas -->
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div class="flex items-center justify-between mb-4">
                        <h2 class="text-xl font-bold text-slate-800">⏳ Pendentes</h2>
                        <span id="badgePendentes" class="px-3 py-1 bg-amber-100 text-amber-700 rounded-full text-sm font-semibold">0</span>
                    </div>
                    <div id="listaPendentes" class="space-y-2 max-h-96 overflow-y-auto">
                        <!-- Será preenchido via JS -->
                    </div>
                </div>

                <!-- Transações pagas -->
                <div class="bg-white rounded-lg shadow-lg p-6">
                    <div class="flex items-center justify-between mb-4">
                        <h2 class="text-xl font-bold text-slate-800">✅ Pagas</h2>
                        <span id="badgePagas" class="px-3 py-1 bg-green-100 text-green-700 rounded-full text-sm font-semibold">0</span>
                    </div>
                    <div id="listaPagas" class="space-y-2 max-h-96 overflow-y-auto">
                        <!-- Será preenchido via JS -->
                    </div>
                </div>
            </div>
        </div>
    </div>

                <!-- ABA 3: INVESTIMENTOS (Vazio por enquanto) -->
                <div id="content-investimentos" class="tab-content">
                    <h2 class="text-2xl font-bold text-slate-800 mb-6">📈 Meus Investimentos</h2>
                    
                    <!-- Resumo -->
                    <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
                        <div class="bg-blue-50 p-4 rounded-lg border-2 border-blue-200">
                            <p class="text-sm text-blue-600 font-medium mb-1">💰 Investido</p>
                            <p id="inv-totalInvestido" class="text-2xl font-bold text-blue-700">R$ 0,00</p>
                        </div>
                        <div class="bg-green-50 p-4 rounded-lg border-2 border-green-200">
                            <p class="text-sm text-green-600 font-medium mb-1">📈 Total Atual</p>
                            <p id="inv-totalAtual" class="text-2xl font-bold text-green-700">R$ 0,00</p>
                        </div>
                        <div class="bg-purple-50 p-4 rounded-lg border-2 border-purple-200">
                            <p class="text-sm text-purple-600 font-medium mb-1">💵 Rendimento</p>
                            <p id="inv-rendimento" class="text-2xl font-bold text-purple-700">R$ 0,00</p>
                        </div>
                        <div class="bg-amber-50 p-4 rounded-lg border-2 border-amber-200">
                            <p class="text-sm text-amber-600 font-medium mb-1">📊 Percentual</p>
                            <p id="inv-percentual" class="text-2xl font-bold text-amber-700">0%</p>
                        </div>
                    </div>
                    
                    <!-- Formulário -->
                    <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
                        <h3 class="text-lg font-bold text-slate-800 mb-4">➕ Adicionar Investimento</h3>
                        <form id="formInvestimento" class="grid grid-cols-1 md:grid-cols-2 gap-4">
                            <input type="text" id="inv-nome" placeholder="Nome" required class="px-3 py-2 border-2 rounded-lg">
                            <select id="inv-tipo" class="px-3 py-2 border-2 rounded-lg">
                                <option value="renda_fixa">🏦 Renda Fixa</option>
                                <option value="acoes">📈 Ações</option>
                                <option value="fundos">🏠 Fundos Imob.</option>
                                <option value="cripto">₿ Criptomoedas</option>
                            </select>
                            <input type="number" id="inv-valorInvestido" step="0.01" placeholder="Valor Investido" required class="px-3 py-2 border-2 rounded-lg">
                            <input type="number" id="inv-valorAtual" step="0.01" placeholder="Valor Atual" required class="px-3 py-2 border-2 rounded-lg">
                            <input type="date" id="inv-data" required class="px-3 py-2 border-2 rounded-lg">
                            <input type="text" id="inv-instituicao" placeholder="Instituição (opcional)" class="px-3 py-2 border-2 rounded-lg">
                            <div class="md:col-span-2">
                                <textarea id="inv-obs" placeholder="Observações" class="w-full px-3 py-2 border-2 rounded-lg" rows="2"></textarea>
                            </div>
                            <button type="submit" class="md:col-span-2 px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-semibold">
                                ➕ Adicionar
                            </button>
                        </form>
                    </div>
                    
                    <!-- Lista -->
                    <div id="listaInvestimentos" class="space-y-4"></div>
                </div>

                <!-- ABA 4: RELATÓRIOS -->
                <div id="content-relatorios" class="tab-content">
                    <h2 class="text-2xl font-bold text-slate-800 mb-6">📊 Análises e Relatórios</h2>
                    
                    <!-- Comparativo Mês Anterior -->
                    <div class="bg-white rounded-lg shadow-lg p-6 mb-8">
                        <div class="flex items-center justify-between mb-6">
                            <h3 class="text-xl font-bold text-slate-800">📊 Comparativo com Mês Anterior</h3>
                            <div class="flex items-center gap-2 text-sm text-slate-600">
                                <span class="w-3 h-3 bg-green-500 rounded-full"></span>
                                <span>Melhoria</span>
                                <span class="w-3 h-3 bg-red-500 rounded-full ml-4"></span>
                                <span>Piora</span>
                            </div>
                        </div>
                        
                        <div class="grid grid-cols-1 md:grid-cols-3 gap-6" id="comparativoCards">
                            <!-- Cards serão carregados via JavaScript -->
                        </div>
                    </div>

                    <!-- Gráficos -->
                    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
                        <!-- Gráfico de Gastos por Categoria -->
                        <div class="bg-white rounded-lg shadow-lg p-6">
                            <div class="flex items-center justify-between mb-4">
                                <h3 class="text-lg font-semibold text-slate-800">📊 Gastos por Categoria</h3>
                                <button onclick="toggleChartType('categoria')" class="px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700">
                                    🔄 Alternar
                                </button>
                            </div>
                            <div class="relative h-64">
                                <canvas id="chartCategorias"></canvas>
                            </div>
                        </div>

                        <!-- Gráfico de Comparativo Mensal -->
                        <div class="bg-white rounded-lg shadow-lg p-6">
                            <div class="flex items-center justify-between mb-4">
                                <h3 class="text-lg font-semibold text-slate-800">📈 Comparativo Mensal</h3>
                                <button onclick="toggleChartType('mensal')" class="px-3 py-1 bg-green-600 text-white rounded text-sm hover:bg-green-700">
                                    🔄 Alternar
                                </button>
                            </div>
                            <div class="relative h-64">
                                <canvas id="chartMensal"></canvas>
                            </div>
                        </div>
                    </div>

                    <!-- Metas de Economia -->
                    <div class="bg-white rounded-lg shadow-lg p-6 mb-8">
                        <div class="flex items-center justify-between mb-6">
                            <h3 class="text-xl font-bold text-slate-800">🎯 Metas de Economia</h3>
                            <button onclick="abrirModalMetas()" class="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors text-sm">
                                ➕ Nova Meta
                            </button>
                        </div>
                        
                        <div id="metasContainer" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                            <!-- Metas serão carregadas via JavaScript -->
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>


    <!-- Modal para alterar senha -->
    <div id="modalSenha" class="fixed inset-0 bg-black bg-opacity-50 hidden z-50">
        <div class="flex items-center justify-center min-h-screen p-4">
            <div class="bg-white rounded-lg shadow-xl max-w-md w-full">
                <div class="p-6">
                    <div class="flex items-center justify-between mb-6">
                        <h2 class="text-2xl font-bold text-slate-800">🔐 Alterar Senha</h2>
                        <button onclick="fecharModalSenha()" class="text-slate-400 hover:text-slate-600 text-2xl">&times;</button>
                    </div>
                    
                    <form id="formSenha" class="space-y-4">
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Senha Atual</label>
                            <input type="password" id="senhaAtual" required 
                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                        </div>
                        
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Nova Senha</label>
                            <input type="password" id="novaSenha" required minlength="6"
                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                        </div>
                        
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Confirmar Nova Senha</label>
                            <input type="password" id="confirmarSenha" required minlength="6"
                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                        </div>
                        
                        <div id="erroSenha" class="hidden text-red-600 text-sm"></div>
                        <div id="sucessoSenha" class="hidden text-green-600 text-sm"></div>
                    </form>
                    
                    <div class="flex gap-4 mt-6">
                        <button onclick="alterarSenha()" class="flex-1 px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-semibold">
                            🔐 Alterar Senha
                        </button>
                        <button onclick="fecharModalSenha()" class="px-6 py-3 bg-slate-600 text-white rounded-lg hover:bg-slate-700 transition-colors font-semibold">
                            Cancelar
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>

            <!-- Modal para gerenciar metas -->
            <div id="modalMetas" class="fixed inset-0 bg-black bg-opacity-50 hidden z-50">
                <div class="flex items-center justify-center min-h-screen p-4">
                    <div class="bg-white rounded-lg shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                        <div class="p-6">
                            <div class="flex items-center justify-between mb-6">
                                <h2 class="text-2xl font-bold text-slate-800">🎯 Gerenciar Metas</h2>
                                <button onclick="fecharModalMetas()" class="text-slate-400 hover:text-slate-600 text-2xl">&times;</button>
                            </div>
                            
                            <!-- Formulário para criar meta -->
                            <div class="mb-6 p-4 bg-slate-50 rounded-lg">
                                <h3 class="text-lg font-semibold text-slate-800 mb-4">➕ Nova Meta</h3>
                                <form id="formMeta" class="space-y-4">
                                    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                                        <div>
                                            <label class="block text-sm font-medium text-slate-700 mb-1">Nome da Meta</label>
                                            <input type="text" id="nomeMeta" required 
                                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-purple-500 focus:outline-none"
                                                   placeholder="Ex: Viagem para Europa, Carro novo...">
                                        </div>
                                        <div>
                                            <label class="block text-sm font-medium text-slate-700 mb-1">Valor Alvo (R$)</label>
                                            <input type="number" id="valorAlvo" step="0.01" required 
                                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-purple-500 focus:outline-none"
                                                   placeholder="Ex: 10000.00">
                                        </div>
                                    </div>
                                    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                                        <div>
                                            <label class="block text-sm font-medium text-slate-700 mb-1">Data Limite</label>
                                            <input type="date" id="dataLimite" required 
                                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-purple-500 focus:outline-none">
                                        </div>
                                        <div>
                                            <label class="block text-sm font-medium text-slate-700 mb-1">Categoria</label>
                                            <select id="categoriaMeta" class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-purple-500 focus:outline-none">
                                                <option value="geral">Geral</option>
                                                <option value="viagem">Viagem</option>
                                                <option value="educacao">Educação</option>
                                                <option value="casa">Casa</option>
                                                <option value="carro">Carro</option>
                                                <option value="emergencia">Emergência</option>
                                            </select>
                                        </div>
                                    </div>
                                    <div>
                                        <label class="block text-sm font-medium text-slate-700 mb-1">Descrição (opcional)</label>
                                        <textarea id="descricaoMeta" rows="3" 
                                                  class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-purple-500 focus:outline-none"
                                                  placeholder="Descreva sua meta..."></textarea>
                                    </div>
                                    <div id="erroMeta" class="hidden text-red-600 text-sm"></div>
                                    <div id="sucessoMeta" class="hidden text-green-600 text-sm"></div>
                                    <button type="submit" class="w-full px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors font-semibold">
                                        ➕ Criar Meta
                                    </button>
                                </form>
                            </div>
                            
                            <!-- Lista de metas -->
                            <div>
                                <h3 class="text-lg font-semibold text-slate-800 mb-4">🎯 Suas Metas</h3>
                                <div id="listaMetas" class="space-y-4">
                                    <!-- Será preenchido via JS -->
                                </div>
                            </div>
                            
                            <div class="flex gap-4 mt-6">
                                <button onclick="fecharModalMetas()" class="px-6 py-3 bg-slate-600 text-white rounded-lg hover:bg-slate-700 transition-colors font-semibold">
                                    Fechar
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Modal para gerenciar contas -->
    <div id="modalContas" class="fixed inset-0 bg-black bg-opacity-50 hidden z-50">
        <div class="flex items-center justify-center min-h-screen p-4">
            <div class="bg-white rounded-lg shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                <div class="p-6">
                    <div class="flex items-center justify-between mb-6">
                        <h2 class="text-2xl font-bold text-slate-800">🏦 Gerenciar Contas</h2>
                        <button onclick="fecharModalContas()" class="text-slate-400 hover:text-slate-600 text-2xl">&times;</button>
                    </div>
                    
                    <!-- Formulário para criar conta -->
                    <div class="mb-6 p-4 bg-slate-50 rounded-lg">
                        <h3 class="text-lg font-semibold text-slate-800 mb-4">➕ Adicionar Nova Conta</h3>
                        <form id="formConta" class="space-y-4">
                            <div>
                                <label class="block text-sm font-medium text-slate-700 mb-1">Tipo de Conta</label>
                                <div class="flex gap-4">
                                    <label class="flex items-center cursor-pointer">
                                        <input type="radio" name="tipo_conta" value="corrente" checked onchange="toggleTipoConta()"
                                               class="w-4 h-4 text-blue-600">
                                        <span class="ml-2 text-sm">💵 Conta Corrente</span>
                                    </label>
                                    <label class="flex items-center cursor-pointer">
                                        <input type="radio" name="tipo_conta" value="cartao" onchange="toggleTipoConta()"
                                               class="w-4 h-4 text-blue-600">
                                        <span class="ml-2 text-sm">💳 Cartão de Crédito</span>
                                    </label>
                                </div>
                            </div>
                            
                            <div>
                                <label class="block text-sm font-medium text-slate-700 mb-1">Nome</label>
                                <input type="text" id="nomeConta" required 
                                       class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none"
                                       placeholder="Ex: Nubank, Banco Inter...">
                            </div>
                            
                            <!-- Campos para CONTA CORRENTE -->
                            <div id="camposCorrente">
                                <label class="block text-sm font-medium text-slate-700 mb-1">Saldo Inicial (R$)</label>
                                <input type="number" id="saldoInicial" step="0.01" value="0.00"
                                       class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                            </div>
                            
                            <!-- Campos para CARTÃO -->
                            <div id="camposCartao" class="hidden space-y-4">
                                <div>
                                    <label class="block text-sm font-medium text-slate-700 mb-1">Limite Total (R$)</label>
                                    <input type="number" id="limiteTotal" step="0.01" value="0.00"
                                           class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none"
                                           placeholder="Ex: 5000.00">
                                </div>
                                <div class="grid grid-cols-2 gap-4">
                                    <div>
                                        <label class="block text-sm font-medium text-slate-700 mb-1">Dia Fechamento</label>
                                        <input type="number" id="diaFechamento" min="1" max="31" value="10"
                                               class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                    </div>
                                    <div>
                                        <label class="block text-sm font-medium text-slate-700 mb-1">Dia Vencimento</label>
                                        <input type="number" id="diaVencimento" min="1" max="31" value="15"
                                               class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                    </div>
                                </div>
                            </div>
                            
                            <div>
                                <label class="block text-sm font-medium text-slate-700 mb-1">Cor</label>
                                <div class="flex gap-2 flex-wrap">
                                    <button type="button" onclick="selecionarCor('#3B82F6')" class="w-8 h-8 rounded-full bg-blue-500 border-2 border-blue-700 ring-4 ring-offset-2"></button>
                                    <button type="button" onclick="selecionarCor('#10B981')" class="w-8 h-8 rounded-full bg-green-500 border-2 border-green-700"></button>
                                    <button type="button" onclick="selecionarCor('#F59E0B')" class="w-8 h-8 rounded-full bg-yellow-500 border-2 border-yellow-700"></button>
                                    <button type="button" onclick="selecionarCor('#EF4444')" class="w-8 h-8 rounded-full bg-red-500 border-2 border-red-700"></button>
                                    <button type="button" onclick="selecionarCor('#8B5CF6')" class="w-8 h-8 rounded-full bg-purple-500 border-2 border-purple-700"></button>
                                    <button type="button" onclick="selecionarCor('#F97316')" class="w-8 h-8 rounded-full bg-orange-500 border-2 border-orange-700"></button>
                                    <button type="button" onclick="selecionarCor('#06B6D4')" class="w-8 h-8 rounded-full bg-cyan-500 border-2 border-cyan-700"></button>
                                    <button type="button" onclick="selecionarCor('#EC4899')" class="w-8 h-8 rounded-full bg-pink-500 border-2 border-pink-700"></button>
                                </div>
                                <input type="hidden" id="corConta" value="#3B82F6">
                            </div>
                            
                            <div id="erroConta" class="hidden text-red-600 text-sm"></div>
                            <div id="sucessoConta" class="hidden text-green-600 text-sm"></div>
                            
                            <button type="submit" class="w-full px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-semibold">
                                ➕ Adicionar
                            </button>
                        </form>
                    </div>
                    
                    <!-- Lista de contas -->
                    <div>
                        <h3 class="text-lg font-semibold text-slate-800 mb-4">🏦 Suas Contas</h3>
                        <div id="listaContas" class="space-y-2">
                        <!-- Será preenchido via JS -->
                        </div>
                    </div>
                    
                    <div class="flex gap-4 mt-6">
                        <button onclick="fecharModalContas()" class="px-6 py-3 bg-slate-600 text-white rounded-lg hover:bg-slate-700 transition-colors font-semibold">
                            Fechar
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Modal para editar transação -->
    <div id="modalEditarTransacao" class="fixed inset-0 bg-black bg-opacity-50 hidden z-50">
        <div class="flex items-center justify-center min-h-screen p-4">
            <div class="bg-white rounded-lg shadow-xl max-w-md w-full">
                <div class="p-6">
                    <div class="flex items-center justify-between mb-6">
                        <h2 class="text-2xl font-bold text-slate-800">✏️ Editar Transação</h2>
                        <button onclick="fecharModalEditar()" class="text-slate-400 hover:text-slate-600 text-2xl">&times;</button>
                    </div>
                    
                    <input type="hidden" id="editTransacaoId">
                    
                    <div class="space-y-4">
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Tipo</label>
                            <input type="text" id="editTipo" disabled
                                   class="w-full px-3 py-2 border-2 border-slate-200 rounded-lg bg-slate-100 text-slate-600"
                                   placeholder="Receita ou Despesa">
                            <p class="text-xs text-slate-500 mt-1">⚠️ Tipo não pode ser alterado</p>
                        </div>
                        
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Descrição</label>
                            <input type="text" id="editDescricao" required
                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none"
                                   placeholder="Ex: Netflix, Salário...">
                        </div>
                        
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Valor (R$)</label>
                            <input type="number" id="editValor" step="0.01" required
                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none"
                                   placeholder="0,00">
                        </div>
                        
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Categoria</label>
                            <select id="editCategoria" required
                                    class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                <!-- Será preenchido via JS -->
                            </select>
                        </div>
                        
                        <div>
                            <label class="block text-sm font-medium text-slate-700 mb-1">Conta</label>
                            <select id="editConta" required
                                    class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                <!-- Será preenchido via JS -->
                            </select>
                        </div>
                        
                        <div class="grid grid-cols-2 gap-4">
                            <div>
                                <label class="block text-sm font-medium text-slate-700 mb-1">Mês</label>
                                <select id="editMes" required
                                        class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                                    <option value="1">Janeiro</option>
                                    <option value="2">Fevereiro</option>
                                    <option value="3">Março</option>
                                    <option value="4">Abril</option>
                                    <option value="5">Maio</option>
                                    <option value="6">Junho</option>
                                    <option value="7">Julho</option>
                                    <option value="8">Agosto</option>
                                    <option value="9">Setembro</option>
                                    <option value="10">Outubro</option>
                                    <option value="11">Novembro</option>
                                    <option value="12">Dezembro</option>
                                </select>
                            </div>
                            <div>
                                <label class="block text-sm font-medium text-slate-700 mb-1">Ano</label>
                                <input type="number" id="editAno" required
                                       class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none"
                                       placeholder="2025">
                            </div>
                        </div>
                        
                        <div class="flex items-center gap-2">
                            <input type="checkbox" id="editPago" class="w-4 h-4">
                            <label for="editPago" class="text-sm font-medium text-slate-700">Pago</label>
                        </div>
                    </div>
                    
                    <div class="flex gap-4 mt-6">
                        <button onclick="salvarEdicaoTransacao()" class="flex-1 px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-semibold">
                            💾 Salvar
                        </button>
                        <button onclick="fecharModalEditar()" class="px-6 py-3 bg-slate-600 text-white rounded-lg hover:bg-slate-700 transition-colors font-semibold">
                            Cancelar
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script src="/static/js/main.js"></script>
    
    <!-- Rodapé Profissional -->
    <footer class="mt-16 bg-gradient-to-r from-slate-800 to-slate-900 text-white dark-mode:from-slate-900 dark-mode:to-slate-800">
        <div class="container mx-auto px-4 py-12">
            <!-- Seção Principal -->
            <div class="grid grid-cols-1 md:grid-cols-4 gap-8 mb-8">
                <!-- Logo e Descrição -->
                <div class="md:col-span-2 footer-item">
                    <div class="flex items-center gap-3 mb-4">
                        <div class="w-12 h-12 bg-gradient-to-r from-blue-500 to-purple-600 rounded-lg flex items-center justify-center">
                            <span class="text-2xl font-bold text-white">💰</span>
                        </div>
                        <div>
                            <h3 class="text-2xl font-bold">Meu Bolso</h3>
                            <p class="text-slate-300 text-sm">Sistema de Controle Financeiro</p>
                        </div>
                    </div>
                    <p class="text-slate-300 mb-4 max-w-md">
                        Gerencie suas finanças pessoais de forma inteligente e eficiente. 
                        Controle receitas, despesas, metas e muito mais em uma plataforma moderna e segura.
                    </p>
                    <div class="flex gap-4">
                        <a href="#" class="text-slate-400 hover:text-white transition-colors">
                            <span class="text-xl">📧</span>
                        </a>
                        <a href="#" class="text-slate-400 hover:text-white transition-colors">
                            <span class="text-xl">🐙</span>
                        </a>
                        <a href="#" class="text-slate-400 hover:text-white transition-colors">
                            <span class="text-xl">💼</span>
                        </a>
                    </div>
                </div>

                <!-- Funcionalidades -->
                <div class="footer-item">
                    <h4 class="text-lg font-semibold mb-4">🚀 Funcionalidades</h4>
                    <ul class="space-y-2 text-sm text-slate-300">
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">✓</span>
                            Controle de Receitas e Despesas
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">✓</span>
                            Gráficos Interativos
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">✓</span>
                            Metas de Economia
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">✓</span>
                            Relatórios Detalhados
                        </li>
                    </ul>
                </div>

                <!-- Links Úteis -->
                <div class="footer-item">
                    <h4 class="text-lg font-semibold mb-4">🔗 Links Úteis</h4>
                    <ul class="space-y-2 text-sm text-slate-300">
                        <li><a href="#" class="hover:text-white transition-colors">📊 Dashboard</a></li>
                        <li><a href="#" class="hover:text-white transition-colors">💰 Transações</a></li>
                        <li><a href="#" class="hover:text-white transition-colors">🎯 Metas</a></li>
                        <li><a href="#" class="hover:text-white transition-colors">📈 Relatórios</a></li>
                    </ul>
                </div>

                <!-- Contato -->
                <div class="footer-item">
                    <h4 class="text-lg font-semibold mb-4">📞 Contato</h4>
                    <ul class="space-y-2 text-sm text-slate-300">
                        <li class="flex items-center gap-2">
                            <span>📧</span>
                            <span>contato@meubolso.com</span>
                        </li>
                        <li class="flex items-center gap-2">
                            <span>🌐</span>
                            <span>www.meubolso.com</span>
                        </li>
                        <li class="flex items-center gap-2">
                            <span>📱</span>
                            <span>+55 (11) 99999-9999</span>
                        </li>
                    </ul>
                </div>
            </div>
            
            <!-- Seção de Copyright -->
            <div class="border-t border-slate-700 pt-8 mt-8">
                <div class="flex flex-col md:flex-row justify-between items-center">
                    <p class="text-slate-400 text-sm">
                        © 2025 Meu Bolso. Todos os direitos reservados.
                    </p>
                    <div class="flex gap-4 mt-4 md:mt-0">
                        <a href="#" class="text-slate-400 hover:text-white transition-colors text-sm">Política de Privacidade</a>
                        <a href="#" class="text-slate-400 hover:text-white transition-colors text-sm">Termos de Uso</a>
                        <a href="#" class="text-slate-400 hover:text-white transition-colors text-sm">Suporte</a>
                    </div>
                </div>
            </div>
        </div>
    </footer>
</body>
</html>
'''

@app.route('/')
@login_required
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/login', methods=['GET', 'POST'])
@csrf_protect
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
                    return redirect(url_for('index'))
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
                        criar_dados_padrao_usuario(username)
                        return redirect(url_for('index'))
                    else:
                        error = 'Usuário ou senha inválidos.'
                        status = 401

    else:
        session['csrf_token'] = secrets.token_urlsafe(32)

    response = render_template_string(LOGIN_TEMPLATE, error=error)
    return (response, status) if status != 200 else response

@app.route('/logout', methods=['POST'])
@login_required
@csrf_protect
def logout():
    session.pop('user_id', None)
    session.pop('csrf_token', None)
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/user-info')
@login_required
def api_user_info():
    user_id = session.get('user_id')
    return jsonify({'username': user_id})


@app.route('/api/csrf', methods=['GET'])
@login_required
def api_csrf_token():
    token = session.get('csrf_token')
    if not token:
        token = secrets.token_urlsafe(32)
        session['csrf_token'] = token
    return jsonify({'csrf': token})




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
    dados = request.json
    alteracoes = dados['alteracoes']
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
    dados = request.json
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
        dados = request.json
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
