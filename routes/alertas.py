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

alertas_bp = Blueprint('alertas', __name__)

@alertas_bp.route('/api/alertas', methods=['GET'])
def api_alertas():
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Alertas de orçamento estourado
        cursor.execute('''
            SELECT o.categoria, o.limite_mensal, 
                   COALESCE(SUM(t.valor), 0) as gasto_atual,
                   o.mes, o.ano
            FROM orcamentos o
            LEFT JOIN transacoes t ON o.user_id = t.user_id 
                AND o.categoria = t.categoria 
                AND o.mes = t.mes 
                AND o.ano = t.ano 
                AND t.tipo = 'despesa'
            WHERE o.user_id = ? AND o.ativo = 1
            GROUP BY o.id
            HAVING gasto_atual > o.limite_mensal
        ''', (user_id,))
        
        orcamentos_estourados = []
        for row in cursor.fetchall():
            alerta = dict(row)
            alerta['gasto_atual'] = float(alerta['gasto_atual'])
            alerta['limite_mensal'] = float(alerta['limite_mensal'])
            alerta['excesso'] = alerta['gasto_atual'] - alerta['limite_mensal']
            alerta['tipo'] = 'orcamento_estourado'
            orcamentos_estourados.append(alerta)
        
        # Alertas de orçamento próximo do limite (80% ou mais)
        cursor.execute('''
            SELECT o.categoria, o.limite_mensal, 
                   COALESCE(SUM(t.valor), 0) as gasto_atual,
                   o.mes, o.ano
            FROM orcamentos o
            LEFT JOIN transacoes t ON o.user_id = t.user_id 
                AND o.categoria = t.categoria 
                AND o.mes = t.mes 
                AND o.ano = t.ano 
                AND t.tipo = 'despesa'
            WHERE o.user_id = ? AND o.ativo = 1
            GROUP BY o.id
            HAVING gasto_atual >= (o.limite_mensal * 0.8) AND gasto_atual < o.limite_mensal
        ''', (user_id,))
        
        orcamentos_proximo_limite = []
        for row in cursor.fetchall():
            alerta = dict(row)
            alerta['gasto_atual'] = float(alerta['gasto_atual'])
            alerta['limite_mensal'] = float(alerta['limite_mensal'])
            alerta['percentual'] = (alerta['gasto_atual'] / alerta['limite_mensal']) * 100
            alerta['tipo'] = 'orcamento_proximo_limite'
            orcamentos_proximo_limite.append(alerta)
        
        # Alertas de saldo baixo nas contas (menos de R$ 100)
        cursor.execute('''
            SELECT nome, saldo_atual, cor
            FROM contas 
            WHERE user_id = ? AND ativo = 1 AND saldo_atual < 100
            ORDER BY saldo_atual ASC
        ''', (user_id,))
        
        contas_saldo_baixo = []
        for row in cursor.fetchall():
            alerta = dict(row)
            alerta['saldo_atual'] = float(alerta['saldo_atual'])
            alerta['tipo'] = 'saldo_baixo'
            contas_saldo_baixo.append(alerta)
        
        # Alertas de metas próximas do prazo (menos de 7 dias)
        cursor.execute('''
            SELECT nome, valor_alvo, valor_atual, data_limite, categoria
            FROM metas 
            WHERE user_id = ? AND ativo = 1 
            AND data_limite <= date('now', '+7 days')
            AND data_limite >= date('now')
            ORDER BY data_limite ASC
        ''', (user_id,))
        
        metas_proximo_prazo = []
        for row in cursor.fetchall():
            alerta = dict(row)
            alerta['valor_alvo'] = float(alerta['valor_alvo'])
            alerta['valor_atual'] = float(alerta['valor_atual'])
            alerta['progresso'] = (alerta['valor_atual'] / alerta['valor_alvo']) * 100 if alerta['valor_alvo'] > 0 else 0
            alerta['tipo'] = 'meta_proximo_prazo'
            metas_proximo_prazo.append(alerta)
    
    # Combinar todos os alertas
    todos_alertas = []
    todos_alertas.extend(orcamentos_estourados)
    todos_alertas.extend(orcamentos_proximo_limite)
    todos_alertas.extend(contas_saldo_baixo)
    todos_alertas.extend(metas_proximo_prazo)
    
    return jsonify({
        'alertas': todos_alertas,
        'total': len(todos_alertas),
        'por_tipo': {
            'orcamento_estourado': len(orcamentos_estourados),
            'orcamento_proximo_limite': len(orcamentos_proximo_limite),
            'saldo_baixo': len(contas_saldo_baixo),
            'meta_proximo_prazo': len(metas_proximo_prazo)
        }
    })

@alertas_bp.route('/api/alertas/marcar-lido', methods=['POST'])
def api_marcar_alerta_lido():
    dados = request.json
    tipo_alerta = dados.get('tipo')
    user_id = session.get('user_id')
    
    # Por enquanto, apenas retorna sucesso
    # Em uma implementação mais avançada, salvaria no banco quais alertas foram lidos
    return jsonify({'success': True, 'message': 'Alerta marcado como lido'})
