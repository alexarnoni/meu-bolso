from flask import Blueprint, render_template_string, jsonify, session, redirect, url_for, request
from contextlib import contextmanager
import sqlite3
from datetime import datetime, timedelta
from functools import wraps
import os
import shutil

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

admin_bp = Blueprint('admin', __name__)

def admin_required(f):
    """Decorator para proteger rotas admin"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('user_id') != 'admin':
            return jsonify({'error': 'Acesso negado - apenas administradores'}), 403
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin')
@admin_required
def admin_dashboard():
    """Página principal do admin"""
    return render_template_string(ADMIN_TEMPLATE)

@admin_bp.route('/admin/api/stats')
@admin_required
def admin_stats():
    """Estatísticas gerais do sistema"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Total de usuários
        cursor.execute('SELECT COUNT(*) as total FROM usuarios WHERE ativo = 1')
        total_users = cursor.fetchone()['total']
        
        # Usuários criados nos últimos 7 dias
        cursor.execute('''
            SELECT COUNT(*) as total FROM usuarios 
            WHERE ativo = 1 AND criado_em >= datetime('now', '-7 days')
        ''')
        novos_users_7d = cursor.fetchone()['total']
        
        # Total de transações
        cursor.execute('SELECT COUNT(*) as total FROM transacoes')
        total_transacoes = cursor.fetchone()['total']
        
        # Transações nos últimos 7 dias
        cursor.execute('''
            SELECT COUNT(*) as total FROM transacoes 
            WHERE criado_em >= datetime('now', '-7 days')
        ''')
        transacoes_7d = cursor.fetchone()['total']
        
        
        # Usuários ativos (logaram nos últimos 7 dias)
        cursor.execute('''
            SELECT COUNT(*) as total FROM usuarios 
            WHERE ativo = 1 AND ultimo_login >= datetime('now', '-7 days')
        ''')
        users_ativos = cursor.fetchone()['total']
        
        # Taxa de atividade
        taxa_atividade = (users_ativos / total_users * 100) if total_users > 0 else 0
    
    return jsonify({
        'total_users': total_users,
        'novos_users_7d': novos_users_7d,
        'total_transacoes': total_transacoes,
        'transacoes_7d': transacoes_7d,
        'users_ativos': users_ativos,
        'taxa_atividade': round(taxa_atividade, 1)
    })

@admin_bp.route('/admin/api/users')
@admin_required
def admin_users():
    """Lista todos os usuários"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 
                u.id,
                u.username,
                u.ativo,
                u.criado_em,
                u.ultimo_login,
                COUNT(DISTINCT t.id) as total_transacoes,
                COUNT(DISTINCT c.id) as total_contas,
                COUNT(DISTINCT cat.id) as total_categorias
            FROM usuarios u
            LEFT JOIN transacoes t ON u.username = t.user_id
            LEFT JOIN contas c ON u.username = c.user_id AND c.ativo = 1
            LEFT JOIN categorias cat ON u.username = cat.user_id
            GROUP BY u.id
            ORDER BY u.criado_em DESC
        ''')
        
        usuarios = []
        for row in cursor.fetchall():
            usuario = dict(row)
            usuarios.append(usuario)
    
    return jsonify(usuarios)

@admin_bp.route('/admin/api/user/<username>/details')
@admin_required
def admin_user_details(username):
    """Detalhes de um usuário específico"""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Dados básicos
        cursor.execute('''
            SELECT id, username, ativo, criado_em, ultimo_login
            FROM usuarios WHERE username = ?
        ''', (username,))
        user = dict(cursor.fetchone())
        
        # Estatísticas
        cursor.execute('''
            SELECT 
                COUNT(*) as total_transacoes,
                COUNT(CASE WHEN tipo = 'receita' THEN 1 END) as qtd_receitas,
                COUNT(CASE WHEN tipo = 'despesa' THEN 1 END) as qtd_despesas
            FROM transacoes WHERE user_id = ?
        ''', (username,))
        stats = dict(cursor.fetchone())
        
        # Contas
        cursor.execute('SELECT COUNT(*) as total FROM contas WHERE user_id = ? AND ativo = 1', (username,))
        stats['total_contas'] = cursor.fetchone()['total']
        
        # Categorias
        cursor.execute('SELECT COUNT(*) as total FROM categorias WHERE user_id = ?', (username,))
        stats['total_categorias'] = cursor.fetchone()['total']
        
        # Metas
        cursor.execute('SELECT COUNT(*) as total FROM metas WHERE user_id = ? AND ativa = 1', (username,))
        stats['total_metas'] = cursor.fetchone()['total']
        
        # Atividade dos últimos 30 dias
        cursor.execute('''
            SELECT DATE(criado_em) as data, COUNT(*) as total
            FROM transacoes 
            WHERE user_id = ? AND criado_em >= datetime('now', '-30 days')
            GROUP BY DATE(criado_em)
            ORDER BY data
        ''', (username,))
        atividade = [dict(row) for row in cursor.fetchall()]
        
        user['stats'] = {k: float(v) if isinstance(v, (int, float)) else v for k, v in stats.items()}
        user['atividade'] = atividade
    
    return jsonify(user)

@admin_bp.route('/admin/api/user/<username>/toggle', methods=['POST'])
@admin_required
def admin_toggle_user(username):
    """Ativar/desativar usuário"""
    if username == 'admin':
        return jsonify({'error': 'Não é possível desativar o admin'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ativo = NOT ativo WHERE username = ?', (username,))
    
    return jsonify({'success': True})

@admin_bp.route('/admin/api/user/<username>/reset-password', methods=['POST'])
@admin_required
def admin_reset_password(username):
    """
    Resetar senha do usuário com envio automático de email
    Sistema híbrido:
    - TEM email? → Envia automático
    - NÃO TEM email? → Mostra senha para admin
    """
    import secrets
    from utils.security import hash_password
    from utils.email_sender import enviar_email_senha_resetada
    
    # Gerar senha temporária
    temp_password = secrets.token_urlsafe(12)
    password_hash = hash_password(temp_password)
    
    # Buscar email do usuário
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Buscar dados do usuário
        cursor.execute('SELECT email FROM usuarios WHERE username = ?', (username,))
        user = cursor.fetchone()
        
        if not user:
            return jsonify({
                'success': False,
                'error': 'Usuário não encontrado'
            }), 404
        
        email_usuario = user['email']
        
        # Atualizar senha
        cursor.execute('''
            UPDATE usuarios SET password_hash = ?, salt = '' 
            WHERE username = ?
        ''', (password_hash, username))
    
    # SISTEMA HÍBRIDO: Tentar enviar email
    if email_usuario:
        email_enviado = enviar_email_senha_resetada(email_usuario, username, temp_password)
        
        if email_enviado:
            return jsonify({
                'success': True,
                'message': f'✅ Senha resetada!\n\nEmail enviado para: {email_usuario}\n\nO usuário receberá a nova senha por email.',
                'metodo': 'email',
                'email': email_usuario
            })
        else:
            # Email falhou - mostrar senha
            return jsonify({
                'success': True,
                'temp_password': temp_password,
                'message': f'⚠️ Senha resetada, mas falha ao enviar email.\n\nEnvie manualmente ao usuário:\n\nNova senha: {temp_password}',
                'metodo': 'manual',
                'email_falhou': True
            })
    else:
        # Não tem email cadastrado - mostrar senha
        return jsonify({
            'success': True,
            'temp_password': temp_password,
            'message': f'⚠️ Usuário não possui email cadastrado.\n\nEnvie esta senha ao usuário:\n\nNova senha: {temp_password}\n\nOriente o usuário a cadastrar email em "Meu Perfil".',
            'metodo': 'manual',
            'sem_email': True
        })

@admin_bp.route('/admin/api/user/<username>/delete', methods=['DELETE'])
@admin_required
def admin_delete_user(username):
    """Deletar usuário (soft delete)"""
    if username == 'admin':
        return jsonify({'error': 'Não é possível deletar o admin'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ativo = 0 WHERE username = ?', (username,))
    
    return jsonify({'success': True})

@admin_bp.route('/admin/api/charts/users-growth')
@admin_required
def admin_chart_users_growth():
    """Dados para gráfico de crescimento de usuários (últimos 6 meses)"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 
                strftime('%Y-%m', criado_em) as mes,
                COUNT(*) as total
            FROM usuarios
            WHERE criado_em >= datetime('now', '-6 months')
            GROUP BY strftime('%Y-%m', criado_em)
            ORDER BY mes
        ''')
        
        dados = cursor.fetchall()
        labels = [row['mes'] for row in dados]
        values = [row['total'] for row in dados]
    
    return jsonify({'labels': labels, 'values': values})

@admin_bp.route('/admin/api/charts/activity-heatmap')
@admin_required
def admin_chart_activity_heatmap():
    """Dados para heatmap de atividade por hora/dia"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 
                CAST(strftime('%w', criado_em) AS INTEGER) as dia_semana,
                CAST(strftime('%H', criado_em) AS INTEGER) as hora,
                COUNT(*) as total
            FROM transacoes
            WHERE criado_em >= datetime('now', '-30 days')
            GROUP BY dia_semana, hora
        ''')
        
        dados = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(dados)

@admin_bp.route('/admin/api/charts/top-categories')
@admin_required
def admin_chart_top_categories():
    """Top categorias mais usadas no sistema"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT categoria, COUNT(*) as total
            FROM transacoes
            GROUP BY categoria
            ORDER BY total DESC
            LIMIT 10
        ''')
        
        dados = cursor.fetchall()
        labels = [row['categoria'] for row in dados]
        values = [row['total'] for row in dados]
    
    return jsonify({'labels': labels, 'values': values})

@admin_bp.route('/admin/api/backup', methods=['POST'])
@admin_required
def admin_backup():
    """Criar backup manual do banco de dados"""
    try:
        # Criar diretório de backups se não existir
        os.makedirs('backups', exist_ok=True)
        
        # Nome do arquivo de backup
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = f'backups/financas_backup_{timestamp}.db'
        
        # Copiar banco de dados
        shutil.copy2('financas.db', backup_file)
        
        # Tamanho do arquivo
        size = os.path.getsize(backup_file)
        size_mb = size / (1024 * 1024)
        
        return jsonify({
            'success': True,
            'filename': backup_file,
            'size': f'{size_mb:.2f} MB',
            'timestamp': timestamp
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@admin_bp.route('/admin/api/system-info')
@admin_required
def admin_system_info():
    """Informações do sistema"""
    import sys
    import platform
    
    # Tamanho do banco
    db_size = os.path.getsize('financas.db') / (1024 * 1024)  # MB
    
    # Uptime (aproximado - desde quando o arquivo do banco foi modificado)
    db_mtime = os.path.getmtime('financas.db')
    uptime_seconds = datetime.now().timestamp() - db_mtime
    
    return jsonify({
        'python_version': sys.version.split()[0],
        'platform': platform.system(),
        'db_size_mb': round(db_size, 2),
        'uptime_hours': round(uptime_seconds / 3600, 1)
    })

# Template HTML do Admin
ADMIN_TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Painel Admin - Meu Bolso</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        .fade-in { animation: fadeIn 0.3s; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
        .stat-card { transition: all 0.3s; }
        .stat-card:hover { transform: translateY(-5px); box-shadow: 0 10px 20px rgba(0,0,0,0.1); }
    </style>
</head>
<body class="bg-gradient-to-br from-slate-50 to-slate-100 min-h-screen">
    <div class="container mx-auto p-4 md:p-8 max-w-7xl">
        <!-- Header -->
        <div class="bg-white rounded-lg shadow-lg p-6 mb-6">
            <div class="flex items-center justify-between">
                <div>
                    <h1 class="text-3xl font-bold text-slate-800">🔐 Painel Administrativo</h1>
                    <p class="text-slate-600 mt-1">Gestão completa do sistema Meu Bolso</p>
                </div>
                <div class="flex gap-3">
                    <button onclick="fazerBackup()" class="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors">
                        💾 Backup
                    </button>
                    <a href="/" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                        ← Voltar
                    </a>
                </div>
            </div>
        </div>

        <!-- Cards de Métricas -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
            <div class="stat-card bg-white p-6 rounded-lg shadow-lg border-l-4 border-blue-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-slate-600 font-medium">👥 Usuários</p>
                        <p id="totalUsers" class="text-3xl font-bold text-slate-800 mt-2">0</p>
                        <p id="novosUsers" class="text-sm text-green-600 mt-1">+0 (7d)</p>
                    </div>
                    <div class="text-5xl">👥</div>
                </div>
            </div>

            <div class="stat-card bg-white p-6 rounded-lg shadow-lg border-l-4 border-green-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-slate-600 font-medium">📈 Transações</p>
                        <p id="totalTransacoes" class="text-3xl font-bold text-slate-800 mt-2">0</p>
                        <p id="novasTransacoes" class="text-sm text-green-600 mt-1">+0 (7d)</p>
                    </div>
                    <div class="text-5xl">📈</div>
                </div>
            </div>

            <div class="stat-card bg-white p-6 rounded-lg shadow-lg border-l-4 border-amber-500">
                <div class="flex items-center justify-between">
                    <div>
                        <p class="text-sm text-slate-600 font-medium">⚡ Ativos</p>
                        <p id="usersAtivos" class="text-3xl font-bold text-slate-800 mt-2">0</p>
                        <p id="taxaAtividade" class="text-sm text-blue-600 mt-1">0%</p>
                    </div>
                    <div class="text-5xl">⚡</div>
                </div>
            </div>
        </div>

        <!-- Gráficos -->
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-lg font-semibold text-slate-800 mb-4">📈 Crescimento de Usuários</h3>
                <canvas id="chartUsersGrowth"></canvas>
            </div>

            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-lg font-semibold text-slate-800 mb-4">📊 Top Categorias</h3>
                <canvas id="chartTopCategories"></canvas>
            </div>
        </div>

        <!-- Tabela de Usuários -->
        <div class="bg-white rounded-lg shadow-lg p-6">
            <div class="flex items-center justify-between mb-4">
                <h3 class="text-xl font-bold text-slate-800">👥 Gestão de Usuários</h3>
                <input type="text" id="searchUser" placeholder="🔍 Buscar usuário..." 
                       class="px-4 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
            </div>
            
            <div class="overflow-x-auto">
                <table class="w-full">
                    <thead class="bg-slate-100">
                        <tr>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">ID</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">Usuário</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">Criado</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">Último Login</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">Transações</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">Status</th>
                            <th class="px-4 py-3 text-left text-sm font-semibold text-slate-700">Ações</th>
                        </tr>
                    </thead>
                    <tbody id="tabelaUsuarios" class="divide-y divide-slate-200">
                        <!-- Será preenchido via JavaScript -->
                    </tbody>
                </table>
            </div>
        </div>

        <!-- Informações do Sistema -->
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6 mt-6">
            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-lg font-semibold text-slate-800 mb-4">🌐 Sistema</h3>
                <div class="space-y-2 text-sm">
                    <p><strong>Python:</strong> <span id="pythonVersion">-</span></p>
                    <p><strong>Plataforma:</strong> <span id="platform">-</span></p>
                    <p><strong>Banco:</strong> <span id="dbSize">-</span> MB</p>
                    <p><strong>Uptime:</strong> <span id="uptime">-</span>h</p>
                </div>
            </div>

            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-lg font-semibold text-slate-800 mb-4">💾 Backup</h3>
                <div id="backupInfo" class="space-y-2 text-sm">
                    <p class="text-slate-600">Clique em "Backup" para criar um backup manual do banco de dados.</p>
                </div>
                <button onclick="fazerBackup()" class="mt-4 w-full px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700">
                    💾 Fazer Backup Agora
                </button>
            </div>

            <div class="bg-white rounded-lg shadow-lg p-6">
                <h3 class="text-lg font-semibold text-slate-800 mb-4">📊 Estatísticas</h3>
                <div class="space-y-2 text-sm">
                    <p><strong>Total Contas:</strong> <span id="totalContas">-</span></p>
                    <p><strong>Total Categorias:</strong> <span id="totalCategorias">-</span></p>
                    <p><strong>Total Metas:</strong> <span id="totalMetas">-</span></p>
                </div>
            </div>
        </div>
    </div>

    <!-- Modal de Detalhes do Usuário -->
    <div id="modalUser" class="fixed inset-0 bg-black bg-opacity-50 hidden z-50">
        <div class="flex items-center justify-center min-h-screen p-4">
            <div class="bg-white rounded-lg shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                <div class="p-6">
                    <div class="flex items-center justify-between mb-6">
                        <h2 class="text-2xl font-bold text-slate-800">👤 Detalhes do Usuário</h2>
                        <button onclick="fecharModalUser()" class="text-slate-400 hover:text-slate-600 text-2xl">×</button>
                    </div>
                    
                    <div id="userDetails" class="space-y-4">
                        <!-- Será preenchido via JavaScript -->
                    </div>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Variáveis globais
        let chartUsersGrowth = null;
        let chartTopCategories = null;
        let todosUsuarios = [];

        // Carregar dados ao iniciar
        document.addEventListener('DOMContentLoaded', function() {
            carregarStats();
            carregarUsuarios();
            carregarGraficos();
            carregarSystemInfo();
        });

        // Busca de usuários
        document.getElementById('searchUser').addEventListener('input', function(e) {
            const termo = e.target.value.toLowerCase();
            const usuariosFiltrados = todosUsuarios.filter(u => 
                u.username.toLowerCase().includes(termo)
            );
            renderizarUsuarios(usuariosFiltrados);
        });

        async function carregarStats() {
            const res = await fetch('/admin/api/stats');
            const stats = await res.json();
            
            document.getElementById('totalUsers').textContent = stats.total_users;
            document.getElementById('novosUsers').textContent = `+${stats.novos_users_7d} (7d)`;
            
            document.getElementById('totalTransacoes').textContent = stats.total_transacoes.toLocaleString();
            document.getElementById('novasTransacoes').textContent = `+${stats.transacoes_7d} (7d)`;
            
            document.getElementById('usersAtivos').textContent = stats.users_ativos;
            document.getElementById('taxaAtividade').textContent = `${stats.taxa_atividade}%`;
        }

        async function carregarUsuarios() {
            const res = await fetch('/admin/api/users');
            todosUsuarios = await res.json();
            renderizarUsuarios(todosUsuarios);
        }

        function renderizarUsuarios(usuarios) {
            const tbody = document.getElementById('tabelaUsuarios');
            
            if (usuarios.length === 0) {
                tbody.innerHTML = '<tr><td colspan="7" class="px-4 py-8 text-center text-slate-500">Nenhum usuário encontrado</td></tr>';
                return;
            }
            
            tbody.innerHTML = usuarios.map(u => `
                <tr class="hover:bg-slate-50 transition-colors">
                    <td class="px-4 py-3 text-sm text-slate-700">${u.id}</td>
                    <td class="px-4 py-3">
                        <span class="font-semibold text-slate-800">${u.username}</span>
                        ${u.username === 'admin' ? '<span class="ml-2 px-2 py-1 bg-purple-100 text-purple-700 text-xs rounded-full">ADMIN</span>' : ''}
                    </td>
                    <td class="px-4 py-3 text-sm text-slate-600">${formatarData(u.criado_em)}</td>
                    <td class="px-4 py-3 text-sm text-slate-600">${u.ultimo_login ? formatarData(u.ultimo_login) : 'Nunca'}</td>
                    <td class="px-4 py-3 text-sm text-slate-700">${u.total_transacoes}</td>
                    <td class="px-4 py-3">
                        <span class="px-2 py-1 text-xs rounded-full ${u.ativo ? 'bg-green-100 text-green-700' : 'bg-red-100 text-red-700'}">
                            ${u.ativo ? '🟢 Ativo' : '🔴 Inativo'}
                        </span>
                    </td>
                    <td class="px-4 py-3">
                        <div class="flex gap-2">
                            <button onclick="verDetalhes('${u.username}')" class="px-2 py-1 bg-blue-600 text-white rounded text-xs hover:bg-blue-700">
                                👁️
                            </button>
                            ${u.username !== 'admin' ? `
                                <button onclick="toggleUser('${u.username}')" class="px-2 py-1 ${u.ativo ? 'bg-red-600' : 'bg-green-600'} text-white rounded text-xs hover:opacity-80">
                                    ${u.ativo ? '🔒' : '🔓'}
                                </button>
                                <button onclick="resetarSenha('${u.username}')" class="px-2 py-1 bg-amber-600 text-white rounded text-xs hover:bg-amber-700">
                                    🔑
                                </button>
                            ` : ''}
                        </div>
                    </td>
                </tr>
            `).join('');
        }

        async function verDetalhes(username) {
            const res = await fetch(`/admin/api/user/${username}/details`);
            const user = await res.json();
            
            document.getElementById('userDetails').innerHTML = `
                <div class="bg-slate-50 p-4 rounded-lg">
                    <h3 class="font-bold text-lg text-slate-800 mb-3">📋 Informações Básicas</h3>
                    <div class="grid grid-cols-2 gap-3 text-sm">
                        <div><strong>Username:</strong> ${user.username}</div>
                        <div><strong>Status:</strong> ${user.ativo ? '🟢 Ativo' : '🔴 Inativo'}</div>
                        <div><strong>Criado em:</strong> ${formatarData(user.criado_em)}</div>
                        <div><strong>Último login:</strong> ${user.ultimo_login ? formatarData(user.ultimo_login) : 'Nunca'}</div>
                    </div>
                </div>
                
                <div class="bg-blue-50 p-4 rounded-lg">
                    <h3 class="font-bold text-lg text-slate-800 mb-3">📊 Estatísticas de Uso</h3>
                    <div class="grid grid-cols-2 gap-3 text-sm">
                        <div><strong>Total Transações:</strong> ${user.stats.total_transacoes}</div>
                        <div><strong>Receitas:</strong> ${user.stats.qtd_receitas}</div>
                        <div><strong>Despesas:</strong> ${user.stats.qtd_despesas}</div>
                        <div><strong>Contas:</strong> ${user.stats.total_contas}</div>
                        <div><strong>Categorias:</strong> ${user.stats.total_categorias}</div>
                        <div><strong>Metas:</strong> ${user.stats.total_metas}</div>
                    </div>
                </div>
                
                <div class="flex gap-3 mt-4">
                    <button onclick="fecharModalUser()" class="flex-1 px-4 py-2 bg-slate-600 text-white rounded-lg hover:bg-slate-700">
                        Fechar
                    </button>
                </div>
            `;
            
            document.getElementById('modalUser').classList.remove('hidden');
        }

        function fecharModalUser() {
            document.getElementById('modalUser').classList.add('hidden');
        }

        async function toggleUser(username) {
            if (confirm(`Deseja ${todosUsuarios.find(u => u.username === username).ativo ? 'desativar' : 'ativar'} o usuário ${username}?`)) {
                await fetch(`/admin/api/user/${username}/toggle`, { method: 'POST' });
                carregarUsuarios();
                carregarStats();
            }
        }

        async function resetarSenha(username) {
            if (confirm(`Deseja resetar a senha do usuário ${username}?\n\n${username} receberá a nova senha por email (se cadastrado).`)) {
                const res = await fetch(`/admin/api/user/${username}/reset-password`, { method: 'POST' });
                const data = await res.json();
                
                if (data.success) {
                    if (data.metodo === 'email') {
                        // Email enviado com sucesso
                        alert(`✅ Senha Resetada!\n\n📧 Email enviado para: ${data.email}\n\nO usuário receberá a nova senha no email cadastrado.`);
                    } else if (data.sem_email) {
                        // Usuário sem email
                        alert(`⚠️ USUÁRIO SEM EMAIL\n\n${data.message}\n\n💡 Oriente o usuário a cadastrar email em "Meu Perfil".`);
                    } else if (data.email_falhou) {
                        // Email falhou
                        alert(`⚠️ FALHA NO ENVIO\n\n${data.message}\n\n📋 Anote e envie ao usuário manualmente.`);
                    }
                    carregarUsuarios();
                } else {
                    alert(`❌ Erro: ${data.error}`);
                }
            }
        }

        async function carregarGraficos() {
            // Gráfico de crescimento
            const resGrowth = await fetch('/admin/api/charts/users-growth');
            const dataGrowth = await resGrowth.json();
            
            const ctxGrowth = document.getElementById('chartUsersGrowth').getContext('2d');
            chartUsersGrowth = new Chart(ctxGrowth, {
                type: 'line',
                data: {
                    labels: dataGrowth.labels,
                    datasets: [{
                        label: 'Novos Usuários',
                        data: dataGrowth.values,
                        borderColor: '#3B82F6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: { display: false }
                    }
                }
            });
            
            // Gráfico de categorias
            const resCategories = await fetch('/admin/api/charts/top-categories');
            const dataCategories = await resCategories.json();
            
            const ctxCategories = document.getElementById('chartTopCategories').getContext('2d');
            chartTopCategories = new Chart(ctxCategories, {
                type: 'bar',
                data: {
                    labels: dataCategories.labels,
                    datasets: [{
                        label: 'Usos',
                        data: dataCategories.values,
                        backgroundColor: '#10B981'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {
                        legend: { display: false }
                    }
                }
            });
        }

        async function carregarSystemInfo() {
            const res = await fetch('/admin/api/system-info');
            const info = await res.json();
            
            document.getElementById('pythonVersion').textContent = info.python_version;
            document.getElementById('platform').textContent = info.platform;
            document.getElementById('dbSize').textContent = info.db_size_mb;
            document.getElementById('uptime').textContent = info.uptime_hours;
        }

        async function fazerBackup() {
            if (!confirm('Deseja criar um backup do banco de dados?')) return;
            
            const btn = event.target;
            btn.disabled = true;
            btn.textContent = '⏳ Criando backup...';
            
            try {
                const res = await fetch('/admin/api/backup', { method: 'POST' });
                const data = await res.json();
                
                if (data.success) {
                    alert(`✅ Backup criado com sucesso!\n\nArquivo: ${data.filename}\nTamanho: ${data.size}`);
                    
                    document.getElementById('backupInfo').innerHTML = `
                        <p class="text-green-600"><strong>✅ Último backup:</strong></p>
                        <p class="text-sm text-slate-600">${data.filename}</p>
                        <p class="text-sm text-slate-600">Tamanho: ${data.size}</p>
                    `;
                } else {
                    alert('❌ Erro ao criar backup: ' + data.error);
                }
            } catch (error) {
                alert('❌ Erro ao criar backup: ' + error);
            } finally {
                btn.disabled = false;
                btn.textContent = '💾 Fazer Backup Agora';
            }
        }

        function formatarMoeda(valor) {
            return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(valor);
        }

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
    </script>
</body>
</html>
'''
