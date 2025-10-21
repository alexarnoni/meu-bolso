"""Rotas de usuários.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from functools import wraps

from flask import Blueprint, request, jsonify, session
from db_core import get_db
from utils.security import csrf_protect, hash_password, login_required, verify_password

usuarios_bp = Blueprint('usuarios', __name__)


def admin_required_api(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('user_id') != 'admin':
            return jsonify({'error': 'Acesso negado - apenas administradores'}), 403
        return f(*args, **kwargs)

    return decorated


@usuarios_bp.route('/api/usuarios')
@login_required
@admin_required_api
def api_usuarios():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, criado_em, ultimo_login FROM usuarios ORDER BY username')
        usuarios = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(usuarios)

@usuarios_bp.route('/api/usuarios/<int:id>', methods=['DELETE'])
@login_required
@admin_required_api
@csrf_protect
def api_deletar_usuario(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM usuarios WHERE id = ?', (id,))
    
    return jsonify({'success': True})

@usuarios_bp.route('/api/usuarios/<int:id>/toggle', methods=['POST'])
@login_required
@admin_required_api
@csrf_protect
def api_toggle_usuario(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ativo = NOT ativo WHERE id = ?', (id,))
    
    return jsonify({'success': True})

@usuarios_bp.route('/api/change-password', methods=['POST'])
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
            UPDATE usuarios
            SET password_hash = ?, salt = ''
            WHERE username = ?
        ''', (password_hash, user_id))

    return jsonify({'success': True})
