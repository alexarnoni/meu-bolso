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
from datetime import datetime

metas_bp = Blueprint('metas', __name__)

@metas_bp.route('/api/metas', methods=['GET', 'POST'])
def api_metas():
    if request.method == 'POST':
        dados = request.json
        nome = dados.get('nome')
        valor_alvo = dados.get('valor_alvo')
        data_limite = dados.get('data_limite')
        categoria = dados.get('categoria', 'geral')
        descricao = dados.get('descricao', '')
        user_id = session.get('user_id')
        
        if not nome or not valor_alvo or not data_limite:
            return jsonify({'success': False, 'error': 'Nome, valor alvo e data limite são obrigatórios'}), 400
        
        if valor_alvo <= 0:
            return jsonify({'success': False, 'error': 'Valor alvo deve ser maior que zero'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO metas (user_id, nome, valor_alvo, valor_atual, data_limite, categoria, descricao, ativa)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, nome, valor_alvo, 0.0, data_limite, categoria, descricao, True))
                
            return jsonify({'success': True, 'message': 'Meta criada com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao criar meta'}), 500
    
    # GET - listar metas
    user_id = session.get('user_id')
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, nome, valor_alvo, valor_atual, data_limite, categoria, descricao, ativa, criado_em
            FROM metas 
            WHERE user_id = ? AND ativa = 1 
            ORDER BY data_limite ASC
        ''', (user_id,))
        metas = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(metas)

@metas_bp.route('/api/metas/<int:id>', methods=['PUT', 'DELETE'])
def api_meta_individual(id):
    user_id = session.get('user_id')
    
    if request.method == 'PUT':
        dados = request.json
        nome = dados.get('nome')
        valor_alvo = dados.get('valor_alvo')
        data_limite = dados.get('data_limite')
        categoria = dados.get('categoria')
        descricao = dados.get('descricao')
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE metas 
                    SET nome = ?, valor_alvo = ?, data_limite = ?, categoria = ?, descricao = ?
                    WHERE id = ? AND user_id = ?
                ''', (nome, valor_alvo, data_limite, categoria, descricao, id, user_id))
                
            return jsonify({'success': True, 'message': 'Meta atualizada com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao atualizar meta'}), 500
    
    elif request.method == 'DELETE':
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE metas SET ativa = 0 WHERE id = ? AND user_id = ?', (id, user_id))
                
            return jsonify({'success': True, 'message': 'Meta removida com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao remover meta'}), 500

@metas_bp.route('/api/metas/<int:id>/atualizar-valor', methods=['POST'])
def api_atualizar_valor_meta(id):
    user_id = session.get('user_id')
    dados = request.json
    novo_valor = dados.get('valor_atual', 0)
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE metas 
                SET valor_atual = ?
                WHERE id = ? AND user_id = ?
            ''', (novo_valor, id, user_id))
            
        return jsonify({'success': True, 'message': 'Valor atualizado com sucesso!'})
    except Exception as e:
        return jsonify({'success': False, 'error': 'Erro ao atualizar valor'}), 500
