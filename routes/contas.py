from flask import Blueprint, request, jsonify, session
from contextlib import contextmanager
import sqlite3
from functools import wraps

def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'Usuário não autenticado'}), 401
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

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

contas_bp = Blueprint('contas', __name__)

# Usar o decorator do app.py

@contas_bp.route('/api/contas', methods=['GET', 'POST'])
@login_required
def api_contas():
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        dados = request.json
        print(f"Dados recebidos: {dados}")  # Debug
        nome = dados.get('nome')
        saldo_atual = dados.get('saldo_atual', 0.0)
        cor = dados.get('cor', '#3B82F6')
        
        print(f"Nome: {nome}, Saldo: {saldo_atual}, Cor: {cor}")  # Debug
        
        if not nome:
            return jsonify({'success': False, 'error': 'Nome da conta é obrigatório'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se já existe conta com esse nome para este usuário
                cursor.execute('SELECT id FROM contas WHERE nome = ? AND ativo = 1 AND user_id = ?', (nome, user_id))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Já existe uma conta com esse nome'}), 400
                
                cursor.execute('''
                    INSERT INTO contas (nome, saldo_atual, cor, user_id)
                    VALUES (?, ?, ?, ?)
                ''', (nome, saldo_atual, cor, user_id))
                conn.commit()  # Adicionar commit explícito
                
            return jsonify({'success': True, 'message': 'Conta criada com sucesso!'})
        except Exception as e:
            print(f"Erro ao criar conta: {str(e)}")  # Log do erro
            return jsonify({'success': False, 'error': f'Erro ao criar conta: {str(e)}'}), 500
    
    # GET - listar contas
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, saldo_atual, cor, ativo FROM contas WHERE ativo = 1 AND user_id = ? ORDER BY nome', (user_id,))
        contas = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(contas)

@contas_bp.route('/api/contas/<int:id>', methods=['PUT', 'DELETE'])
@login_required
def api_gerenciar_conta(id):
    user_id = session.get('user_id')
    
    if request.method == 'PUT':
        # Atualizar conta
        dados = request.json
        nome = dados.get('nome')
        saldo_atual = dados.get('saldo_atual', 0.0)
        cor = dados.get('cor', '#3B82F6')
        
        if not nome:
            return jsonify({'success': False, 'error': 'Nome da conta é obrigatório'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se já existe conta com esse nome (exceto a atual) para este usuário
                cursor.execute('SELECT id FROM contas WHERE nome = ? AND ativo = 1 AND id != ? AND user_id = ?', (nome, id, user_id))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Já existe uma conta com esse nome'}), 400
                
                cursor.execute('''
                    UPDATE contas 
                    SET nome = ?, saldo_atual = ?, cor = ?
                    WHERE id = ? AND ativo = 1 AND user_id = ?
                ''', (nome, saldo_atual, cor, id, user_id))
                conn.commit()
                
            return jsonify({'success': True, 'message': 'Conta atualizada com sucesso!'})
        except Exception as e:
            print(f"Erro ao atualizar conta: {str(e)}")
            return jsonify({'success': False, 'error': f'Erro ao atualizar conta: {str(e)}'}), 500
    
    elif request.method == 'DELETE':
        # Deletar conta
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE contas SET ativo = 0 WHERE id = ? AND user_id = ?', (id, user_id))
        
        return jsonify({'success': True})

@contas_bp.route('/api/contas/saldos', methods=['POST'])
@login_required
def api_atualizar_saldos():
    user_id = session.get('user_id')
    
    dados = request.json
    alteracoes = dados['alteracoes']
    
    with get_db() as conn:
        cursor = conn.cursor()
        for conta_id, novo_saldo in alteracoes.items():
            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ? AND user_id = ?', (novo_saldo, conta_id, user_id))
    
    return jsonify({'success': True})
