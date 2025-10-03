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

contas_bp = Blueprint('contas', __name__)

@contas_bp.route('/api/contas', methods=['GET', 'POST'])
def api_contas():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Usuário não autenticado'}), 401
    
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
                
                # Verificar se já existe conta com esse nome
                cursor.execute('SELECT id FROM contas WHERE nome = ? AND ativo = 1', (nome,))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Já existe uma conta com esse nome'}), 400
                
                cursor.execute('''
                    INSERT INTO contas (nome, saldo_atual, cor)
                    VALUES (?, ?, ?)
                ''', (nome, saldo_atual, cor))
                conn.commit()  # Adicionar commit explícito
                
            return jsonify({'success': True, 'message': 'Conta criada com sucesso!'})
        except Exception as e:
            print(f"Erro ao criar conta: {str(e)}")  # Log do erro
            return jsonify({'success': False, 'error': f'Erro ao criar conta: {str(e)}'}), 500
    
    # GET - listar contas
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, saldo_atual, cor, ativo FROM contas WHERE ativo = 1 ORDER BY nome')
        contas = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(contas)

@contas_bp.route('/api/contas/<int:id>', methods=['PUT', 'DELETE'])
def api_gerenciar_conta(id):
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Usuário não autenticado'}), 401
    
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
                
                # Verificar se já existe conta com esse nome (exceto a atual)
                cursor.execute('SELECT id FROM contas WHERE nome = ? AND ativo = 1 AND id != ?', (nome, id))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Já existe uma conta com esse nome'}), 400
                
                cursor.execute('''
                    UPDATE contas 
                    SET nome = ?, saldo_atual = ?, cor = ?
                    WHERE id = ? AND ativo = 1
                ''', (nome, saldo_atual, cor, id))
                conn.commit()
                
            return jsonify({'success': True, 'message': 'Conta atualizada com sucesso!'})
        except Exception as e:
            print(f"Erro ao atualizar conta: {str(e)}")
            return jsonify({'success': False, 'error': f'Erro ao atualizar conta: {str(e)}'}), 500
    
    elif request.method == 'DELETE':
        # Deletar conta
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE contas SET ativo = 0 WHERE id = ?', (id,))
        
        return jsonify({'success': True})

@contas_bp.route('/api/contas/saldos', methods=['POST'])
def api_atualizar_saldos():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Usuário não autenticado'}), 401
    
    dados = request.json
    alteracoes = dados['alteracoes']
    
    with get_db() as conn:
        cursor = conn.cursor()
        for conta_id, novo_saldo in alteracoes.items():
            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ?', (novo_saldo, conta_id))
    
    return jsonify({'success': True})
