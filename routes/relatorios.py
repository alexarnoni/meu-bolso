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

relatorios_bp = Blueprint('relatorios', __name__)

@relatorios_bp.route('/api/relatorios/resumo-periodo')
def api_relatorio_resumo_periodo():
    data_inicio = request.args.get('data_inicio')
    data_fim = request.args.get('data_fim')
    user_id = session.get('user_id')
    
    if not data_inicio or not data_fim:
        return jsonify({'success': False, 'error': 'Data início e fim são obrigatórias'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Resumo geral do período
        cursor.execute('''
            SELECT 
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as total_receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as total_despesas,
                COUNT(CASE WHEN tipo = 'receita' THEN 1 END) as qtd_receitas,
                COUNT(CASE WHEN tipo = 'despesa' THEN 1 END) as qtd_despesas
            FROM transacoes 
            WHERE user_id = ? AND data_transacao BETWEEN ? AND ?
        ''', (user_id, data_inicio, data_fim))
        
        resumo = cursor.fetchone()
        
        # Gastos por categoria
        cursor.execute('''
            SELECT categoria, SUM(valor) as total
            FROM transacoes 
            WHERE user_id = ? AND tipo = 'despesa' AND data_transacao BETWEEN ? AND ?
            GROUP BY categoria
            ORDER BY total DESC
        ''', (user_id, data_inicio, data_fim))
        
        gastos_categoria = [dict(row) for row in cursor.fetchall()]
        
        # Receitas por categoria
        cursor.execute('''
            SELECT categoria, SUM(valor) as total
            FROM transacoes 
            WHERE user_id = ? AND tipo = 'receita' AND data_transacao BETWEEN ? AND ?
            GROUP BY categoria
            ORDER BY total DESC
        ''', (user_id, data_inicio, data_fim))
        
        receitas_categoria = [dict(row) for row in cursor.fetchall()]
        
        # Transações por dia
        cursor.execute('''
            SELECT DATE(data_transacao) as data, 
                   SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                   SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ? AND data_transacao BETWEEN ? AND ?
            GROUP BY DATE(data_transacao)
            ORDER BY data
        ''', (user_id, data_inicio, data_fim))
        
        transacoes_dia = [dict(row) for row in cursor.fetchall()]
    
    return jsonify({
        'resumo': {
            'total_receitas': float(resumo['total_receitas']) if resumo['total_receitas'] else 0.0,
            'total_despesas': float(resumo['total_despesas']) if resumo['total_despesas'] else 0.0,
            'saldo': float(resumo['total_receitas'] or 0) - float(resumo['total_despesas'] or 0),
            'qtd_receitas': resumo['qtd_receitas'],
            'qtd_despesas': resumo['qtd_despesas']
        },
        'gastos_categoria': gastos_categoria,
        'receitas_categoria': receitas_categoria,
        'transacoes_dia': transacoes_dia
    })

@relatorios_bp.route('/api/relatorios/evolucao-mensal')
def api_relatorio_evolucao_mensal():
    ano = request.args.get('ano', type=int)
    user_id = session.get('user_id')
    
    if not ano:
        return jsonify({'success': False, 'error': 'Ano é obrigatório'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT 
                mes,
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas,
                COUNT(CASE WHEN tipo = 'receita' THEN 1 END) as qtd_receitas,
                COUNT(CASE WHEN tipo = 'despesa' THEN 1 END) as qtd_despesas
            FROM transacoes 
            WHERE user_id = ? AND ano = ?
            GROUP BY mes
            ORDER BY mes
        ''', (user_id, ano))
        
        evolucao = []
        for row in cursor.fetchall():
            mes_data = dict(row)
            mes_data['receitas'] = float(mes_data['receitas'])
            mes_data['despesas'] = float(mes_data['despesas'])
            mes_data['saldo'] = mes_data['receitas'] - mes_data['despesas']
            evolucao.append(mes_data)
    
    return jsonify(evolucao)

@relatorios_bp.route('/api/relatorios/top-categorias')
def api_relatorio_top_categorias():
    tipo = request.args.get('tipo', 'despesa')  # receita ou despesa
    limite = request.args.get('limite', 10, type=int)
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT categoria, SUM(valor) as total, COUNT(*) as qtd_transacoes
            FROM transacoes 
            WHERE user_id = ? AND tipo = ?
            GROUP BY categoria
            ORDER BY total DESC
            LIMIT ?
        ''', (user_id, tipo, limite))
        
        top_categorias = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(top_categorias)
