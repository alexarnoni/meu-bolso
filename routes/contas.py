from flask import Blueprint, request, jsonify, session
from models.database import get_db

contas_bp = Blueprint('contas', __name__)

@contas_bp.route('/api/contas', methods=['GET', 'POST'])
def api_contas():
    if request.method == 'POST':
        dados = request.json
        nome = dados.get('nome')
        saldo_atual = dados.get('saldo_atual', 0.0)
        cor = dados.get('cor', '#3B82F6')
        
        if not nome:
            return jsonify({'success': False, 'error': 'Nome da conta é obrigatório'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO contas (nome, saldo_atual, cor)
                    VALUES (?, ?, ?)
                ''', (nome, saldo_atual, cor))
                
            return jsonify({'success': True, 'message': 'Conta criada com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao criar conta'}), 500
    
    # GET - listar contas
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT id, nome, saldo_atual, cor, ativo FROM contas WHERE ativo = 1 ORDER BY nome')
        contas = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(contas)

@contas_bp.route('/api/contas/<int:id>', methods=['DELETE'])
def api_deletar_conta(id):
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE contas SET ativo = 0 WHERE id = ?', (id,))
    
    return jsonify({'success': True})

@contas_bp.route('/api/contas/saldos', methods=['POST'])
def api_atualizar_saldos():
    dados = request.json
    alteracoes = dados['alteracoes']
    
    with get_db() as conn:
        cursor = conn.cursor()
        for conta_id, novo_saldo in alteracoes.items():
            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ?', (novo_saldo, conta_id))
    
    return jsonify({'success': True})
