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

orcamentos_bp = Blueprint('orcamentos', __name__)

@orcamentos_bp.route('/api/orcamentos', methods=['GET', 'POST'])
def api_orcamentos():
    if request.method == 'POST':
        dados = request.json
        categoria = dados.get('categoria')
        limite_mensal = dados.get('limite_mensal')
        mes = dados.get('mes')
        ano = dados.get('ano')
        user_id = session.get('user_id')
        
        if not categoria or not limite_mensal or not mes or not ano:
            return jsonify({'success': False, 'error': 'Todos os campos são obrigatórios'}), 400
        
        if limite_mensal <= 0:
            return jsonify({'success': False, 'error': 'Limite deve ser maior que zero'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se já existe orçamento para esta categoria/mês/ano
                cursor.execute('''
                    SELECT id FROM orcamentos 
                    WHERE user_id = ? AND categoria = ? AND mes = ? AND ano = ?
                ''', (user_id, categoria, mes, ano))
                
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': 'Orçamento já existe para esta categoria no período'}), 400
                
                # Criar orçamento
                cursor.execute('''
                    INSERT INTO orcamentos (user_id, categoria, limite_mensal, mes, ano, ativo)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (user_id, categoria, limite_mensal, mes, ano, True))
                
            return jsonify({'success': True, 'message': 'Orçamento criado com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao criar orçamento'}), 500
    
    # GET - listar orçamentos
    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        query = '''
            SELECT o.*, 
                   COALESCE(SUM(t.valor), 0) as gasto_atual
            FROM orcamentos o
            LEFT JOIN transacoes t ON o.user_id = t.user_id 
                AND o.categoria = t.categoria 
                AND o.mes = t.mes 
                AND o.ano = t.ano 
                AND t.tipo = 'despesa'
            WHERE o.user_id = ? AND o.ativo = 1
        '''
        params = [user_id]
        
        if mes and ano:
            query += ' AND o.mes = ? AND o.ano = ?'
            params.extend([mes, ano])
        
        query += ' GROUP BY o.id ORDER BY o.categoria'
        
        cursor.execute(query, params)
        orcamentos = []
        
        for row in cursor.fetchall():
            orcamento = dict(row)
            orcamento['gasto_atual'] = float(orcamento['gasto_atual'])
            orcamento['limite_mensal'] = float(orcamento['limite_mensal'])
            orcamento['percentual_usado'] = (orcamento['gasto_atual'] / orcamento['limite_mensal']) * 100 if orcamento['limite_mensal'] > 0 else 0
            orcamento['saldo_restante'] = orcamento['limite_mensal'] - orcamento['gasto_atual']
            orcamento['estourou'] = orcamento['gasto_atual'] > orcamento['limite_mensal']
            orcamentos.append(orcamento)
    
    return jsonify(orcamentos)

@orcamentos_bp.route('/api/orcamentos/<int:id>', methods=['PUT', 'DELETE'])
def api_orcamento_individual(id):
    user_id = session.get('user_id')
    
    if request.method == 'PUT':
        dados = request.json
        limite_mensal = dados.get('limite_mensal')
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    UPDATE orcamentos 
                    SET limite_mensal = ?
                    WHERE id = ? AND user_id = ?
                ''', (limite_mensal, id, user_id))
                
            return jsonify({'success': True, 'message': 'Orçamento atualizado com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao atualizar orçamento'}), 500
    
    elif request.method == 'DELETE':
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('UPDATE orcamentos SET ativo = 0 WHERE id = ? AND user_id = ?', (id, user_id))
                
            return jsonify({'success': True, 'message': 'Orçamento removido com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao remover orçamento'}), 500
