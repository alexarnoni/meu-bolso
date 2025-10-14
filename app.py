from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for
import sqlite3
from datetime import datetime
from contextlib import contextmanager
import hashlib
import secrets
import os
import time
from config import AppConfig, DatabaseConfig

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
from utils.security import verify_password

app = Flask(__name__)

# Configurações de segurança
app.secret_key = AppConfig.SECRET_KEY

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
app.config['SESSION_COOKIE_SECURE'] = True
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
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://cdn.tailwindcss.com; style-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com; img-src 'self' data:; font-src 'self' https://fonts.gstatic.com; connect-src 'self' https://cdn.jsdelivr.net;"
    return response

# Arquivo do banco de dados
DB_FILE = DatabaseConfig.DATABASE_PATH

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
                salt TEXT NOT NULL,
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
def hash_password(password, salt=None):
    """Hash da senha usando SHA-256 com salt"""
    if salt is None:
        salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}:{password_hash}"

# Função verify_password foi movida para utils/security.py e está sendo importada no topo do arquivo

def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            # Se for uma requisição API, retornar JSON
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Não autorizado'}), 401
            # Senão, redirecionar para login
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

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
def login():
            let resumo;
            try {
                const res = await fetch(url);
                if (!res.ok) {
                    throw new Error(`HTTP error! status: ${res.status}`);
                }
                resumo = await res.json();
            } catch (error) {
                console.error('Erro ao carregar dados:', error);
                // Use default values if API fails
                resumo = {
                    receitas: 0.0,
                    despesas: 0.0,
                    economia: 0.0,
                    saldo: 0.0,
                    contas: []
                };
            }
            try {
                console.log('Iniciando carregamento de dados...'); // Debug
                const mes = document.getElementById('mesSelect').value;
                const ano = document.getElementById('anoSelect').value;
                
                const url = mes ? `/api/resumo?mes=${mes}&ano=${ano}` : '/api/resumo';
                console.log('URL do resumo:', url); // Debug
                const res = await fetch(url);
                console.log('Resposta do resumo:', res.status); // Debug
                
                if (!res.ok) {
                    throw new Error(`HTTP error! status: ${res.status}`);
                }
                
                const resumo = await res.json();
                console.log('Resumo carregado:', resumo); // Debug
            
            // Atualizar cards
            document.getElementById('totalReceitas').textContent = formatarMoeda(resumo.receitas);
            document.getElementById('totalDespesas').textContent = formatarMoeda(resumo.despesas);
            document.getElementById('totalEconomia').textContent = formatarMoeda(resumo.economia);
            document.getElementById('saldoAtual').textContent = formatarMoeda(resumo.saldo);

            // Atualizar gráficos
            criarGraficoCategorias();
            criarGraficoMensal();
            
            // Atualizar comparativo
            carregarComparativo();
            
            // Atualizar metas
            carregarMetas();
            
            // Atualizar dashboard de contas
            atualizarDashboardContas(resumo.contas);
            
            // Carregar transações
            await carregarTransacoes();
            await carregarCategorias();
            await carregarContas();
            } catch (error) {
                console.error('Erro ao carregar dados:', error);
            }
        }

        async function carregarTransacoes() {
            const mes = document.getElementById('mesSelect').value;
            const ano = document.getElementById('anoSelect').value;
            
            let url = '/api/transacoes';
            if (mes && ano) {
                url += `?mes=${mes}&ano=${ano}`;
            }
            
            let transacoes = [];
            try {
                const res = await fetch(url);
                if (!res.ok) {
                    throw new Error(`HTTP error! status: ${res.status}`);
                }
                transacoes = await res.json();
            } catch (error) {
                console.error('Erro ao carregar transações:', error);
                transacoes = [];
            }
            
            const pendentes = transacoes.filter(t => !t.pago);
            const pagas = transacoes.filter(t => t.pago);
            
            // Atualizar estatísticas
            document.getElementById('totalTransacoes').textContent = transacoes.length;
            document.getElementById('totalPendentes').textContent = pendentes.length;
            document.getElementById('totalPagas').textContent = pagas.length;
            document.getElementById('badgePendentes').textContent = pendentes.length;
            document.getElementById('badgePagas').textContent = pagas.length;
            
            renderizarTransacoes(pendentes, 'listaPendentes');
            renderizarTransacoes(pagas, 'listaPagas');
        }

        async function carregarCategorias() {
            let categorias = [];
            try {
                const res = await fetch('/api/categorias');
                if (!res.ok) {
                    throw new Error(`HTTP error! status: ${res.status}`);
                }
                categorias = await res.json();
            } catch (error) {
                console.error('Erro ao carregar categorias:', error);
                categorias = [];
            }
            
            // Atualizar estatística
            document.getElementById('totalCategorias').textContent = categorias.length;
            
            // Atualizar select
            const select = document.getElementById('categoria');
            select.innerHTML = categorias.map(cat => `<option value="${cat}">${cat}</option>`).join('');
            
            // Atualizar lista visual de categorias
            const listaCat = document.getElementById('listaCategorias');
            listaCat.innerHTML = categorias.map(cat => 
                `<span class="px-3 py-1 bg-blue-100 text-blue-700 rounded-full text-sm">${cat}</span>`
            ).join('');
        }

        async function carregarContas() {
            try {
                console.log('Iniciando carregamento de contas...'); // Debug
                const res = await fetch('/api/contas');
                console.log('Resposta da API contas:', res.status, res.statusText); // Debug
                
                if (!res.ok) {
                    const errorText = await res.text();
                    console.error('Erro na API contas:', res.status, res.statusText);
                    console.error('Detalhes do erro:', errorText);
                    throw new Error(`HTTP error! status: ${res.status}`);
                }
                
                const contas = await res.json();
                console.log('Contas carregadas:', contas); // Debug
                
                // Atualizar select de contas principal
                const select = document.getElementById('conta');
                if (select) {
                    if (contas && contas.length > 0) {
                        select.innerHTML = contas.map(conta => `<option value="${conta.id}">${conta.nome}</option>`).join('');
                        console.log('Select de contas atualizado com', contas.length, 'contas'); // Debug
                    } else {
                        select.innerHTML = '<option value="">Nenhuma conta disponível</option>';
                        console.log('Nenhuma conta encontrada'); // Debug
                    }
                } else {
                    console.error('Elemento select com id "conta" não encontrado'); // Debug
                }
                
                // Atualizar select de contas do modal de edição
                const selectEdit = document.getElementById('editConta');
                if (selectEdit) {
                    if (contas && contas.length > 0) {
                        selectEdit.innerHTML = contas.map(conta => `<option value="${conta.id}">${conta.nome}</option>`).join('');
                    } else {
                        selectEdit.innerHTML = '<option value="">Nenhuma conta disponível</option>';
                    }
                }
                
                // Atualizar lista de contas no modal
                const listaContainer = document.getElementById('listaContas');
                if (listaContainer) {
                    if (contas && contas.length > 0) {
                        listaContainer.innerHTML = contas.map(conta => `
                            <div class="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                                <div class="flex items-center gap-3">
                                    <div class="w-4 h-4 rounded-full" style="background-color: ${conta.cor}"></div>
                                    <div>
                                        <span class="font-semibold text-slate-800">${conta.nome}</span>
                                        <span class="text-sm text-slate-600 ml-2">R$ ${conta.saldo_atual.toFixed(2)}</span>
                                    </div>
                                </div>
                                <div class="flex gap-2">
                                    <button onclick="editarConta(${conta.id})" class="px-3 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm">
                                        ✏️
                                    </button>
                                    <button onclick="deletarConta(${conta.id})" class="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                                        🗑️
                                    </button>
                                </div>
                            </div>
                        `).join('');
                    } else {
                        listaContainer.innerHTML = '<p class="text-slate-400 text-center py-8">Nenhuma conta cadastrada</p>';
                    }
                }
            } catch (error) {
                console.error('Erro ao carregar contas:', error);
                // Mostrar erro no select de contas
                const select = document.getElementById('conta');
                if (select) {
                    select.innerHTML = '<option value="">Erro ao carregar contas</option>';
                }
            }
        }

        function atualizarDashboardContas(contas) {
            const container = document.getElementById('dashboardContas');
            if (!container) {
                console.error('Container dashboardContas não encontrado');
                return;
            }
            
            if (!contas || contas.length === 0) {
                container.innerHTML = '<p class="text-gray-500 col-span-full text-center">Nenhuma conta encontrada</p>';
                return;
            }
            
            // Separar por tipo
            const correntes = contas.filter(c => c.tipo_conta === 'corrente');
            const cartoes = contas.filter(c => c.tipo_conta === 'cartao');
            
            let html = '';
            
            // Contas Correntes
            if (correntes.length > 0) {
                html += '<div class="col-span-full"><h4 class="text-sm font-bold text-slate-600 mb-2">💵 Contas Correntes</h4></div>';
                correntes.forEach(conta => {
                    html += `
                        <div class="bg-white p-4 rounded-lg border-2 shadow-sm hover:shadow-md transition-shadow">
                            <div class="flex items-center justify-between mb-2">
                                <h4 class="font-semibold text-slate-800 text-sm">${conta.nome}</h4>
                                <div class="w-3 h-3 rounded-full" style="background-color: ${conta.cor}"></div>
                            </div>
                            <p class="text-xl font-bold ${conta.saldo_atual >= 0 ? 'text-green-600' : 'text-red-600'}">
                                ${formatarMoeda(conta.saldo_atual)}
                            </p>
                        </div>
                    `;
                });
            }
            
            // Cartões de Crédito
            if (cartoes.length > 0) {
                html += '<div class="col-span-full mt-4"><h4 class="text-sm font-bold text-slate-600 mb-2">💳 Cartões de Crédito</h4></div>';
                cartoes.forEach(conta => {
                    // Calcular limite usado (soma das transações não pagas)
                    fetch(`/api/contas/${conta.id}/fatura`)
                        .then(res => res.json())
                        .then(data => {
                            const usado = data.conta.limite_usado;
                            const disponivel = data.conta.limite_disponivel;
                            const percentual = (usado / conta.limite_total) * 100;
                            
                            const cardHtml = `
                                <div class="bg-white p-4 rounded-lg border-2 shadow-sm hover:shadow-md transition-shadow">
                                    <div class="flex items-center justify-between mb-2">
                                        <h4 class="font-semibold text-slate-800 text-sm">${conta.nome}</h4>
                                        <div class="w-3 h-3 rounded-full" style="background-color: ${conta.cor}"></div>
                                    </div>
                                    <div class="text-xs text-slate-600 mb-2">
                                        Limite: ${formatarMoeda(conta.limite_total)}
                                    </div>
                                    <div class="mb-2">
                                        <div class="flex justify-between text-xs text-slate-600 mb-1">
                                            <span>Usado: ${formatarMoeda(usado)}</span>
                                            <span>${percentual.toFixed(0)}%</span>
                                        </div>
                                        <div class="w-full bg-slate-200 rounded-full h-2">
                                            <div class="bg-gradient-to-r from-blue-500 to-purple-600 h-2 rounded-full" 
                                                 style="width: ${Math.min(percentual, 100)}%"></div>
                                        </div>
                                    </div>
                                    <div class="text-sm font-bold ${disponivel >= 0 ? 'text-green-600' : 'text-red-600'}">
                                        Disponível: ${formatarMoeda(disponivel)}
                                    </div>
                                    <button onclick="verFatura(${conta.id})" 
                                            class="mt-2 w-full px-3 py-1 bg-blue-600 text-white rounded text-xs hover:bg-blue-700">
                                        📋 Ver Fatura
                                    </button>
                                </div>
                            `;
                            
                            // Adicionar card do cartão
                            const tempDiv = document.createElement('div');
                            tempDiv.innerHTML = cardHtml;
                            container.appendChild(tempDiv.firstElementChild);
                        });
                });
            }
            
            container.innerHTML = html;
        }

        function abrirModalContas() {
            document.getElementById('modalContas').classList.remove('hidden');
            resetarFormularioContas(); // Resetar formulário para modo de criação
            carregarContas(); // Carregar lista de contas
        }

        async function verFatura(cartaoId) {
            const mes = new Date().getMonth() + 1;
            const ano = new Date().getFullYear();
            
            const res = await fetch(`/api/contas/${cartaoId}/fatura?mes=${mes}&ano=${ano}`);
            const data = await res.json();
            
            // Criar modal de fatura
            const transacoesHtml = data.fatura.transacoes.map(t => `
                <div class="flex justify-between py-2 border-b">
                    <span>${t.descricao}</span>
                    <span class="font-bold">${formatarMoeda(t.valor)}</span>
                </div>
            `).join('');
            
            const modalHtml = `
                <div class="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4" onclick="fecharModalFatura()">
                    <div class="bg-white rounded-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto" onclick="event.stopPropagation()">
                        <div class="p-6">
                            <div class="flex justify-between items-center mb-6">
                                <h2 class="text-2xl font-bold">💳 Fatura ${data.conta.nome}</h2>
                                <button onclick="fecharModalFatura()" class="text-slate-400 hover:text-slate-600 text-2xl">&times;</button>
                            </div>
                            
                            <div class="grid grid-cols-2 gap-4 mb-6">
                                <div class="bg-blue-50 p-4 rounded-lg">
                                    <p class="text-sm text-blue-600">Limite Total</p>
                                    <p class="text-xl font-bold text-blue-700">${formatarMoeda(data.conta.limite_total)}</p>
                                </div>
                                <div class="bg-purple-50 p-4 rounded-lg">
                                    <p class="text-sm text-purple-600">Disponível</p>
                                    <p class="text-xl font-bold text-purple-700">${formatarMoeda(data.conta.limite_disponivel)}</p>
                                </div>
                            </div>
                            
                            <div class="bg-amber-50 border-2 border-amber-200 p-4 rounded-lg mb-6">
                                <div class="flex justify-between items-center">
                                    <div>
                                        <p class="text-sm text-amber-600">Fatura ${data.fatura.mes}/${data.fatura.ano}</p>
                                        <p class="text-2xl font-bold text-amber-700">${formatarMoeda(data.fatura.total)}</p>
                                        <p class="text-xs text-amber-600 mt-1">Vencimento: ${data.conta.dia_vencimento}/${data.fatura.mes}/${data.fatura.ano}</p>
                                    </div>
                                    <button onclick="pagarFatura(${cartaoId}, ${data.fatura.mes}, ${data.fatura.ano}, ${data.fatura.pendente})" 
                                            class="px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-semibold"
                                            ${data.fatura.pendente <= 0 ? 'disabled' : ''}>
                                        💰 Pagar Fatura
                                    </button>
                                </div>
                            </div>
                            
                            <div>
                                <h3 class="font-bold mb-3">📋 Transações da Fatura</h3>
                                <div class="space-y-2">
                                    ${transacoesHtml || '<p class="text-slate-400 text-center py-4">Nenhuma transação</p>'}
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            `;
            
            // Adicionar modal ao body
            const modalDiv = document.createElement('div');
            modalDiv.id = 'modalFatura';
            modalDiv.innerHTML = modalHtml;
            document.body.appendChild(modalDiv);
        }

        function fecharModalFatura() {
            const modal = document.getElementById('modalFatura');
            if (modal) {
                modal.remove();
            }
        }

        async function pagarFatura(cartaoId, mes, ano, valor) {
            // Buscar contas correntes para escolher
            const res = await fetch('/api/contas');
            const contas = await res.json();
            const correntes = contas.filter(c => c.tipo_conta === 'corrente');
            
            if (correntes.length === 0) {
                alert('❌ Você não tem contas correntes para pagar a fatura!');
                return;
            }
            
            // Criar select de contas
            const contasHtml = correntes.map(c => 
                `<option value="${c.id}">${c.nome} - ${formatarMoeda(c.saldo_atual)}</option>`
            ).join('');
            
            const contaSelecionada = prompt(`Selecione o ID da conta:\n${correntes.map((c, i) => `${i+1}. ${c.nome}`).join('\n')}`);
            
            if (!contaSelecionada) return;
            
            const contaId = correntes[parseInt(contaSelecionada) - 1]?.id;
            
            if (!contaId) {
                alert('❌ Conta inválida');
                return;
            }
            
            if (confirm(`Pagar fatura de ${formatarMoeda(valor)}?`)) {
                const resPagar = await fetch(`/api/contas/${cartaoId}/pagar-fatura`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ conta_origem_id: contaId, mes, ano })
                });
                
                const result = await resPagar.json();
                
                if (result.success) {
                    alert(`✅ ${result.message}`);
                    fecharModalFatura();
                    carregarDados();
                } else {
                    alert(`❌ Erro: ${result.error}`);
                }
            }
        }

        function fecharModalContas() {
            document.getElementById('modalContas').classList.add('hidden');
        }

        async function carregarFormularioContas() {
            try {
            const res = await fetch('/api/contas');
            const contas = await res.json();
            
            const container = document.getElementById('formularioContas');
            if (container) {
                container.innerHTML = contas.map(conta => `
                    <div class="flex items-center gap-4 p-4 bg-slate-50 rounded-lg">
                        <div class="w-6 h-6 rounded-full" style="background-color: ${conta.cor}"></div>
                        <div class="flex-1">
                            <label class="block text-sm font-medium text-slate-700 mb-1">${conta.nome}</label>
                            <input type="number" id="saldo_${conta.id}" step="0.01" value="${conta.saldo_atual}" 
                                   class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                        </div>
                    </div>
                `).join('');
            } else {
                console.warn('Elemento formularioContas não encontrado');
            }
        } catch (error) {
            console.error('Erro ao carregar formulário de contas:', error);
        }

        async function salvarSaldosContas() {
            const res = await fetch('/api/contas');
            const contas = await res.json();
            
            const alteracoes = contas.map(conta => {
                const novoSaldo = parseFloat(document.getElementById(`saldo_${conta.id}`).value);
                return {
                    id: conta.id,
                    saldo_atual: novoSaldo
                };
            });

            const response = await fetch('/api/contas/saldos', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ alteracoes })
            });

            if (response.ok) {
                fecharModalContas();
                carregarDados();
            } else {
                alert('Erro ao salvar saldos!');
            }
        }

        function renderizarTransacoes(transacoes, containerId) {
            const container = document.getElementById(containerId);
            
            if (transacoes.length === 0) {
                container.innerHTML = '<p class="text-slate-400 text-center py-8">Nenhuma transação</p>';
                return;
            }
            
            container.innerHTML = transacoes.map(t => `
                <div class="flex items-center justify-between p-3 rounded-lg ${t.tipo === 'receita' ? 'bg-green-50 border-2 border-green-200' : 'bg-red-50 border-2 border-red-200'} fade-in hover:shadow-md transition-shadow">
                    <div class="flex-1">
                        <div class="flex items-center gap-2 mb-1">
                            <span class="font-semibold text-slate-800">${t.descricao}</span>
                            <span class="text-xs px-2 py-1 bg-slate-200 text-slate-700 rounded-full">${t.categoria}</span>
                            <span class="text-xs px-2 py-1 rounded-full text-white" style="background-color: ${t.conta_cor || '#6B7280'}">${t.conta_nome || 'N/A'}</span>
                            ${t.is_parcelamento ? `<span class="text-xs px-2 py-1 bg-blue-200 text-blue-700 rounded-full">📅 ${t.parcela_atual}/${t.total_parcelas}</span>` : ''}
                        </div>
                        <p class="text-sm text-slate-600">📅 ${t.mes}/${t.ano}</p>
                    </div>
                    <div class="flex items-center gap-2">
                        <span class="font-bold ${t.tipo === 'receita' ? 'text-green-700' : 'text-red-700'} text-lg">
                            ${formatarMoeda(t.valor)}
                        </span>
                        <button onclick="togglePago(${t.id})" class="px-3 py-2 ${t.pago ? 'bg-slate-400 hover:bg-slate-500' : 'bg-blue-600 hover:bg-blue-700'} text-white rounded transition-colors text-sm font-medium">
                            ${t.pago ? '↩️ Desfazer' : '✓ Pagar'}
                        </button>
                        <button onclick="editarTransacao(${t.id})" class="px-3 py-2 bg-amber-600 text-white rounded hover:bg-amber-700 transition-colors text-sm font-medium">
                            ✏️
                        </button>
                        <button onclick="deletarTransacao(${t.id})" class="px-3 py-2 bg-red-600 text-white rounded hover:bg-red-700 transition-colors text-sm font-medium">
                            🗑️
                        </button>
                    </div>
                </div>
            `).join('');
        }

        async function togglePago(id) {
            await fetch(`/api/transacoes/${id}/toggle`, { method: 'POST' });
            carregarDados();
            atualizarResumo();
        }

        async function deletarTransacao(id) {
            if (confirm('⚠️ Tem certeza que deseja deletar esta transação?')) {
                await fetch(`/api/transacoes/${id}`, { method: 'DELETE' });
                carregarDados();
                atualizarResumo();
            }
        }

        async function editarTransacao(id) {
            // Buscar dados da transação
            const mes = document.getElementById('mesSelect').value;
            const ano = document.getElementById('anoSelect').value;
            const url = mes && ano ? `/api/transacoes?mes=${mes}&ano=${ano}` : '/api/transacoes';

            const res = await fetch(url);
            const data = await res.json(); // data é um array de transações
            const transacao = (Array.isArray(data) ? data : []).find(t => t.id === id);
            
            if (!transacao) {
                alert('Transação não encontrada!');
                return;
            }
            
            // Preencher modal
            document.getElementById('editTransacaoId').value = transacao.id;
            document.getElementById('editTipo').value = transacao.tipo;
            document.getElementById('editDescricao').value = transacao.descricao;
            document.getElementById('editValor').value = transacao.valor;
            document.getElementById('editCategoria').value = transacao.categoria;
            document.getElementById('editConta').value = transacao.conta_id;
            document.getElementById('editMes').value = transacao.mes;
            document.getElementById('editAno').value = transacao.ano;
            document.getElementById('editPago').checked = transacao.pago;
            
            // Abrir modal
            document.getElementById('modalEditarTransacao').classList.remove('hidden');
        }

        function fecharModalEditar() {
            document.getElementById('modalEditarTransacao').classList.add('hidden');
        }

        async function salvarEdicaoTransacao() {
            const id = document.getElementById('editTransacaoId').value;
            const dados = {
                descricao: document.getElementById('editDescricao').value,
                valor: parseFloat(document.getElementById('editValor').value),
                categoria: document.getElementById('editCategoria').value,
                conta_id: parseInt(document.getElementById('editConta').value),
                mes: parseInt(document.getElementById('editMes').value),
                ano: parseInt(document.getElementById('editAno').value),
                pago: document.getElementById('editPago').checked
            };
            
            // Validações
            if (!dados.descricao || !dados.categoria) {
                alert('Preencha todos os campos obrigatórios!');
                return;
            }
            
            if (dados.valor <= 0) {
                alert('Valor deve ser maior que zero!');
                return;
            }
            
            try {
                const res = await fetch(`/api/transacoes/${id}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(dados)
                });
                
                const result = await res.json();
                
                if (result.success) {
                    fecharModalEditar();
                    carregarDados();
                    atualizarResumo();
                    alert('✅ Transação atualizada com sucesso!');
                } else {
                    alert('❌ Erro: ' + result.error);
                }
            } catch (error) {
                alert('❌ Erro ao atualizar transação!');
            }
        }

        async function adicionarCategoria() {
            const nome = document.getElementById('novaCategoria').value.trim();
            if (!nome) {
                alert('Digite o nome da categoria!');
                return;
            }
            
            const res = await fetch('/api/categorias', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ nome })
            });
            
            if (res.ok) {
                document.getElementById('novaCategoria').value = '';
                carregarDados();
                atualizarResumo();
            } else {
                alert('Erro ao adicionar categoria. Ela já existe?');
            }
        }

        function limparFiltros() {
            document.getElementById('mesSelect').value = '';
            document.getElementById('anoSelect').value = '2025';
            carregarDados();
        }

        function formatarMoeda(valor) {
            return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
        }

        async function logout() {
            if (confirm('Tem certeza que deseja sair?')) {
                await fetch('/logout', { method: 'POST' });
                window.location.href = '/login';
            }
        }

        // Funções do modal de senha
        function abrirModalSenha() {
            document.getElementById('modalSenha').classList.remove('hidden');
            document.getElementById('formSenha').reset();
            document.getElementById('erroSenha').classList.add('hidden');
            document.getElementById('sucessoSenha').classList.add('hidden');
        }

        function fecharModalSenha() {
            document.getElementById('modalSenha').classList.add('hidden');
        }


        function selecionarCor(cor) {
            document.getElementById('corConta').value = cor;
            // Remover seleção anterior
            document.querySelectorAll('[onclick^="selecionarCor"]').forEach(btn => {
                btn.classList.remove('ring-4', 'ring-offset-2');
            });
            // Adicionar seleção atual
            event.target.classList.add('ring-4', 'ring-offset-2');
        }

        // Função carregarContas duplicada removida

        // Toggle entre campos de conta corrente e cartão
        function toggleTipoConta() {
            const tipoSelecionado = document.querySelector('input[name="tipo_conta"]:checked').value;
            const camposCorrente = document.getElementById('camposCorrente');
            const camposCartao = document.getElementById('camposCartao');
            
            if (tipoSelecionado === 'corrente') {
                camposCorrente.classList.remove('hidden');
                camposCartao.classList.add('hidden');
            } else {
                camposCorrente.classList.add('hidden');
                camposCartao.classList.remove('hidden');
            }
        }

        async function criarConta() {
            const nome = document.getElementById('nomeConta').value.trim();
            const tipoSelecionado = document.querySelector('input[name="tipo_conta"]:checked').value;
            const cor = document.getElementById('corConta').value;
            
            let dados = { nome, tipo_conta: tipoSelecionado, cor };
            
            if (tipoSelecionado === 'corrente') {
                const saldoStr = document.getElementById('saldoInicial').value.replace(',', '.');
                dados.saldo_atual = parseFloat(saldoStr) || 0;
            } else {
                const limiteStr = document.getElementById('limiteTotal').value.replace(',', '.');
                dados.limite_total = parseFloat(limiteStr) || 0;
                dados.dia_fechamento = parseInt(document.getElementById('diaFechamento').value) || 10;
                dados.dia_vencimento = parseInt(document.getElementById('diaVencimento').value) || 15;
                
                if (dados.limite_total <= 0) {
                    document.getElementById('erroConta').textContent = 'Limite do cartão deve ser maior que zero';
                    document.getElementById('erroConta').classList.remove('hidden');
                    return;
                }
            }
            
            if (!nome) {
                document.getElementById('erroConta').textContent = 'Nome é obrigatório';
                document.getElementById('erroConta').classList.remove('hidden');
                return;
            }
            
            try {
                console.log('Enviando dados:', dados);
                
                const response = await fetch('/api/contas', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(dados)
                });
                
                const result = await response.json();
                
                if (result.success) {
                    document.getElementById('sucessoConta').textContent = result.message;
                    document.getElementById('sucessoConta').classList.remove('hidden');
                    document.getElementById('formConta').reset();
                    toggleTipoConta(); // Reset visual
                carregarContas();
                carregarDados();
                atualizarResumo();
                    setTimeout(() => {
                        document.getElementById('sucessoConta').classList.add('hidden');
                    }, 3000);
                } else {
                    document.getElementById('erroConta').textContent = result.error || 'Erro ao criar conta';
                    document.getElementById('erroConta').classList.remove('hidden');
                }
            } catch (error) {
                console.error('Erro na requisição:', error);
                document.getElementById('erroConta').textContent = 'Erro ao criar conta: ' + error.message;
                document.getElementById('erroConta').classList.remove('hidden');
            }
        }

        async function editarConta(id) {
            console.log('Editar conta:', id);
            
            // Buscar dados da conta
            try {
                const response = await fetch('/api/contas');
                const contas = await response.json();
                const conta = contas.find(c => c.id === id);
                
                if (conta) {
                    // Preencher formulário com dados da conta
                    document.getElementById('nomeConta').value = conta.nome;
                    document.getElementById('saldoInicial').value = conta.saldo_atual;
                    document.getElementById('corConta').value = conta.cor;
                    
                    // Remover event listener anterior e adicionar novo
                    const form = document.getElementById('formConta');
                    const newForm = form.cloneNode(true);
                    form.parentNode.replaceChild(newForm, form);
                    
                    // Adicionar event listener para atualização
                    newForm.addEventListener('submit', async (e) => {
                        e.preventDefault();
                        await atualizarConta(id);
                    });
                    
                    // Atualizar botão
                    const btnCriar = newForm.querySelector('button[type="submit"]');
                    btnCriar.textContent = 'Atualizar Conta';
                    
                    // Scroll para o formulário
                    document.getElementById('nomeConta').scrollIntoView({ behavior: 'smooth' });
                }
            } catch (error) {
                console.error('Erro ao buscar dados da conta:', error);
            }
        }

        async function atualizarConta(id) {
            const nome = document.getElementById('nomeConta').value.trim();
            const saldoStr = document.getElementById('saldoInicial').value.replace(',', '.');
            const saldo = parseFloat(saldoStr) || 0;
            const cor = document.getElementById('corConta').value;
            
            try {
                const response = await fetch(`/api/contas/${id}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ nome, saldo_atual: saldo, cor })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    // Resetar formulário e voltar ao modo de criação
                    resetarFormularioContas();
                    
                    // Recarregar contas
                    carregarContas(); // Atualizar lista no modal
                    carregarDados(); // Atualizar resumo e dropdown de transações
                    atualizarResumo();
                } else {
                    alert('Erro ao atualizar conta: ' + result.error);
                }
            } catch (error) {
                console.error('Erro ao atualizar conta:', error);
                alert('Erro ao atualizar conta');
            }
        }

        function resetarFormularioContas() {
            // Resetar formulário
            document.getElementById('formConta').reset();
            
            // Restaurar event listener original
            const form = document.getElementById('formConta');
            const newForm = form.cloneNode(true);
            form.parentNode.replaceChild(newForm, form);
            
            // Adicionar event listener para criação
            newForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                await criarConta();
            });
            
            // Restaurar botão
            const btnCriar = newForm.querySelector('button[type="submit"]');
            btnCriar.textContent = 'Adicionar Conta';
            
            // Limpar mensagens de erro/sucesso
            document.getElementById('erroConta').classList.add('hidden');
            document.getElementById('sucessoConta').classList.add('hidden');
        }

        async function deletarConta(id) {
            if (confirm('Tem certeza que deseja deletar esta conta?')) {
                try {
                    await fetch(`/api/contas/${id}`, { method: 'DELETE' });
                    carregarContas(); // Atualizar lista no modal
                    carregarDados(); // Atualizar resumo e dropdown de transações
                    atualizarResumo();
                } catch (error) {
                    alert('Erro ao deletar conta');
                }
            }
        }

        async function carregarUsuarios() {
            try {
                const response = await fetch('/api/usuarios');
                const usuarios = await response.json();
                
                const container = document.getElementById('listaUsuarios');
                container.innerHTML = usuarios.map(user => `
                    <div class="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                        <div>
                            <span class="font-semibold text-slate-800">${user.username}</span>
                            <span class="text-sm text-slate-600 ml-2">${user.ativo ? '✅ Ativo' : '❌ Inativo'}</span>
                        </div>
                        <div class="flex gap-2">
                            <button onclick="toggleUsuario(${user.id})" class="px-3 py-1 ${user.ativo ? 'bg-red-600 hover:bg-red-700' : 'bg-green-600 hover:bg-green-700'} text-white rounded text-sm">
                                ${user.ativo ? 'Desativar' : 'Ativar'}
                            </button>
                            <button onclick="deletarUsuario(${user.id})" class="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                                🗑️
                            </button>
                        </div>
                    </div>
                `).join('');
            } catch (error) {
                console.error('Erro ao carregar usuários:', error);
            }
        }

        async function criarUsuario() {
            const username = document.getElementById('novoUsername').value.trim();
            const senha = document.getElementById('novaSenhaUsuario').value;
            
            if (!username || !senha) {
                document.getElementById('erroUsuario').textContent = 'Todos os campos são obrigatórios';
                document.getElementById('erroUsuario').classList.remove('hidden');
                return;
            }
            
            try {
                const response = await fetch('/api/usuarios', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ username, senha })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    document.getElementById('sucessoUsuario').textContent = 'Usuário criado com sucesso!';
                    document.getElementById('sucessoUsuario').classList.remove('hidden');
                    document.getElementById('formUsuario').reset();
                    carregarUsuarios();
                } else {
                    document.getElementById('erroUsuario').textContent = result.error || 'Erro ao criar usuário';
                    document.getElementById('erroUsuario').classList.remove('hidden');
                }
            } catch (error) {
                document.getElementById('erroUsuario').textContent = 'Erro ao criar usuário';
                document.getElementById('erroUsuario').classList.remove('hidden');
            }
        }

        async function toggleUsuario(id) {
            try {
                await fetch(`/api/usuarios/${id}/toggle`, { method: 'POST' });
                carregarUsuarios();
            } catch (error) {
                alert('Erro ao alterar status do usuário');
            }
        }

        async function deletarUsuario(id) {
            if (confirm('Tem certeza que deseja deletar este usuário?')) {
                try {
                    await fetch(`/api/usuarios/${id}`, { method: 'DELETE' });
                    carregarUsuarios();
                } catch (error) {
                    alert('Erro ao deletar usuário');
                }
            }
        }

        async function alterarSenha() {
            const senhaAtual = document.getElementById('senhaAtual').value;
            const novaSenha = document.getElementById('novaSenha').value;
            const confirmarSenha = document.getElementById('confirmarSenha').value;
            
            // Limpar mensagens anteriores
            document.getElementById('erroSenha').classList.add('hidden');
            document.getElementById('sucessoSenha').classList.add('hidden');
            
            if (!senhaAtual || !novaSenha || !confirmarSenha) {
                document.getElementById('erroSenha').textContent = 'Todos os campos são obrigatórios';
                document.getElementById('erroSenha').classList.remove('hidden');
                return;
            }
            
            if (novaSenha !== confirmarSenha) {
                document.getElementById('erroSenha').textContent = 'Nova senha e confirmação não coincidem';
                document.getElementById('erroSenha').classList.remove('hidden');
                return;
            }
            
            if (novaSenha.length < 6) {
                document.getElementById('erroSenha').textContent = 'Nova senha deve ter pelo menos 6 caracteres';
                document.getElementById('erroSenha').classList.remove('hidden');
                return;
            }
            
            try {
                const response = await fetch('/api/change-password', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        senha_atual: senhaAtual,
                        nova_senha: novaSenha,
                        confirmar_senha: confirmarSenha
                    })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    document.getElementById('sucessoSenha').textContent = result.message;
                    document.getElementById('sucessoSenha').classList.remove('hidden');
                    document.getElementById('formSenha').reset();
                    setTimeout(() => {
                        fecharModalSenha();
                    }, 2000);
                } else {
                    document.getElementById('erroSenha').textContent = result.error;
                    document.getElementById('erroSenha').classList.remove('hidden');
                }
            } catch (error) {
                document.getElementById('erroSenha').textContent = 'Erro ao alterar senha';
                document.getElementById('erroSenha').classList.remove('hidden');
            }
        }

        // Submeter formulário
        document.getElementById('formTransacao').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const isParcelamento = document.getElementById('is_parcelamento').checked;
            const dados = {
                tipo: document.getElementById('tipo').value,
                descricao: document.getElementById('descricao').value.trim(),
                valor: parseFloat(document.getElementById('valor').value),
                categoria: document.getElementById('categoria').value,
                conta_id: parseInt(document.getElementById('conta').value),
                pago: document.getElementById('pago').checked,
                mes: parseInt(document.getElementById('mesTransacao').value),
                ano: parseInt(document.getElementById('anoTransacao').value),
                is_parcelamento: isParcelamento,
                total_parcelas: isParcelamento ? parseInt(document.getElementById('total_parcelas').value) : 1,
                valor_total: isParcelamento ? parseFloat(document.getElementById('valor_total').value) : parseFloat(document.getElementById('valor').value)
            };
            
            const res = await fetch('/api/transacoes', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(dados)
            });
            
            if (res.ok) {
                // Limpar formulário
                document.getElementById('formTransacao').reset();
                document.getElementById('mesTransacao').value = hoje.getMonth() + 1;
                document.getElementById('anoTransacao').value = hoje.getFullYear();
                document.getElementById('parcelamento_fields').classList.add('hidden');
                carregarDados();
                atualizarResumo();
            } else {
                alert('Erro ao adicionar transação!');
            }
        });

        // Event listener para formulário de contas
        document.getElementById('formConta').addEventListener('submit', async (e) => {
            try {
                e.preventDefault();
                await criarConta();
            } catch (error) {
                console.error('Erro no formulário de contas:', error);
            }
        });

        // Variáveis globais para gráficos
        let chartCategorias = null;
        let chartMensal = null;
        let chartTypeCategoria = 'pie';
        let chartTypeMensal = 'bar';

        // Função para alternar tipo de gráfico
        function toggleChartType(tipo) {
            if (tipo === 'categoria') {
                chartTypeCategoria = chartTypeCategoria === 'pie' ? 'doughnut' : 'pie';
                criarGraficoCategorias();
            } else if (tipo === 'mensal') {
                chartTypeMensal = chartTypeMensal === 'bar' ? 'line' : 'bar';
                criarGraficoMensal();
            }
        }

        // Função para criar gráfico de categorias
        async function criarGraficoCategorias() {
            const ctx = document.getElementById('chartCategorias').getContext('2d');
            
            // Destruir gráfico anterior se existir
            if (chartCategorias) {
                chartCategorias.destroy();
            }

            try {
                const mes = document.getElementById('mesSelect').value;
                const ano = document.getElementById('anoSelect').value;
                
                const response = await fetch(`/api/graficos/categorias?mes=${mes}&ano=${ano}`);
                const dados = await response.json();

                const cores = [
                    '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', 
                    '#F97316', '#06B6D4', '#EC4899', '#84CC16', '#F43F5E'
                ];

                chartCategorias = new Chart(ctx, {
                    type: chartTypeCategoria,
                    data: {
                        labels: dados.labels,
                        datasets: [{
                            data: dados.values,
                            backgroundColor: cores.slice(0, dados.labels.length),
                            borderColor: cores.slice(0, dados.labels.length),
                            borderWidth: 2
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {
                            legend: {
                                position: 'bottom',
                                labels: {
                                    padding: 20,
                                    usePointStyle: true
                                }
                            },
                            tooltip: {
                                callbacks: {
                                    label: function(context) {
                                        const valor = context.parsed;
                                        const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                        const percentual = ((valor / total) * 100).toFixed(1);
                                        return `${context.label}: R$ ${valor.toFixed(2)} (${percentual}%)`;
                                    }
                                }
                            }
                        }
                    }
                });
            } catch (error) {
                console.error('Erro ao carregar gráfico de categorias:', error);
            }
        }

        // Função para carregar comparativo
        async function carregarComparativo() {
            try {
                const mes = document.getElementById('mesSelect').value;
                const ano = document.getElementById('anoSelect').value;
                
                const response = await fetch(`/api/graficos/comparativo?mes=${mes}&ano=${ano}`);
                const dados = await response.json();
                
                const container = document.getElementById('comparativoCards');
                
                // Calcular variações
                const variacaoReceitas = calcularVariacao(dados.atual.receitas, dados.anterior.receitas);
                const variacaoDespesas = calcularVariacao(dados.atual.despesas, dados.anterior.despesas);
                const variacaoEconomia = calcularVariacao(dados.atual.receitas - dados.atual.despesas, dados.anterior.receitas - dados.anterior.despesas);
                
                container.innerHTML = `
                    <div class="bg-gradient-to-r from-green-50 to-green-100 rounded-lg p-6 border-2 border-green-200">
                        <div class="flex items-center justify-between mb-4">
                            <h4 class="text-lg font-semibold text-green-800">💰 Receitas</h4>
                            <div class="flex items-center gap-2">
                                <span class="text-2xl">${variacaoReceitas.icone}</span>
                                <span class="text-sm font-medium ${variacaoReceitas.cor}">${variacaoReceitas.percentual}</span>
                            </div>
                        </div>
                        <div class="space-y-2">
                            <div class="flex justify-between items-center">
                                <span class="text-sm text-green-600">Este mês:</span>
                                <span class="font-bold text-green-700">${formatarMoeda(dados.atual.receitas)}</span>
                            </div>
                            <div class="flex justify-between items-center">
                                <span class="text-sm text-green-600">Mês anterior:</span>
                                <span class="font-medium text-green-600">${formatarMoeda(dados.anterior.receitas)}</span>
                            </div>
                            <div class="flex justify-between items-center pt-2 border-t border-green-200">
                                <span class="text-sm font-medium text-green-700">Diferença:</span>
                                <span class="font-bold ${variacaoReceitas.cor}">${variacaoReceitas.diferenca}</span>
                            </div>
                        </div>
                    </div>
                    
                    <div class="bg-gradient-to-r from-red-50 to-red-100 rounded-lg p-6 border-2 border-red-200">
                        <div class="flex items-center justify-between mb-4">
                            <h4 class="text-lg font-semibold text-red-800">💸 Despesas</h4>
                            <div class="flex items-center gap-2">
                                <span class="text-2xl">${variacaoDespesas.icone}</span>
                                <span class="text-sm font-medium ${variacaoDespesas.cor}">${variacaoDespesas.percentual}</span>
                            </div>
                        </div>
                        <div class="space-y-2">
                            <div class="flex justify-between items-center">
                                <span class="text-sm text-red-600">Este mês:</span>
                                <span class="font-bold text-red-700">${formatarMoeda(dados.atual.despesas)}</span>
                            </div>
                            <div class="flex justify-between items-center">
                                <span class="text-sm text-red-600">Mês anterior:</span>
                                <span class="font-medium text-red-600">${formatarMoeda(dados.anterior.despesas)}</span>
                            </div>
                            <div class="flex justify-between items-center pt-2 border-t border-red-200">
                                <span class="text-sm font-medium text-red-700">Diferença:</span>
                                <span class="font-bold ${variacaoDespesas.cor}">${variacaoDespesas.diferenca}</span>
                            </div>
                        </div>
                    </div>
                    
                    <div class="bg-gradient-to-r from-blue-50 to-blue-100 rounded-lg p-6 border-2 border-blue-200">
                        <div class="flex items-center justify-between mb-4">
                            <h4 class="text-lg font-semibold text-blue-800">📊 Economia</h4>
                            <div class="flex items-center gap-2">
                                <span class="text-2xl">${variacaoEconomia.icone}</span>
                                <span class="text-sm font-medium ${variacaoEconomia.cor}">${variacaoEconomia.percentual}</span>
                            </div>
                        </div>
                        <div class="space-y-2">
                            <div class="flex justify-between items-center">
                                <span class="text-sm text-blue-600">Este mês:</span>
                                <span class="font-bold text-blue-700">${formatarMoeda(dados.atual.receitas - dados.atual.despesas)}</span>
                            </div>
                            <div class="flex justify-between items-center">
                                <span class="text-sm text-blue-600">Mês anterior:</span>
                                <span class="font-medium text-blue-600">${formatarMoeda(dados.anterior.receitas - dados.anterior.despesas)}</span>
                            </div>
                            <div class="flex justify-between items-center pt-2 border-t border-blue-200">
                                <span class="text-sm font-medium text-blue-700">Diferença:</span>
                                <span class="font-bold ${variacaoEconomia.cor}">${variacaoEconomia.diferenca}</span>
                            </div>
                        </div>
                    </div>
                `;
            } catch (error) {
                console.error('Erro ao carregar comparativo:', error);
            }
        }

        // Função para calcular variação
        function calcularVariacao(atual, anterior) {
            if (anterior === 0) {
                return {
                    percentual: 'N/A',
                    diferenca: formatarMoeda(atual),
                    icone: '📊',
                    cor: 'text-gray-600'
                };
            }
            
            const variacao = ((atual - anterior) / anterior) * 100;
            const diferenca = atual - anterior;
            
            let icone, cor;
            if (variacao > 0) {
                icone = '📈';
                cor = 'text-green-600';
            } else if (variacao < 0) {
                icone = '📉';
                cor = 'text-red-600';
            } else {
                icone = '➡️';
                cor = 'text-gray-600';
            }
            
            return {
                percentual: `${variacao > 0 ? '+' : ''}${variacao.toFixed(1)}%`,
                diferenca: `${variacao > 0 ? '+' : ''}${formatarMoeda(diferenca)}`,
                icone,
                cor
            };
        }

        // Função para criar gráfico mensal
        async function criarGraficoMensal() {
            const ctx = document.getElementById('chartMensal').getContext('2d');
            
            // Destruir gráfico anterior se existir
            if (chartMensal) {
                chartMensal.destroy();
            }

            try {
                const ano = document.getElementById('anoSelect').value;
                
                const response = await fetch(`/api/graficos/mensal?ano=${ano}`);
                const dados = await response.json();

                chartMensal = new Chart(ctx, {
                    type: chartTypeMensal,
                    data: {
                        labels: dados.labels,
                        datasets: [
                            {
                                label: 'Receitas',
                                data: dados.receitas,
                                backgroundColor: 'rgba(16, 185, 129, 0.2)',
                                borderColor: '#10B981',
                                borderWidth: 2,
                                tension: 0.4
                            },
                            {
                                label: 'Despesas',
                                data: dados.despesas,
                                backgroundColor: 'rgba(239, 68, 68, 0.2)',
                                borderColor: '#EF4444',
                                borderWidth: 2,
                                tension: 0.4
                            }
                        ]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {
                            legend: {
                                position: 'top',
                                labels: {
                                    padding: 20,
                                    usePointStyle: true
                                }
                            },
                            tooltip: {
                                callbacks: {
                                    label: function(context) {
                                        return `${context.dataset.label}: R$ ${context.parsed.y.toFixed(2)}`;
                                    }
                                }
                            }
                        },
                        scales: {
                            y: {
                                beginAtZero: true,
                                ticks: {
                                    callback: function(value) {
                                        return 'R$ ' + value.toFixed(2);
                                    }
                                }
                            }
                        }
                    }
                });
            } catch (error) {
                console.error('Erro ao carregar gráfico mensal:', error);
            }
        }

        // Funções do modal de metas
        function abrirModalMetas() {
            document.getElementById('modalMetas').classList.remove('hidden');
            document.getElementById('formMeta').reset();
            document.getElementById('erroMeta').classList.add('hidden');
            document.getElementById('sucessoMeta').classList.add('hidden');
            carregarListaMetas();
        }

        function fecharModalMetas() {
            document.getElementById('modalMetas').classList.add('hidden');
        }

        // Função para carregar metas
        async function carregarMetas() {
            try {
                const response = await fetch('/api/metas');
                const metas = await response.json();
                
                const container = document.getElementById('metasContainer');
                
                if (metas.length === 0) {
                    container.innerHTML = `
                        <div class="col-span-full text-center py-8">
                            <div class="text-6xl mb-4">🎯</div>
                            <h3 class="text-lg font-semibold text-slate-600 mb-2">Nenhuma meta criada</h3>
                            <p class="text-slate-500 mb-4">Crie sua primeira meta de economia!</p>
                            <button onclick="abrirModalMetas()" class="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors">
                                ➕ Criar Meta
                            </button>
                        </div>
                    `;
                    return;
                }
                
                container.innerHTML = metas.map(meta => {
                    const progresso = (meta.valor_atual / meta.valor_alvo) * 100;
                    const diasRestantes = Math.ceil((new Date(meta.data_limite) - new Date()) / (1000 * 60 * 60 * 24));
                    const status = progresso >= 100 ? 'concluida' : diasRestantes < 0 ? 'atrasada' : 'ativa';
                    
                    let statusClass, statusIcon, statusText;
                    if (status === 'concluida') {
                        statusClass = 'bg-green-100 border-green-300';
                        statusIcon = '🎉';
                        statusText = 'Concluída';
                    } else if (status === 'atrasada') {
                        statusClass = 'bg-red-100 border-red-300';
                        statusIcon = '⚠️';
                        statusText = 'Atrasada';
                    } else {
                        statusClass = 'bg-blue-100 border-blue-300';
                        statusIcon = '🎯';
                        statusText = 'Ativa';
                    }
                    
                    return `
                        <div class="bg-white rounded-lg shadow-md p-6 border-2 ${statusClass} hover:shadow-lg transition-shadow">
                            <div class="flex items-start justify-between mb-4">
                                <div class="flex-1">
                                    <h4 class="text-lg font-semibold text-slate-800 mb-1">${meta.nome}</h4>
                                    <p class="text-sm text-slate-600">${meta.categoria}</p>
                                </div>
                                <div class="flex items-center gap-2">
                                    <span class="text-2xl">${statusIcon}</span>
                                    <span class="text-xs px-2 py-1 bg-white rounded-full text-slate-600">${statusText}</span>
                                </div>
                            </div>
                            
                            <div class="mb-4">
                                <div class="flex justify-between text-sm text-slate-600 mb-2">
                                    <span>Progresso</span>
                                    <span>${progresso.toFixed(1)}%</span>
                                </div>
                                <div class="w-full bg-slate-200 rounded-full h-3">
                                    <div class="bg-gradient-to-r from-purple-500 to-purple-600 h-3 rounded-full transition-all duration-300" 
                                         style="width: ${Math.min(progresso, 100)}%"></div>
                                </div>
                            </div>
                            
                            <div class="space-y-2 text-sm">
                                <div class="flex justify-between">
                                    <span class="text-slate-600">Valor atual:</span>
                                    <span class="font-semibold text-slate-800">${formatarMoeda(meta.valor_atual)}</span>
                                </div>
                                <div class="flex justify-between">
                                    <span class="text-slate-600">Valor alvo:</span>
                                    <span class="font-semibold text-slate-800">${formatarMoeda(meta.valor_alvo)}</span>
                                </div>
                                <div class="flex justify-between">
                                    <span class="text-slate-600">Restante:</span>
                                    <span class="font-semibold text-purple-600">${formatarMoeda(meta.valor_alvo - meta.valor_atual)}</span>
                                </div>
                                <div class="flex justify-between">
                                    <span class="text-slate-600">Data limite:</span>
                                    <span class="font-medium text-slate-800">${new Date(meta.data_limite).toLocaleDateString('pt-BR')}</span>
                                </div>
                                ${diasRestantes > 0 ? `
                                    <div class="flex justify-between">
                                        <span class="text-slate-600">Dias restantes:</span>
                                        <span class="font-medium text-blue-600">${diasRestantes} dias</span>
                                    </div>
                                ` : ''}
                            </div>
                            
                            <div class="flex gap-2 mt-4">
                                <button onclick="editarMeta(${meta.id})" class="flex-1 px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm">
                                    ✏️ Editar
                                </button>
                                <button onclick="deletarMeta(${meta.id})" class="px-3 py-2 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                                    🗑️
                                </button>
                            </div>
                        </div>
                    `;
                }).join('');
            } catch (error) {
                console.error('Erro ao carregar metas:', error);
            }
        }

        // Função para carregar lista de metas no modal
        async function carregarListaMetas() {
            try {
                const response = await fetch('/api/metas');
                const metas = await response.json();
                
                const container = document.getElementById('listaMetas');
                container.innerHTML = metas.map(meta => `
                    <div class="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                        <div class="flex-1">
                            <span class="font-semibold text-slate-800">${meta.nome}</span>
                            <span class="text-sm text-slate-600 ml-2">${formatarMoeda(meta.valor_atual)} / ${formatarMoeda(meta.valor_alvo)}</span>
                        </div>
                        <div class="flex gap-2">
                            <button onclick="editarMeta(${meta.id})" class="px-3 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm">
                                ✏️
                            </button>
                            <button onclick="deletarMeta(${meta.id})" class="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                                🗑️
                            </button>
                        </div>
                    </div>
                `).join('');
            } catch (error) {
                console.error('Erro ao carregar lista de metas:', error);
            }
        }

        // Função para criar meta
        async function criarMeta() {
            const nome = document.getElementById('nomeMeta').value.trim();
            const valorAlvo = parseFloat(document.getElementById('valorAlvo').value);
            const dataLimite = document.getElementById('dataLimite').value;
            const categoria = document.getElementById('categoriaMeta').value;
            const descricao = document.getElementById('descricaoMeta').value.trim();
            
            if (!nome || !valorAlvo || !dataLimite) {
                document.getElementById('erroMeta').textContent = 'Nome, valor alvo e data limite são obrigatórios';
                document.getElementById('erroMeta').classList.remove('hidden');
                return;
            }
            
            if (valorAlvo <= 0) {
                document.getElementById('erroMeta').textContent = 'Valor alvo deve ser maior que zero';
                document.getElementById('erroMeta').classList.remove('hidden');
                return;
            }
            
            try {
                const response = await fetch('/api/metas', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        nome,
                        valor_alvo: valorAlvo,
                        data_limite: dataLimite,
                        categoria,
                        descricao
                    })
                });
                
                const result = await response.json();
                
                if (result.success) {
                    document.getElementById('sucessoMeta').textContent = 'Meta criada com sucesso!';
                    document.getElementById('sucessoMeta').classList.remove('hidden');
                    document.getElementById('formMeta').reset();
                    carregarListaMetas();
                    carregarMetas();
                } else {
                    document.getElementById('erroMeta').textContent = result.error || 'Erro ao criar meta';
                    document.getElementById('erroMeta').classList.remove('hidden');
                }
            } catch (error) {
                document.getElementById('erroMeta').textContent = 'Erro ao criar meta';
                document.getElementById('erroMeta').classList.remove('hidden');
            }
        }

        // Event listener para formulário de metas
        document.getElementById('formMeta').addEventListener('submit', async (e) => {
            try {
                e.preventDefault();
                await criarMeta();
            } catch (error) {
                console.error('Erro no formulário de metas:', error);
            }
        });

        // Tratamento global de erros
        window.addEventListener('error', (event) => {
            console.error('Erro global:', event.error);
        });
        
        window.addEventListener('unhandledrejection', (event) => {
            console.error('Promise rejeitada:', event.reason);
        });

        // Carregar nome do usuário
        async function carregarNomeUsuario() {
            try {
                const response = await fetch('/api/user-info');
                if (response.ok) {
                    const data = await response.json();
                    document.getElementById('usernameDisplay').textContent = data.username;
                    
                    // Mostrar botão admin apenas para admin
                    if (data.username === 'admin') {
                        document.getElementById('btnAdmin').classList.remove('hidden');
                    }
                }
            } catch (error) {
                console.error('Erro ao carregar nome do usuário:', error);
            }
        }

        // ===== FUNÇÕES BÁSICAS =====
        
        // Função para atualizar resumo quando houver mudanças
        function atualizarResumo() {
            // Se estivermos na aba de resumo, recarregar
            if (document.getElementById('content-resumo').classList.contains('active')) {
                carregarResumo();
            }
        }
        
        // Função toggleDarkMode removida - já existe uma versão mais completa acima

        // Função logout removida - já existe uma versão acima

        async function adicionarCategoria() {
            const nome = document.getElementById('novaCategoria').value.trim();
            if (!nome) return alert('Digite o nome!');
            
            const res = await fetch('/api/categorias', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({nome})
            });
            
            if (res.ok) {
                document.getElementById('novaCategoria').value = '';
                carregarDados();
            } else {
                alert('Erro!');
            }
        }

        // ===== FUNÇÕES DO SISTEMA DE ABAS =====
        
        // Função para trocar de aba
        function switchTab(tabName) {
            // Remover active de todos os botões e conteúdos
            document.querySelectorAll('.tab-button').forEach(btn => {
                btn.classList.remove('active');
            });
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            
            // Adicionar active no botão e conteúdo selecionado
            document.getElementById(`tab-${tabName}`).classList.add('active');
            document.getElementById(`content-${tabName}`).classList.add('active');
            
            // Carregar dados específicos da aba
            if (tabName === 'resumo') {
                carregarResumo();
            } else if (tabName === 'investimentos') {
                carregarInvestimentos();
            } else if (tabName === 'relatorios') {
                carregarComparativo();
                criarGraficoCategorias();
                criarGraficoMensal();
                carregarMetas();
            }
        }

        // Função para carregar dados do resumo
        async function carregarResumo() {
            try {
                const res = await fetch('/api/resumo');
                const resumo = await res.json();
                
                // Atualizar cards do resumo
                document.getElementById('resumo-totalReceitas').textContent = formatarMoeda(resumo.receitas);
                document.getElementById('resumo-totalDespesas').textContent = formatarMoeda(resumo.despesas);
                document.getElementById('resumo-totalEconomia').textContent = formatarMoeda(resumo.economia);
                document.getElementById('resumo-saldoAtual').textContent = formatarMoeda(resumo.saldo);
                
                // Dashboard de contas (resumido)
                const containerResumo = document.getElementById('resumo-dashboardContas');
                if (resumo.contas && resumo.contas.length > 0) {
                    containerResumo.innerHTML = resumo.contas.slice(0, 4).map(conta => `
                        <div class="bg-white p-4 rounded-lg border-2 shadow-sm hover:shadow-md transition-shadow">
                            <div class="flex items-center justify-between mb-2">
                                <h4 class="font-semibold text-slate-800 text-sm">${conta.nome}</h4>
                                <div class="w-3 h-3 rounded-full" style="background-color: ${conta.cor}"></div>
                            </div>
                            <p class="text-xl font-bold ${conta.saldo_atual >= 0 ? 'text-green-600' : 'text-red-600'}">
                                ${formatarMoeda(conta.saldo_atual)}
                            </p>
                        </div>
                    `).join('');
                }
                
                // Últimas 5 transações
                const resTransacoes = await fetch('/api/transacoes');
                const transacoes = await resTransacoes.json();
                const ultimas = transacoes.slice(0, 5);
                
                const containerTransacoes = document.getElementById('resumo-ultimasTransacoes');
                if (ultimas.length > 0) {
                    containerTransacoes.innerHTML = ultimas.map(t => `
                        <div class="flex items-center justify-between p-3 rounded-lg ${t.tipo === 'receita' ? 'bg-green-50' : 'bg-red-50'} border">
                            <div class="flex-1">
                                <span class="font-semibold text-slate-800 text-sm">${t.descricao}</span>
                                <span class="text-xs px-2 py-1 bg-slate-200 text-slate-700 rounded-full ml-2">${t.categoria}</span>
                            </div>
                            <span class="font-bold ${t.tipo === 'receita' ? 'text-green-700' : 'text-red-700'}">
                                ${formatarMoeda(t.valor)}
                            </span>
                        </div>
                    `).join('');
                } else {
                    containerTransacoes.innerHTML = '<p class="text-slate-400 text-center py-4">Nenhuma transação</p>';
                }
                
                // Gráfico de categorias (resumo)
                criarGraficoResumo();
            } catch (error) {
                console.error('Erro ao carregar resumo:', error);
            }
        }

        // Criar gráfico do resumo
        let chartResumo = null;
        async function criarGraficoResumo() {
            const ctx = document.getElementById('resumo-chartCategorias');
            if (!ctx) return;
            
            if (chartResumo) {
                chartResumo.destroy();
            }

            try {
                const mes = new Date().getMonth() + 1;
                const ano = new Date().getFullYear();
                
                const response = await fetch(`/api/graficos/categorias?mes=${mes}&ano=${ano}`);
                const dados = await response.json();

                const cores = [
                    '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', 
                    '#F97316', '#06B6D4', '#EC4899', '#84CC16', '#F43F5E'
                ];

                chartResumo = new Chart(ctx.getContext('2d'), {
                    type: 'pie',
                    data: {
                        labels: dados.labels,
                        datasets: [{
                            data: dados.values,
                            backgroundColor: cores.slice(0, dados.labels.length),
                            borderColor: cores.slice(0, dados.labels.length),
                            borderWidth: 2
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        plugins: {
                            legend: {
                                position: 'bottom',
                                labels: {
                                    padding: 15,
                                    usePointStyle: true,
                                    font: { size: 11 }
                                }
                            },
                            tooltip: {
                                callbacks: {
                                    label: function(context) {
                                        const valor = context.parsed;
                                        const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                        const percentual = ((valor / total) * 100).toFixed(1);
                                        return `${context.label}: R$ ${valor.toFixed(2)} (${percentual}%)`;
                                    }
                                }
                            }
                        }
                    }
                });
            } catch (error) {
                console.error('Erro ao carregar gráfico de categorias:', error);
            }
        }

        // ===== FIM DAS FUNÇÕES DE ABAS =====

        // Carregar dados ao iniciar (assumindo que usuário está logado)
        // Carregar aba inicial (resumo)
        carregarResumo();
        
        // Carregar dados da aba de contas
        carregarDados();
        carregarNomeUsuario();
        
        // Garantir que as contas sejam carregadas no dropdown de transações
        setTimeout(() => {
            carregarContas();
        }, 100);

        // ============ INVESTIMENTOS ============

        async function carregarInvestimentos() {
            const [resResumo, resLista] = await Promise.all([
                fetch('/api/investimentos/resumo'),
                fetch('/api/investimentos')
            ]);
            
            const resumo = await resResumo.json();
            const lista = await resLista.json();
            
            // Cards resumo
            document.getElementById('inv-totalInvestido').textContent = formatarMoeda(resumo.total_investido);
            document.getElementById('inv-totalAtual').textContent = formatarMoeda(resumo.total_atual);
            document.getElementById('inv-rendimento').textContent = formatarMoeda(resumo.rendimento);
            document.getElementById('inv-percentual').textContent = resumo.percentual.toFixed(2) + '%';
            
            // Lista
            const container = document.getElementById('listaInvestimentos');
            if (lista.length === 0) {
                container.innerHTML = '<p class="text-center text-slate-400 py-8">Nenhum investimento cadastrado</p>';
                return;
            }
            
            container.innerHTML = lista.map(inv => `
                <div class="bg-white rounded-lg shadow-lg p-6 border-2 hover:shadow-xl transition-shadow">
                    <div class="flex justify-between items-start mb-4">
                        <div>
                            <h4 class="text-lg font-bold text-slate-800">${inv.nome}</h4>
                            <p class="text-sm text-slate-600">${getTipoLabel(inv.tipo)}</p>
                            ${inv.instituicao ? `<p class="text-xs text-slate-500">${inv.instituicao}</p>` : ''}
                        </div>
                        <div class="flex gap-2">
                            <button onclick="deletarInvestimento(${inv.id})" class="px-3 py-1 bg-red-600 text-white rounded text-sm hover:bg-red-700">
                                🗑️
                            </button>
                        </div>
                    </div>
                    <div class="grid grid-cols-3 gap-4 text-sm">
                        <div>
                            <p class="text-slate-600">Investido</p>
                            <p class="font-bold text-slate-800">${formatarMoeda(inv.valor_investido)}</p>
                        </div>
                        <div>
                            <p class="text-slate-600">Atual</p>
                            <p class="font-bold text-blue-600">${formatarMoeda(inv.valor_atual)}</p>
                        </div>
                        <div>
                            <p class="text-slate-600">Rendimento</p>
                            <p class="font-bold ${inv.rendimento >= 0 ? 'text-green-600' : 'text-red-600'}">
                                ${formatarMoeda(inv.rendimento)} <span class="text-xs">(${inv.percentual.toFixed(2)}%)</span>
                            </p>
                        </div>
                    </div>
                    ${inv.observacoes ? `<p class="text-xs text-slate-500 mt-3 pt-3 border-t">${inv.observacoes}</p>` : ''}
                </div>
            `).join('');
        }

        function getTipoLabel(tipo) {
            const tipos = {
                'renda_fixa': '🏦 Renda Fixa',
                'acoes': '📈 Ações',
                'fundos': '🏠 Fundos Imobiliários',
                'cripto': '₿ Criptomoedas'
            };
            return tipos[tipo] || tipo;
        }

        // Form submit
        document.getElementById('formInvestimento').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const dados = {
                nome: document.getElementById('inv-nome').value,
                tipo: document.getElementById('inv-tipo').value,
                valor_investido: parseFloat(document.getElementById('inv-valorInvestido').value),
                valor_atual: parseFloat(document.getElementById('inv-valorAtual').value),
                data_investimento: document.getElementById('inv-data').value,
                instituicao: document.getElementById('inv-instituicao').value || null,
                observacoes: document.getElementById('inv-obs').value || null
            };
            
            const res = await fetch('/api/investimentos', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(dados)
            });
            
            if (res.ok) {
                document.getElementById('formInvestimento').reset();
                carregarInvestimentos();
                alert('✅ Investimento adicionado!');
            } else {
                alert('❌ Erro ao adicionar');
            }
        });

        async function deletarInvestimento(id) {
            if (confirm('🗑️ Deletar este investimento?')) {
                await fetch(`/api/investimentos/${id}`, {method: 'DELETE'});
                carregarInvestimentos();
            }
        }

    </script>
    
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
                            Comparativo Mensal
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">✓</span>
                            Múltiplas Contas
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">✓</span>
                            Modo Noturno
                        </li>
                    </ul>
                </div>

                <!-- Tecnologias -->
                <div class="footer-item">
                    <h4 class="text-lg font-semibold mb-4">⚡ Tecnologias</h4>
                    <ul class="space-y-2 text-sm text-slate-300">
                        <li class="flex items-center gap-2">
                            <span class="text-blue-400">🐍</span>
                            Python Flask
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-yellow-400">🗄️</span>
                            SQLite Database
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-cyan-400">🎨</span>
                            Tailwind CSS
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-green-400">📊</span>
                            Chart.js
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-purple-400">🔒</span>
                            Criptografia SHA-256
                        </li>
                        <li class="flex items-center gap-2">
                            <span class="text-red-400">🚀</span>
                            Deploy Automático
                        </li>
                    </ul>
                </div>
            </div>

            <!-- Linha Divisória -->
            <div class="border-t border-slate-700 pt-8">
                <div class="flex flex-col md:flex-row items-center justify-between gap-4">
                    <!-- Copyright -->
                    <div class="text-slate-400 text-sm">
                        <p>© 2025 <strong class="text-white">Meu Bolso</strong> - Sistema de Controle Financeiro</p>
                        <p class="mt-1">Desenvolvido por <strong class="text-blue-400">Alexandre Arnoni</strong></p>
                    </div>

                    <!-- Status e Versão -->
                    <div class="flex items-center gap-6 text-sm text-slate-400">
                        <div class="flex items-center gap-2">
                            <div class="w-2 h-2 bg-green-400 rounded-full pulse-animation"></div>
                            <span>Sistema Online</span>
                        </div>
                        <div class="flex items-center gap-2">
                            <span>🔒</span>
                            <span>Conexão Segura</span>
                        </div>
                        <div class="flex items-center gap-2">
                            <span>📱</span>
                            <span>Responsivo</span>
                        </div>
                        <div class="flex items-center gap-2">
                            <span>⚡</span>
                            <span>v2.0.0</span>
                        </div>
                    </div>
                </div>

                <!-- Links Úteis -->
                <div class="mt-6 pt-6 border-t border-slate-700">
                    <div class="flex flex-wrap justify-center gap-6 text-sm text-slate-400">
                        <a href="#" class="hover:text-white transition-colors">📋 Documentação</a>
                        <a href="#" class="hover:text-white transition-colors">🆘 Suporte</a>
                        <a href="#" class="hover:text-white transition-colors">🔒 Privacidade</a>
                        <a href="#" class="hover:text-white transition-colors">📄 Termos de Uso</a>
                        <a href="#" class="hover:text-white transition-colors">🐛 Reportar Bug</a>
                        <a href="#" class="hover:text-white transition-colors">💡 Sugestões</a>
                    </div>
                </div>

                <!-- Badges de Qualidade -->
                <div class="mt-6 flex flex-wrap justify-center gap-4">
                    <div class="px-3 py-1 bg-green-900 text-green-300 rounded-full text-xs font-medium badge-hover">
                        ✅ 99.9% Uptime
                    </div>
                    <div class="px-3 py-1 bg-blue-900 text-blue-300 rounded-full text-xs font-medium badge-hover">
                        🔒 SSL Seguro
                    </div>
                    <div class="px-3 py-1 bg-purple-900 text-purple-300 rounded-full text-xs font-medium badge-hover">
                        🚀 Performance Otimizada
                    </div>
                    <div class="px-3 py-1 bg-yellow-900 text-yellow-300 rounded-full text-xs font-medium badge-hover">
                        📱 Mobile First
                    </div>
                </div>
            </div>
        </div>
    </footer>
</body>
</html>
'''

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        action = request.form.get('action', 'login')
        
        if action == 'login':
            # Login normal
            username = request.form.get('username')
            password = request.form.get('password')
            
            # Verificar credenciais no banco
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT username, password_hash FROM usuarios WHERE username = ? AND ativo = 1', (username,))
                user = cursor.fetchone()
                
                if user and verify_password(password, user[1]):
                    # Login bem-sucedido
                    session['user_id'] = username
                    update_last_login(username)
                    
                    # ✨ AUTO-CRIAR DADOS PADRÃO (se necessário)
                    # Verificação rápida (~1-2ms) que protege contra casos extremos
                    with get_db() as conn:
                        cursor = conn.cursor()
                        
                        # Verificar se tem categorias
                        cursor.execute('SELECT COUNT(*) FROM categorias WHERE user_id = ?', (username,))
                        qtd_categorias = cursor.fetchone()[0]
                        
                        # Só cria se realmente não tiver (caso raro após rodar o script)
                        if qtd_categorias == 0:
                            print(f"✨ Auto-criando dados padrão para {username}")
                            criar_dados_padrao_usuario(username, conn)
                    
                    return redirect(url_for('index'))
                
                # Login falhado
                return render_template_string(LOGIN_TEMPLATE, error="Usuário ou senha inválidos"), 401
        
        elif action == 'register':
            # Cadastro de novo usuário
            username = request.form.get('new_username')
            email = request.form.get('new_email')
            password = request.form.get('new_password')
            confirm_password = request.form.get('confirm_password')
            
            # Validações
            if not username or not password or not confirm_password:
                return render_template_string(LOGIN_TEMPLATE), 400
            
            if password != confirm_password:
                return render_template_string(LOGIN_TEMPLATE), 400
            
            if len(password) < 6:
                return render_template_string(LOGIN_TEMPLATE), 400
            
            # Validação de email
            if not email or '@' not in email:
                return render_template_string(LOGIN_TEMPLATE), 400
            
            try:
                with get_db() as conn:
                    cursor = conn.cursor()
                    
                    # Verificar se usuário já existe
                    cursor.execute('SELECT id FROM usuarios WHERE username = ?', (username,))
                    if cursor.fetchone():
                        return render_template_string(LOGIN_TEMPLATE), 400
                    
                    # Criar novo usuário
                    password_hash = hash_password(password)
                    cursor.execute('''
                        INSERT INTO usuarios (username, email, password_hash, salt)
                        VALUES (?, ?, ?, ?)
                    ''', (username, email, password_hash, ''))
                    
                    # ✨ CRIAR DADOS PADRÃO PARA O NOVO USUÁRIO
                    criar_dados_padrao_usuario(username, conn)
                
                # Fazer login automaticamente
                session['user_id'] = username
                update_last_login(username)
                return redirect(url_for('index'))
                
            except Exception as e:
                return render_template_string(LOGIN_TEMPLATE), 500
    
    return render_template_string(LOGIN_TEMPLATE)

@app.route('/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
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




@app.route('/api/categorias', methods=['GET', 'POST'])
def api_categorias():
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        # Only allow POST for authenticated users
        if 'user_id' not in session:
            return jsonify({'success': False, 'error': 'Não autorizado'}), 401
            
        nome = request.json['nome']
        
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
    
    # GET - Allow for all users (including unauthenticated)
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT nome FROM categorias WHERE user_id = ? ORDER BY nome', (user_id,))
        categorias = [row['nome'] for row in cursor.fetchall()]
        print(f"Categorias encontradas: {categorias}")  # Debug
    
    return jsonify(categorias)


@app.route('/api/contas/saldos', methods=['POST'])
@login_required
def api_atualizar_saldos():
    dados = request.json
    alteracoes = dados['alteracoes']
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        for alteracao in alteracoes:
            # Buscar saldo anterior
            cursor.execute('SELECT saldo_atual FROM contas WHERE id = ?', (alteracao['id'],))
            saldo_anterior = cursor.fetchone()['saldo_atual']
            
            # Atualizar saldo
            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ?', 
                         (alteracao['saldo_atual'], alteracao['id']))
            
            # Registrar no histórico
            cursor.execute('''
                INSERT INTO historico_saldos (conta_id, saldo_anterior, saldo_novo, motivo)
                VALUES (?, ?, ?, ?)
            ''', (alteracao['id'], saldo_anterior, alteracao['saldo_atual'], 'Ajuste manual'))
    
    return jsonify({'success': True})

@app.route('/api/change-password', methods=['POST'])
@login_required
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
        
        if not user or not verify_password(senha_atual, user[0]):
            return jsonify({'success': False, 'error': 'Senha atual incorreta'}), 401
    
    # Atualizar senha com hash correto
    with get_db() as conn:
        cursor = conn.cursor()
        password_hash = hash_password(nova_senha)
        cursor.execute('''
            UPDATE usuarios 
            SET password_hash = ?
            WHERE username = ?
        ''', (password_hash, user_id))
    
    return jsonify({'success': True, 'message': 'Senha alterada com sucesso!'})

@app.route('/api/usuarios', methods=['GET', 'POST'])
@login_required
def api_usuarios():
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
                salt = secrets.token_hex(16)
                password_hash = hash_password(senha, salt)
                cursor.execute('''
                    INSERT INTO usuarios (username, password_hash, salt)
                    VALUES (?, ?, ?)
                ''', (username, password_hash, salt))
                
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
def api_deletar_usuario(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM usuarios WHERE id = ?', (id,))
    
    return jsonify({'success': True})

@app.route('/api/usuarios/<int:id>/toggle', methods=['POST'])
@login_required
def api_toggle_usuario(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ativo = NOT ativo WHERE id = ?', (id,))
    
    return jsonify({'success': True})

# API de contas movida para routes/contas.py


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
