from flask import Blueprint, render_template_string, jsonify, session, redirect, url_for, request
from contextlib import contextmanager
import sqlite3
from utils.security import hash_password, verify_password

@contextmanager
def get_db():
    conn = sqlite3.connect('financas.db')
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

perfil_bp = Blueprint('perfil', __name__)

def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

@perfil_bp.route('/perfil')
@login_required
def perfil():
    """Página de perfil do usuário"""
    return render_template_string(PERFIL_TEMPLATE)

@perfil_bp.route('/api/perfil/dados')
@login_required
def api_perfil_dados():
    """Retorna dados do usuário logado"""
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Dados básicos
        cursor.execute('''
            SELECT username, email, criado_em, ultimo_login
            FROM usuarios WHERE username = ?
        ''', (user_id,))
        user = dict(cursor.fetchone())
        
        # Estatísticas
        cursor.execute('''
            SELECT 
                COUNT(*) as total_transacoes,
                COUNT(DISTINCT conta_id) as total_contas
            FROM transacoes WHERE user_id = ?
        ''', (user_id,))
        stats = dict(cursor.fetchone())
        
        user['stats'] = stats
    
    return jsonify(user)

@perfil_bp.route('/api/perfil/atualizar-email', methods=['POST'])
@login_required
def api_atualizar_email():
    """Atualiza email do usuário"""
    dados = request.json
    novo_email = dados.get('email', '').strip()
    user_id = session.get('user_id')
    
    if not novo_email or '@' not in novo_email:
        return jsonify({'success': False, 'error': 'Email inválido'}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Verificar se email já está em uso por outro usuário
            cursor.execute('SELECT username FROM usuarios WHERE email = ? AND username != ?', (novo_email, user_id))
            if cursor.fetchone():
                return jsonify({'success': False, 'error': 'Email já está em uso'}), 400
            
            # Atualizar email
            cursor.execute('UPDATE usuarios SET email = ? WHERE username = ?', (novo_email, user_id))
        
        return jsonify({'success': True, 'message': 'Email atualizado com sucesso!'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@perfil_bp.route('/api/perfil/alterar-senha', methods=['POST'])
@login_required
def api_alterar_senha_perfil():
    """Altera senha do usuário (versão do perfil)"""
    dados = request.json
    senha_atual = dados.get('senha_atual')
    nova_senha = dados.get('nova_senha')
    confirmar_senha = dados.get('confirmar_senha')
    user_id = session.get('user_id')
    
    if not senha_atual or not nova_senha or not confirmar_senha:
        return jsonify({'success': False, 'error': 'Todos os campos são obrigatórios'}), 400
    
    if nova_senha != confirmar_senha:
        return jsonify({'success': False, 'error': 'Nova senha e confirmação não coincidem'}), 400
    
    if len(nova_senha) < 6:
        return jsonify({'success': False, 'error': 'Nova senha deve ter pelo menos 6 caracteres'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Verificar senha atual
        cursor.execute('SELECT password_hash FROM usuarios WHERE username = ?', (user_id,))
        user = cursor.fetchone()
        
        if not user or not verify_password(senha_atual, user['password_hash']):
            return jsonify({'success': False, 'error': 'Senha atual incorreta'}), 400
        
        # Atualizar senha
        password_hash = hash_password(nova_senha)
        cursor.execute('''
            UPDATE usuarios SET password_hash = ?, salt = '' 
            WHERE username = ?
        ''', (password_hash, user_id))
    
    return jsonify({'success': True, 'message': 'Senha alterada com sucesso!'})

# Template HTML
PERFIL_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Meu Perfil - Meu Bolso</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <style>
        .fade-in { animation: fadeIn 0.3s; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
    </style>
</head>
<body class="bg-gradient-to-br from-slate-50 to-slate-100 min-h-screen">
    <div class="container mx-auto p-4 md:p-8 max-w-4xl">
        <!-- Header -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
            <div class="flex items-center justify-between">
                <h1 class="text-3xl font-bold text-slate-800">⚙️ Meu Perfil</h1>
                <a href="/" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                    ← Voltar
                </a>
            </div>
        </div>

        <!-- Informações Básicas -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-6 fade-in">
            <h2 class="text-xl font-bold text-slate-800 mb-4">📋 Informações Básicas</h2>
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-slate-600 mb-1">Usuário</p>
                    <p id="username" class="font-bold text-slate-800">-</p>
                </div>
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-slate-600 mb-1">Membro desde</p>
                    <p id="criado_em" class="font-bold text-slate-800">-</p>
                </div>
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-slate-600 mb-1">Último login</p>
                    <p id="ultimo_login" class="font-bold text-slate-800">-</p>
                </div>
                <div class="bg-slate-50 p-4 rounded-lg">
                    <p class="text-slate-600 mb-1">Total de transações</p>
                    <p id="total_transacoes" class="font-bold text-slate-800">-</p>
                </div>
            </div>
        </div>

        <!-- Email -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-6 fade-in">
            <h2 class="text-xl font-bold text-slate-800 mb-4">📧 Email</h2>
            <form id="formEmail" class="space-y-4">
                <div>
                    <label class="block text-sm font-medium text-slate-700 mb-2">Endereço de Email</label>
                    <input type="email" id="email" required
                           class="w-full px-4 py-3 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none"
                           placeholder="seu@email.com">
                    <p class="text-xs text-slate-500 mt-1">📧 Usado para recuperação de senha</p>
                </div>
                <div id="msgEmail" class="hidden"></div>
                <button type="submit" class="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors font-semibold">
                    💾 Salvar Email
                </button>
            </form>
        </div>

        <!-- Alterar Senha -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-6 fade-in">
            <h2 class="text-xl font-bold text-slate-800 mb-4">🔐 Alterar Senha</h2>
            <form id="formSenha" class="space-y-4">
                <div>
                    <label class="block text-sm font-medium text-slate-700 mb-2">Senha Atual</label>
                    <input type="password" id="senhaAtual" required
                           class="w-full px-4 py-3 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                </div>
                <div>
                    <label class="block text-sm font-medium text-slate-700 mb-2">Nova Senha</label>
                    <input type="password" id="novaSenha" required minlength="6"
                           class="w-full px-4 py-3 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                </div>
                <div>
                    <label class="block text-sm font-medium text-slate-700 mb-2">Confirmar Nova Senha</label>
                    <input type="password" id="confirmarSenha" required minlength="6"
                           class="w-full px-4 py-3 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                </div>
                <div id="msgSenha" class="hidden"></div>
                <button type="submit" class="px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors font-semibold">
                    🔑 Alterar Senha
                </button>
            </form>
        </div>
    </div>

    <script>
        // Carregar dados do usuário
        async function carregarDados() {
            const res = await fetch('/api/perfil/dados');
            const data = await res.json();
            
            document.getElementById('username').textContent = data.username;
            document.getElementById('email').value = data.email || '';
            document.getElementById('criado_em').textContent = formatarData(data.criado_em);
            document.getElementById('ultimo_login').textContent = data.ultimo_login ? formatarData(data.ultimo_login) : 'Nunca';
            document.getElementById('total_transacoes').textContent = data.stats.total_transacoes;
        }

        // Atualizar email
        document.getElementById('formEmail').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const email = document.getElementById('email').value;
            const msg = document.getElementById('msgEmail');
            
            try {
                const res = await fetch('/api/perfil/atualizar-email', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ email })
                });
                
                const data = await res.json();
                
                msg.className = data.success ? 'text-green-600 text-sm' : 'text-red-600 text-sm';
                msg.textContent = data.success ? data.message : data.error;
                msg.classList.remove('hidden');
                
                setTimeout(() => msg.classList.add('hidden'), 3000);
            } catch (error) {
                msg.className = 'text-red-600 text-sm';
                msg.textContent = 'Erro ao atualizar email';
                msg.classList.remove('hidden');
            }
        });

        // Alterar senha
        document.getElementById('formSenha').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const senhaAtual = document.getElementById('senhaAtual').value;
            const novaSenha = document.getElementById('novaSenha').value;
            const confirmarSenha = document.getElementById('confirmarSenha').value;
            const msg = document.getElementById('msgSenha');
            
            try {
                const res = await fetch('/api/perfil/alterar-senha', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ senha_atual: senhaAtual, nova_senha: novaSenha, confirmar_senha: confirmarSenha })
                });
                
                const data = await res.json();
                
                msg.className = data.success ? 'text-green-600 text-sm' : 'text-red-600 text-sm';
                msg.textContent = data.success ? data.message : data.error;
                msg.classList.remove('hidden');
                
                if (data.success) {
                    document.getElementById('formSenha').reset();
                }
                
                setTimeout(() => msg.classList.add('hidden'), 3000);
            } catch (error) {
                msg.className = 'text-red-600 text-sm';
                msg.textContent = 'Erro ao alterar senha';
                msg.classList.remove('hidden');
            }
        });

        function formatarData(data) {
            if (!data) return '-';
            return new Date(data).toLocaleDateString('pt-BR', { 
                day: '2-digit', 
                month: '2-digit', 
                year: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        }

        // Carregar ao iniciar
        carregarDados();
    </script>
</body>
</html>
'''
