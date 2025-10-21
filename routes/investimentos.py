"""Rotas de investimentos.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db
from utils.security import csrf_protect, login_required

investimentos_bp = Blueprint('investimentos', __name__)

@investimentos_bp.route('/api/investimentos', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_investimentos():
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        dados = request.json
        
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO investimentos (user_id, nome, tipo, valor_investido, valor_atual, 
                                         data_investimento, instituicao, observacoes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (user_id, dados['nome'], dados['tipo'], dados['valor_investido'], 
                  dados['valor_atual'], dados['data_investimento'], 
                  dados.get('instituicao'), dados.get('observacoes')))
        
        return jsonify({'success': True})
    
    # GET
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM investimentos 
            WHERE user_id = ? AND ativo = 1 
            ORDER BY data_investimento DESC
        ''', (user_id,))
        
        investimentos = []
        for row in cursor.fetchall():
            inv = dict(row)
            inv['rendimento'] = inv['valor_atual'] - inv['valor_investido']
            inv['percentual'] = (inv['rendimento'] / inv['valor_investido'] * 100) if inv['valor_investido'] > 0 else 0
            investimentos.append(inv)
    
    return jsonify(investimentos)

@investimentos_bp.route('/api/investimentos/<int:id>', methods=['PUT', 'DELETE'])
@login_required
@csrf_protect
def api_investimento(id):
    user_id = session.get('user_id')
    
    if request.method == 'DELETE':
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute('UPDATE investimentos SET ativo = 0 WHERE id = ? AND user_id = ?', (id, user_id))
        return jsonify({'success': True})
    
    # PUT
    dados = request.json
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE investimentos 
            SET nome = ?, tipo = ?, valor_investido = ?, valor_atual = ?, 
                data_investimento = ?, instituicao = ?, observacoes = ?
            WHERE id = ? AND user_id = ?
        ''', (dados['nome'], dados['tipo'], dados['valor_investido'], dados['valor_atual'],
              dados['data_investimento'], dados.get('instituicao'), dados.get('observacoes'), id, user_id))
    
    return jsonify({'success': True})

@investimentos_bp.route('/api/investimentos/resumo')
@login_required
def api_investimentos_resumo():
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT 
                SUM(valor_investido) as total_investido,
                SUM(valor_atual) as total_atual,
                tipo
            FROM investimentos 
            WHERE user_id = ? AND ativo = 1
            GROUP BY tipo
        ''', (user_id,))
        
        por_tipo = [dict(row) for row in cursor.fetchall()]
        
        cursor.execute('''
            SELECT 
                SUM(valor_investido) as total_investido,
                SUM(valor_atual) as total_atual
            FROM investimentos 
            WHERE user_id = ? AND ativo = 1
        ''', (user_id,))
        
        totais = cursor.fetchone()
    
    total_investido = totais['total_investido'] or 0
    total_atual = totais['total_atual'] or 0
    rendimento = total_atual - total_investido
    percentual = (rendimento / total_investido * 100) if total_investido > 0 else 0
    
    return jsonify({
        'total_investido': total_investido,
        'total_atual': total_atual,
        'rendimento': rendimento,
        'percentual': percentual,
        'por_tipo': por_tipo
    })
