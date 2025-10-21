"""Rotas de transferências.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db
from datetime import datetime
from utils.security import csrf_protect, login_required

transferencias_bp = Blueprint('transferencias', __name__)

@transferencias_bp.route('/api/transferencias', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_transferencias():
    if request.method == 'POST':
        dados = request.json
        conta_origem = dados.get('conta_origem')
        conta_destino = dados.get('conta_destino')
        valor = dados.get('valor')
        descricao = dados.get('descricao', 'Transferência entre contas')
        user_id = session.get('user_id')
        
        if not conta_origem or not conta_destino or not valor:
            return jsonify({'success': False, 'error': 'Conta origem, destino e valor são obrigatórios'}), 400
        
        if conta_origem == conta_destino:
            return jsonify({'success': False, 'error': 'Conta origem e destino devem ser diferentes'}), 400
        
        if valor <= 0:
            return jsonify({'success': False, 'error': 'Valor deve ser maior que zero'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se as contas existem e pertencem ao usuário
                cursor.execute('SELECT id, saldo_atual FROM contas WHERE id IN (?, ?) AND ativo = 1 AND user_id = ?', (conta_origem, conta_destino, user_id))
                contas = {row['id']: row['saldo_atual'] for row in cursor.fetchall()}
                
                if conta_origem not in contas or conta_destino not in contas:
                    return jsonify({'success': False, 'error': 'Conta não encontrada'}), 400
                
                if contas[conta_origem] < valor:
                    return jsonify({'success': False, 'error': 'Saldo insuficiente na conta origem'}), 400
                
                # Criar transferência
                cursor.execute('''
                    INSERT INTO transferencias (user_id, conta_origem, conta_destino, valor, descricao, data_transferencia)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (user_id, conta_origem, conta_destino, valor, descricao, datetime.now().strftime('%Y-%m-%d')))
                
                # Atualizar saldos das contas
                cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', (valor, conta_origem, user_id))
                cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', (valor, conta_destino, user_id))
                
            return jsonify({'success': True, 'message': 'Transferência realizada com sucesso!'})
        except Exception as e:
            return jsonify({'success': False, 'error': 'Erro ao realizar transferência'}), 500
    
    # GET - listar transferências
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT t.*, 
                   co.nome as conta_origem_nome, co.cor as conta_origem_cor,
                   cd.nome as conta_destino_nome, cd.cor as conta_destino_cor
            FROM transferencias t
            LEFT JOIN contas co ON t.conta_origem = co.id
            LEFT JOIN contas cd ON t.conta_destino = cd.id
            WHERE t.user_id = ?
            ORDER BY t.data_transferencia DESC
        ''', (user_id,))
        
        transferencias = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(transferencias)

@transferencias_bp.route('/api/transferencias/<int:id>', methods=['DELETE'])
@login_required
@csrf_protect
def api_deletar_transferencia(id):
    user_id = session.get('user_id')
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Buscar dados da transferência
            cursor.execute('''
                SELECT conta_origem, conta_destino, valor 
                FROM transferencias 
                WHERE id = ? AND user_id = ?
            ''', (id, user_id))
            
            transferencia = cursor.fetchone()
            if not transferencia:
                return jsonify({'success': False, 'error': 'Transferência não encontrada'}), 404
            
            # Reverter saldos das contas
            cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', (transferencia['valor'], transferencia['conta_origem'], user_id))
            cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', (transferencia['valor'], transferencia['conta_destino'], user_id))
            
            # Deletar transferência
            cursor.execute('DELETE FROM transferencias WHERE id = ? AND user_id = ?', (id, user_id))
            
        return jsonify({'success': True, 'message': 'Transferência removida com sucesso!'})
    except Exception as e:
        return jsonify({'success': False, 'error': 'Erro ao remover transferência'}), 500
