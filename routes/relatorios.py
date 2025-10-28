"""Rotas de relatórios.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db
from utils.security import login_required

relatorios_bp = Blueprint('relatorios', __name__)

@relatorios_bp.route('/api/relatorios/resumo-periodo')
@login_required
def api_relatorio_resumo_periodo():
    mes_inicio = request.args.get('mes_inicio', type=int)
    ano_inicio = request.args.get('ano_inicio', type=int)
    mes_fim = request.args.get('mes_fim', type=int)
    ano_fim = request.args.get('ano_fim', type=int)
    user_id = session.get('user_id')
    
    if not all([mes_inicio, ano_inicio, mes_fim, ano_fim]):
        return jsonify({'success': False, 'error': 'Período completo é obrigatório (mes_inicio, ano_inicio, mes_fim, ano_fim)'}), 400
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Resumo geral do período usando mes/ano
        cursor.execute('''
            SELECT 
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as total_receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as total_despesas,
                COUNT(CASE WHEN tipo = 'receita' THEN 1 END) as qtd_receitas,
                COUNT(CASE WHEN tipo = 'despesa' THEN 1 END) as qtd_despesas
            FROM transacoes 
            WHERE user_id = ? 
              AND ((ano > ?) OR (ano = ? AND mes >= ?))
              AND ((ano < ?) OR (ano = ? AND mes <= ?))
        ''', (user_id, ano_inicio, ano_inicio, mes_inicio, ano_fim, ano_fim, mes_fim))
        
        resumo = cursor.fetchone()
        
        # Gastos por categoria
        cursor.execute('''
            SELECT categoria, SUM(valor) as total
            FROM transacoes 
            WHERE user_id = ? AND tipo = 'despesa'
              AND ((ano > ?) OR (ano = ? AND mes >= ?))
              AND ((ano < ?) OR (ano = ? AND mes <= ?))
            GROUP BY categoria
            ORDER BY total DESC
        ''', (user_id, ano_inicio, ano_inicio, mes_inicio, ano_fim, ano_fim, mes_fim))
        
        gastos_categoria = [dict(row) for row in cursor.fetchall()]
        
        # Receitas por categoria
        cursor.execute('''
            SELECT categoria, SUM(valor) as total
            FROM transacoes 
            WHERE user_id = ? AND tipo = 'receita'
              AND ((ano > ?) OR (ano = ? AND mes >= ?))
              AND ((ano < ?) OR (ano = ? AND mes <= ?))
            GROUP BY categoria
            ORDER BY total DESC
        ''', (user_id, ano_inicio, ano_inicio, mes_inicio, ano_fim, ano_fim, mes_fim))
        
        receitas_categoria = [dict(row) for row in cursor.fetchall()]
        
        # Transações agrupadas por mês (já que não temos data_transacao)
        cursor.execute('''
            SELECT ano || '-' || PRINTF('%02d', mes) as periodo,
                   SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                   SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ?
              AND ((ano > ?) OR (ano = ? AND mes >= ?))
              AND ((ano < ?) OR (ano = ? AND mes <= ?))
            GROUP BY ano, mes
            ORDER BY ano, mes
        ''', (user_id, ano_inicio, ano_inicio, mes_inicio, ano_fim, ano_fim, mes_fim))
        
        transacoes_periodo = [dict(row) for row in cursor.fetchall()]
    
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
        'transacoes_periodo': transacoes_periodo
    })

@relatorios_bp.route('/api/relatorios/evolucao-mensal')
@login_required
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
@login_required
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
