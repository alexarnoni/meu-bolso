"""Rotas de temas personalizados.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db
from datetime import datetime
from utils.security import csrf_protect, login_required

temas_bp = Blueprint('temas', __name__)

@temas_bp.route('/api/temas', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_temas():
    if request.method == 'POST':
        dados = request.json
        nome = dados.get('nome')
        cores = dados.get('cores', {})
        user_id = session.get('user_id')
        
        if not nome:
            return jsonify({'success': False, 'error': 'Nome do tema é obrigatório'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se já existe tema com este nome
                cursor.execute('SELECT id FROM temas WHERE user_id = ? AND nome = ?', (user_id, nome))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Tema com este nome já existe'}), 400
                
                # Criar tema
                cursor.execute('''
                    INSERT INTO temas (user_id, nome, cores, ativo, criado_em)
                    VALUES (?, ?, ?, ?, ?)
                ''', (user_id, nome, str(cores), True, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
                
            return jsonify({'success': True, 'message': 'Tema criado com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao criar tema'}), 500
    
    # GET - listar temas
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, nome, cores, ativo, criado_em
            FROM temas 
            WHERE user_id = ? AND ativo = 1 
            ORDER BY criado_em DESC
        ''', (user_id,))
        
        temas = []
        for row in cursor.fetchall():
            tema = dict(row)
            # Converter string de cores de volta para dict
            try:
                import ast
                tema['cores'] = ast.literal_eval(tema['cores'])
            except:
                tema['cores'] = {}
            temas.append(tema)
    
    return jsonify(temas)

@temas_bp.route('/api/temas/<int:id>', methods=['PUT', 'DELETE'])
@login_required
@csrf_protect
def api_tema_individual(id):
    user_id = session.get('user_id')
    
    if request.method == 'PUT':
        dados = request.json
        nome = dados.get('nome')
        cores = dados.get('cores', {})
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE temas 
                    SET nome = ?, cores = ?
                    WHERE id = ? AND user_id = ?
                ''', (nome, str(cores), id, user_id))
                
            return jsonify({'success': True, 'message': 'Tema atualizado com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao atualizar tema'}), 500
    
    elif request.method == 'DELETE':
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE temas SET ativo = 0 WHERE id = ? AND user_id = ?', (id, user_id))
                
            return jsonify({'success': True, 'message': 'Tema removido com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao remover tema'}), 500

@temas_bp.route('/api/temas/<int:id>/aplicar', methods=['POST'])
@login_required
@csrf_protect
def api_aplicar_tema(id):
    user_id = session.get('user_id')
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Buscar tema
            cursor.execute('SELECT cores FROM temas WHERE id = ? AND user_id = ? AND ativo = 1', (id, user_id))
            tema = cursor.fetchone()
            
            if not tema:
                return jsonify({'success': False, 'error': 'Tema não encontrado'}), 404
            
            # Converter cores de volta para dict
            try:
                import ast
                cores = ast.literal_eval(tema['cores'])
            except:
                cores = {}
            
            return jsonify({'success': True, 'cores': cores})
    except Exception as e:
        return jsonify({'success': False, 'error': 'Erro ao aplicar tema'}), 500
