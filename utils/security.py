import time
from collections import defaultdict, deque
from datetime import datetime, timedelta
from functools import wraps
import hashlib
import secrets

from flask import jsonify, redirect, request, session, url_for

class SecurityManager:
    def __init__(self):
        # Rate limiting
        self.login_attempts = defaultdict(list)
        self.ip_attempts = defaultdict(list)
        self.max_attempts = 5
        self.lockout_duration = 300  # 5 minutos
        
        # Detecção de anomalias
        self.user_behavior = defaultdict(lambda: {
            'last_login': None,
            'login_times': deque(maxlen=10),
            'ip_addresses': set(),
            'suspicious_actions': 0
        })
        
        # Honeypots
        self.honeypot_endpoints = [
            '/admin', '/wp-admin', '/phpmyadmin', '/.env',
            '/api/admin', '/api/debug', '/api/test'
        ]
    
    def check_rate_limit(self, ip_address, username=None):
        """Verifica se IP ou usuário excedeu limite de tentativas"""
        now = time.time()
        
        # Limpar tentativas antigas
        self.login_attempts[ip_address] = [
            attempt for attempt in self.login_attempts[ip_address]
            if now - attempt < self.lockout_duration
        ]
        
        if username:
            self.login_attempts[username] = [
                attempt for attempt in self.login_attempts[username]
                if now - attempt < self.lockout_duration
            ]
        
        # Verificar limite por IP
        if len(self.login_attempts[ip_address]) >= self.max_attempts:
            return False, "Muitas tentativas de login deste IP. Tente novamente em 5 minutos."
        
        # Verificar limite por usuário
        if username and len(self.login_attempts[username]) >= self.max_attempts:
            return False, "Muitas tentativas de login para este usuário. Tente novamente em 5 minutos."
        
        return True, None
    
    def record_failed_attempt(self, ip_address, username=None):
        """Registra tentativa de login falhada"""
        now = time.time()
        self.login_attempts[ip_address].append(now)
        
        if username:
            self.login_attempts[username].append(now)
    
    def record_successful_login(self, ip_address, username):
        """Registra login bem-sucedido e limpa tentativas"""
        now = time.time()
        
        # Limpar tentativas de sucesso
        if ip_address in self.login_attempts:
            del self.login_attempts[ip_address]
        if username in self.login_attempts:
            del self.login_attempts[username]
        
        # Atualizar comportamento do usuário
        behavior = self.user_behavior[username]
        behavior['last_login'] = now
        behavior['login_times'].append(now)
        behavior['ip_addresses'].add(ip_address)
    
    def detect_anomalies(self, username, ip_address, action_type):
        """Detecta comportamentos anômalos"""
        behavior = self.user_behavior[username]
        now = time.time()
        
        anomalies = []
        
        # Verificar IPs suspeitos
        if len(behavior['ip_addresses']) > 3:
            anomalies.append("Múltiplos IPs de acesso")
        
        # Verificar horários suspeitos (login entre 2h e 6h)
        current_hour = datetime.now().hour
        if 2 <= current_hour <= 6:
            anomalies.append("Login em horário suspeito")
        
        # Verificar frequência de login
        if len(behavior['login_times']) >= 5:
            recent_logins = [t for t in behavior['login_times'] if now - t < 3600]  # Última hora
            if len(recent_logins) > 3:
                anomalies.append("Muitos logins em pouco tempo")
        
        # Verificar ações suspeitas
        if action_type in ['delete_all', 'export_data', 'admin_access']:
            behavior['suspicious_actions'] += 1
            anomalies.append("Ação suspeita detectada")
        
        return anomalies
    
    def is_honeypot(self, path):
        """Verifica se o endpoint é um honeypot"""
        return any(honeypot in path for honeypot in self.honeypot_endpoints)
    
    def generate_honeypot_response(self):
        """Gera resposta falsa para honeypots"""
        fake_data = {
            'users': [
                {'id': 1, 'username': 'admin', 'password': 'admin123'},
                {'id': 2, 'username': 'root', 'password': 'password'}
            ],
            'database': 'mysql://root:password@localhost:3306/financas',
            'api_key': 'sk-1234567890abcdef',
            'secret': 'super_secret_key_here'
        }
        return fake_data

# Instância global
security_manager = SecurityManager()

def check_security(request, username=None, action_type=None):
    """Função principal de verificação de segurança"""
    ip_address = request.remote_addr
    
    # Verificar rate limiting
    allowed, message = security_manager.check_rate_limit(ip_address, username)
    if not allowed:
        return False, message
    
    # Verificar honeypots
    if security_manager.is_honeypot(request.path):
        # Log da tentativa de acesso a honeypot
        print(f"🚨 HONEYPOT ACCESS ATTEMPT: {ip_address} -> {request.path}")
        return False, "Endpoint não encontrado"
    
    # Detectar anomalias
    if username:
        anomalies = security_manager.detect_anomalies(username, ip_address, action_type)
        if anomalies:
            print(f"🚨 ANOMALIES DETECTED for {username}: {anomalies}")
    
    return True, None

def record_login_attempt(ip_address, username, success):
    """Registra tentativa de login"""
    if success:
        security_manager.record_successful_login(ip_address, username)
    else:
        security_manager.record_failed_attempt(ip_address, username)

def hash_password(password, salt=None):
    """Hash da senha usando SHA-256 com salt"""
    if salt is None:
        salt = secrets.token_hex(16)
    password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
    return f"{salt}:{password_hash}"

def verify_password(password, stored_hash):
    """Verifica se a senha está correta"""
    try:
        salt, password_hash = stored_hash.split(':')
        return hashlib.sha256((password + salt).encode()).hexdigest() == password_hash
    except Exception:
        return False


def login_required(f):
    """Decorator padrão para exigir sessão autenticada"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            if request.path.startswith('/api/'):
                return jsonify({'error': 'Não autorizado'}), 401
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def csrf_protect(f):
    """Decorator para validar CSRF token com allowlist de exceções."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method in ('POST', 'PUT', 'DELETE'):
            # Import here to avoid circular imports
            from app import _skip_csrf
            
            # Check if this endpoint should skip CSRF validation
            if _skip_csrf(request.method, request.path):
                return f(*args, **kwargs)
            
            # Get CSRF token from header or form field
            header_token = request.headers.get('X-CSRF-Token')
            form_token = request.form.get('csrf_token')
            provided_token = header_token or form_token
            session_token = session.get('csrf_token')

            if not session_token or not provided_token or not secrets.compare_digest(provided_token, session_token):
                print(f"🚨 CSRF FAILURE: {request.method} {request.path} - Invalid or missing CSRF token")
                return jsonify({'error': 'CSRF token inválido ou ausente'}), 403

        return f(*args, **kwargs)

    return decorated_function

