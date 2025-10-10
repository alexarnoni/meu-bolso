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

resumo_bp = Blueprint('resumo', __name__)

@resumo_bp.route('/api/resumo')
def api_resumo():
    user_id = session.get('user_id')
    if not user_id:
        # Return default data for demo purposes
        return jsonify({
            'receitas': 0.0,
            'despesas': 0.0,
            'economia': 0.0,
            'saldo': 0.0,
            'contas': []
        })
    
    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Query base
        query = '''
            SELECT 
                SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END) as receitas,
                SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END) as despesas
            FROM transacoes 
            WHERE user_id = ? AND ativo = 1
        '''
        params = [user_id]
        
        if mes and ano:
            query += ' AND mes = ? AND ano = ?'
            params.extend([mes, ano])
        
        print(f"Query: {query}")  # Debug
        print(f"Params: {params}")  # Debug
        
        cursor.execute(query, params)
        resultado = cursor.fetchone()
        
        print(f"Resultado: {resultado}")  # Debug
        
        receitas = float(resultado[0]) if resultado[0] else 0.0
        despesas = float(resultado[1]) if resultado[1] else 0.0
        economia = receitas - despesas
        
        # Buscar saldo das contas DO USUÁRIO
        cursor.execute('SELECT SUM(saldo_atual) as saldo FROM contas WHERE ativo = 1 AND user_id = ?', (user_id,))
        saldo_result = cursor.fetchone()
        saldo = float(saldo_result[0]) if saldo_result[0] else 0.0
        
        # Buscar contas DO USUÁRIO para dashboard
        cursor.execute('SELECT id, nome, saldo_atual, cor FROM contas WHERE ativo = 1 AND user_id = ? ORDER BY nome', (user_id,))
        contas = [dict(row) for row in cursor.fetchall()]
    
    resultado = {
        'receitas': receitas,
        'despesas': despesas,
        'economia': economia,
        'saldo': saldo,
        'contas': contas
    }
    
    print(f"Resumo retornado: {resultado}")  # Debug
    
    return jsonify(resultado)
