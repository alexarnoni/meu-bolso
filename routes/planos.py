"""
Rotas para gerenciamento de planos
"""
from flask import Blueprint, jsonify, request, session
from db_core import get_db
from datetime import datetime, timedelta
from functools import wraps

bp = Blueprint('planos', __name__)

# Limites dos planos
PLAN_LIMITS = {
    'free': {
        'contas_max': 2,
        'transacoes_mes_max': 50,
        'categorias_custom_max': 3,
        'historico_meses': 3
    },
    'pro': {
        'contas_max': None,  # Ilimitado
        'transacoes_mes_max': None,
        'categorias_custom_max': None,
        'historico_meses': None
    }
}

def get_user_plan(username):
    """Retorna o plano atual do usuário"""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT plan, plan_expires_at 
            FROM usuarios 
            WHERE username = ?
        ''', (username,))
        
        row = cursor.fetchone()
        if not row:
            return 'free', None
        
        plan = row['plan']
        expires_at = row['plan_expires_at']
        
        # Verificar se o trial expirou
        if expires_at:
            expires = datetime.fromisoformat(expires_at)
            if datetime.now() > expires:
                # Trial expirado, voltar para free
                cursor.execute('''
                    UPDATE usuarios 
                    SET plan = 'free', plan_expires_at = NULL 
                    WHERE username = ?
                ''', (username,))
                conn.commit()
                return 'free', None
        
        return plan, expires_at

def check_plan_limit(limit_type):
    """Decorator para verificar limites do plano"""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            # Apenas verificar limites em requisições POST (criar novos itens)
            if request.method != 'POST':
                return f(*args, **kwargs)
            
            if 'user_id' not in session:
                return jsonify({'error': 'Não autenticado'}), 401
            
            username = session['user_id']
            plan, _ = get_user_plan(username)
            
            # Obter limite do plano
            limit = PLAN_LIMITS[plan].get(limit_type)
            
            # Se for None (ilimitado), permitir
            if limit is None:
                return f(*args, **kwargs)
            
            # Verificar limite específico
            with get_db() as conn:
                cursor = conn.cursor()
                
                if limit_type == 'contas_max':
                    cursor.execute('''
                        SELECT COUNT(*) as total 
                        FROM contas 
                        WHERE user_id = ? AND ativo = 1
                    ''', (username,))
                    
                elif limit_type == 'transacoes_mes_max':
                    now = datetime.now()
                    cursor.execute('''
                        SELECT COUNT(*) as total 
                        FROM transacoes 
                        WHERE user_id = ? AND mes = ? AND ano = ?
                    ''', (username, now.month, now.year))
                
                elif limit_type == 'categorias_custom_max':
                    cursor.execute('''
                        SELECT COUNT(*) as total 
                        FROM categorias 
                        WHERE user_id = ?
                    ''', (username,))
                
                row = cursor.fetchone()
                current = row['total'] if row else 0
                
                if current >= limit:
                    return jsonify({
                        'error': 'Limite do plano atingido',
                        'limit': limit,
                        'current': current,
                        'plan': plan,
                        'upgrade_message': f'Faça upgrade para PRO e tenha acesso ilimitado!'
                    }), 403
            
            return f(*args, **kwargs)
        return wrapped
    return decorator

@bp.route('/api/user/plan', methods=['GET'])
def get_plan():
    """Retorna informações do plano do usuário"""
    if 'user_id' not in session:
        return jsonify({'error': 'Não autenticado'}), 401
    
    username = session['user_id']
    plan, expires_at = get_user_plan(username)
    
    # Calcular uso atual
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Contas
        cursor.execute('''
            SELECT COUNT(*) as total 
            FROM contas 
            WHERE user_id = ? AND ativo = 1
        ''', (username,))
        contas_count = cursor.fetchone()['total']
        
        # Transações do mês
        now = datetime.now()
        cursor.execute('''
            SELECT COUNT(*) as total 
            FROM transacoes 
            WHERE user_id = ? AND mes = ? AND ano = ?
        ''', (username, now.month, now.year))
        transacoes_count = cursor.fetchone()['total']
    
    limits = PLAN_LIMITS[plan]
    
    return jsonify({
        'plan': plan,
        'expires_at': expires_at,
        'is_trial': expires_at is not None,
        'limits': limits,
        'usage': {
            'contas': contas_count,
            'transacoes_mes': transacoes_count
        }
    })

@bp.route('/api/user/upgrade', methods=['POST'])
def upgrade_plan():
    """Upgrade de plano (mock - sem pagamento real)"""
    if 'user_id' not in session:
        return jsonify({'error': 'Não autenticado'}), 401
    
    data = request.get_json()
    new_plan = data.get('plan', 'pro')
    is_trial = data.get('trial', False)
    
    if new_plan not in ['free', 'pro']:
        return jsonify({'error': 'Plano inválido'}), 400
    
    username = session['user_id']
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        if is_trial:
            # Trial de 7 dias
            expires_at = (datetime.now() + timedelta(days=7)).isoformat()
            cursor.execute('''
                UPDATE usuarios 
                SET plan = ?, plan_expires_at = ? 
                WHERE username = ?
            ''', (new_plan, expires_at, username))
            message = f'Trial de 7 dias ativado! Expira em {expires_at[:10]}'
        else:
            # Upgrade permanente (simulado)
            cursor.execute('''
                UPDATE usuarios 
                SET plan = ?, plan_expires_at = NULL 
                WHERE username = ?
            ''', (new_plan, username))
            message = f'Plano {new_plan.upper()} ativado com sucesso!'
        
        conn.commit()
    
    return jsonify({
        'success': True,
        'plan': new_plan,
        'message': message
    })

@bp.route('/api/user/downgrade', methods=['POST'])
def downgrade_plan():
    """Downgrade para plano free"""
    if 'user_id' not in session:
        return jsonify({'error': 'Não autenticado'}), 401
    
    username = session['user_id']
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            UPDATE usuarios 
            SET plan = 'free', plan_expires_at = NULL 
            WHERE username = ?
        ''', (username,))
        conn.commit()
    
    return jsonify({
        'success': True,
        'plan': 'free',
        'message': 'Plano alterado para Free'
    })
