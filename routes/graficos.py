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

graficos_bp = Blueprint('graficos', __name__)

@graficos_bp.route('/api/graficos/categorias')
def api_graficos_categorias():
    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        query = '''
            SELECT categoria, SUM(valor) as total
            FROM transacoes 
            WHERE user_id = ? AND tipo = 'despesa'
        '''
        params = [user_id]
        
        if mes and ano:
            query += ' AND mes = ? AND ano = ?'
            params.extend([mes, ano])
        
        query += ' GROUP BY categoria ORDER BY total DESC'
        
        cursor.execute(query, params)
        dados = cursor.fetchall()
    
    labels = [row['categoria'] for row in dados]
    values = [float(row['total']) for row in dados]
    
    return jsonify({
        'labels': labels,
        'values': values
    })

@graficos_bp.route('/api/graficos/mensal')
def api_graficos_mensal():
    ano = request.args.get('ano', type=int)
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        query = '''
            SELECT mes, 
                   SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                   SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ? AND ano = ?
            GROUP BY mes
            ORDER BY mes
        '''
        
        cursor.execute(query, (user_id, ano))
        dados = cursor.fetchall()
    
    meses = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 
             'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']
    
    labels = [meses[mes-1] for mes in range(1, 13)]
    receitas = [0.0] * 12
    despesas = [0.0] * 12
    
    for row in dados:
        mes_idx = row['mes'] - 1
        receitas[mes_idx] = float(row['receitas'])
        despesas[mes_idx] = float(row['despesas'])
    
    return jsonify({
        'labels': labels,
        'receitas': receitas,
        'despesas': despesas
    })

@graficos_bp.route('/api/graficos/comparativo')
def api_graficos_comparativo():
    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    user_id = session.get('user_id')
    
    # Mês anterior
    mes_anterior = mes - 1 if mes > 1 else 12
    ano_anterior = ano if mes > 1 else ano - 1
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Dados do mês atual
        query_atual = '''
            SELECT 
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ? AND mes = ? AND ano = ?
        '''
        cursor.execute(query_atual, (user_id, mes, ano))
        atual = cursor.fetchone()
        
        # Dados do mês anterior
        query_anterior = '''
            SELECT 
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ? AND mes = ? AND ano = ?
        '''
        cursor.execute(query_anterior, (user_id, mes_anterior, ano_anterior))
        anterior = cursor.fetchone()
    
    return jsonify({
        'atual': {
            'receitas': float(atual['receitas']) if atual['receitas'] else 0.0,
            'despesas': float(atual['despesas']) if atual['despesas'] else 0.0
        },
        'anterior': {
            'receitas': float(anterior['receitas']) if anterior['receitas'] else 0.0,
            'despesas': float(anterior['despesas']) if anterior['despesas'] else 0.0
        }
    })
