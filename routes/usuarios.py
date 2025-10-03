from flask import Blueprint, request, jsonify, session
from contextlib import contextmanager
import sqlite3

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
from utils.security import hash_password, verify_password
import secrets

usuarios_bp = Blueprint('usuarios', __name__)

@usuarios_bp.route('/api/usuarios')
def api_usuarios():
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, username, criado_em, ultimo_login FROM usuarios ORDER BY username')
        usuarios = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(usuarios)

@usuarios_bp.route('/api/usuarios/<int:id>', methods=['DELETE'])
def api_deletar_usuario(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('DELETE FROM usuarios WHERE id = ?', (id,))
    
    return jsonify({'success': True})

@usuarios_bp.route('/api/usuarios/<int:id>/toggle', methods=['POST'])
def api_toggle_usuario(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ativo = NOT ativo WHERE id = ?', (id,))
    
    return jsonify({'success': True})

@usuarios_bp.route('/api/change-password', methods=['POST'])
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
        salt = secrets.token_hex(16)
        password_hash = hash_password(nova_senha, salt)
        
        cursor.execute('''
            UPDATE usuarios 
            SET password_hash = ?, salt = ? 
            WHERE username = ?
        ''', (password_hash, salt, user_id))
    
    return jsonify({'success': True, 'message': 'Senha alterada com sucesso!'})
