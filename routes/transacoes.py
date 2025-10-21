"""Rotas de transações.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db

import uuid

from utils.security import csrf_protect, login_required

transacoes_bp = Blueprint('transacoes', __name__)

@transacoes_bp.route('/api/transacoes', methods=['GET', 'POST'])
@login_required
@csrf_protect
def api_transacoes():
    if request.method == 'POST':
        dados = request.json
        
        with get_db() as conn:
            cursor = conn.cursor()
            
            user_id = session.get('user_id')
            
            if dados.get('is_parcelamento', False):
                # Criar parcelamento
                parcela_id = str(uuid.uuid4())
                total_parcelas = dados['total_parcelas']
                valor_parcela = dados['valor_total'] / total_parcelas
                
                for i in range(total_parcelas):
                    # Calcular mês/ano da parcela
                    mes_parcela = dados['mes'] + i
                    ano_parcela = dados['ano']
                    
                    # Ajustar ano se passar de dezembro
                    while mes_parcela > 12:
                        mes_parcela -= 12
                        ano_parcela += 1
                    
                    cursor.execute('''
                        INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago, 
                                             is_parcelamento, parcela_atual, total_parcelas, parcela_id, valor_original)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        user_id,
                        dados['tipo'],
                        f"{dados['descricao']} ({i+1}/{total_parcelas})",
                        valor_parcela,
                        dados['categoria'],
                        dados['conta_id'],
                        mes_parcela,
                        ano_parcela,
                        dados['pago'],
                        True,
                        i + 1,
                        total_parcelas,
                        parcela_id,
                        dados['valor_total']
                    ))
                    
                    # Atualizar saldo da conta para cada parcela
                    if dados['tipo'] == 'receita':
                        cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', 
                                     (valor_parcela, dados['conta_id'], user_id))
                    elif dados['tipo'] == 'despesa':
                        cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', 
                                     (valor_parcela, dados['conta_id'], user_id))
            else:
                # Transação normal
                cursor.execute('''
                    INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    user_id,
                    dados['tipo'],
                    dados['descricao'],
                    dados['valor'],
                    dados['categoria'],
                    dados['conta_id'],
                    dados['mes'],
                    dados['ano'],
                    dados['pago']
                ))
                
                # Atualizar saldo da conta (LÓGICA DIFERENTE PARA CARTÃO)
                cursor.execute('SELECT tipo_conta FROM contas WHERE id = ? AND user_id = ?', (dados['conta_id'], user_id))
                conta = cursor.fetchone()

                if conta:
                    tipo_conta = conta['tipo_conta']
                    
                    # LÓGICA DIFERENTE POR TIPO
                    if tipo_conta == 'corrente':
                        # Conta corrente: atualiza saldo normalmente
                        if dados['tipo'] == 'receita':
                            cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', 
                                         (dados['valor'], dados['conta_id'], user_id))
                        elif dados['tipo'] == 'despesa':
                            cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', 
                                         (dados['valor'], dados['conta_id'], user_id))
                    
                    elif tipo_conta == 'cartao':
                        # Cartão: não atualiza saldo agora, só quando pagar a fatura
                        # O saldo do cartão representa o "limite usado"
                        # Mas NÃO afeta o saldo (que é sempre 0 para cartões)
                        pass  # Não faz nada no saldo
        
        return jsonify({'success': True})
    
    # GET - buscar transações
    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    user_id = session.get('user_id')
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        query = '''
            SELECT t.*, c.nome as conta_nome, c.cor as conta_cor 
            FROM transacoes t 
            LEFT JOIN contas c ON t.conta_id = c.id 
            WHERE t.user_id = ?
        '''
        params = [user_id]
        
        if mes and ano:
            query += ' AND t.mes = ? AND t.ano = ?'
            params.extend([mes, ano])
        
        query += ' ORDER BY t.criado_em DESC'
        
        cursor.execute(query, params)
        transacoes = [dict(row) for row in cursor.fetchall()]
    
    return jsonify(transacoes)

@transacoes_bp.route('/api/transacoes/<int:id>', methods=['DELETE'])
@login_required
@csrf_protect
def api_deletar_transacao(id):
    user_id = session.get('user_id')
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Buscar a transação antes de deletar para reverter o saldo
        cursor.execute('SELECT tipo, valor, conta_id FROM transacoes WHERE id = ? AND user_id = ?', (id, user_id))
        transacao = cursor.fetchone()
        
        if transacao:
            # Reverter o saldo da conta
            if transacao['tipo'] == 'receita':
                cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', 
                             (transacao['valor'], transacao['conta_id'], user_id))
            elif transacao['tipo'] == 'despesa':
                cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', 
                             (transacao['valor'], transacao['conta_id'], user_id))
        
        cursor.execute('DELETE FROM transacoes WHERE id = ? AND user_id = ?', (id, user_id))
    
    return jsonify({'success': True})

@transacoes_bp.route('/api/transacoes/<int:id>/toggle', methods=['POST'])
@login_required
@csrf_protect
def api_toggle_transacao(id):
    user_id = session.get('user_id')
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Buscar a transação atual
        cursor.execute('SELECT tipo, valor, conta_id, pago FROM transacoes WHERE id = ? AND user_id = ?', (id, user_id))
        transacao = cursor.fetchone()
        
        if transacao:
            # Atualizar o status da transação
            cursor.execute('UPDATE transacoes SET pago = NOT pago WHERE id = ? AND user_id = ?', (id, user_id))
            
            # Atualizar o saldo da conta baseado na mudança de status
            if transacao['pago']:  # Se estava pago e agora não está mais
                if transacao['tipo'] == 'receita':
                    cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', 
                                 (transacao['valor'], transacao['conta_id'], user_id))
                elif transacao['tipo'] == 'despesa':
                    cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', 
                                 (transacao['valor'], transacao['conta_id'], user_id))
            else:  # Se não estava pago e agora está
                if transacao['tipo'] == 'receita':
                    cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', 
                                 (transacao['valor'], transacao['conta_id'], user_id))
                elif transacao['tipo'] == 'despesa':
                    cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', 
                                 (transacao['valor'], transacao['conta_id'], user_id))
    
    return jsonify({'success': True})

@transacoes_bp.route('/api/transacoes/<int:id>', methods=['PUT'])
@login_required
@csrf_protect
def api_editar_transacao(id):
    """Editar uma transação existente"""
    user_id = session.get('user_id')
    dados = request.json
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Buscar transação atual
        cursor.execute('''
            SELECT tipo, valor, conta_id, pago, mes, ano
            FROM transacoes 
            WHERE id = ? AND user_id = ?
        ''', (id, user_id))
        transacao_antiga = cursor.fetchone()
        
        if not transacao_antiga:
            return jsonify({'success': False, 'error': 'Transação não encontrada'}), 404
        
        # Extrair dados novos
        nova_descricao = dados.get('descricao')
        novo_valor = float(dados.get('valor', 0))
        nova_categoria = dados.get('categoria')
        nova_conta_id = int(dados.get('conta_id'))
        novo_mes = int(dados.get('mes'))
        novo_ano = int(dados.get('ano'))
        novo_pago = dados.get('pago', False)
        
        # Validações
        if novo_valor <= 0:
            return jsonify({'success': False, 'error': 'Valor deve ser maior que zero'}), 400
        
        if not nova_descricao or not nova_categoria:
            return jsonify({'success': False, 'error': 'Descrição e categoria são obrigatórios'}), 400
        
        # 1. Reverter impacto da transação antiga no saldo (se estava paga)
        if transacao_antiga['pago']:
            # Verificar tipo da conta antiga
            cursor.execute('SELECT tipo_conta FROM contas WHERE id = ? AND user_id = ?', (transacao_antiga['conta_id'], user_id))
            conta_antiga = cursor.fetchone()
            
            if conta_antiga and conta_antiga['tipo_conta'] == 'corrente':
                if transacao_antiga['tipo'] == 'receita':
                    cursor.execute('''
                        UPDATE contas 
                        SET saldo_atual = saldo_atual - ? 
                        WHERE id = ? AND user_id = ?
                    ''', (transacao_antiga['valor'], transacao_antiga['conta_id'], user_id))
                else:  # despesa
                    cursor.execute('''
                        UPDATE contas 
                        SET saldo_atual = saldo_atual + ? 
                        WHERE id = ? AND user_id = ?
                    ''', (transacao_antiga['valor'], transacao_antiga['conta_id'], user_id))
        
        # 2. Atualizar a transação
        cursor.execute('''
            UPDATE transacoes 
            SET descricao = ?,
                valor = ?,
                categoria = ?,
                conta_id = ?,
                mes = ?,
                ano = ?,
                pago = ?
            WHERE id = ? AND user_id = ?
        ''', (nova_descricao, novo_valor, nova_categoria, nova_conta_id, 
              novo_mes, novo_ano, novo_pago, id, user_id))
        
        # 3. Aplicar impacto da transação nova no saldo (se está paga)
        if novo_pago:
            # Verificar tipo da conta nova
            cursor.execute('SELECT tipo_conta FROM contas WHERE id = ? AND user_id = ?', (nova_conta_id, user_id))
            conta_nova = cursor.fetchone()
            
            if conta_nova and conta_nova['tipo_conta'] == 'corrente':
                if transacao_antiga['tipo'] == 'receita':
                    cursor.execute('''
                        UPDATE contas 
                        SET saldo_atual = saldo_atual + ? 
                        WHERE id = ? AND user_id = ?
                    ''', (novo_valor, nova_conta_id, user_id))
                else:  # despesa
                    cursor.execute('''
                        UPDATE contas 
                        SET saldo_atual = saldo_atual - ? 
                        WHERE id = ? AND user_id = ?
                    ''', (novo_valor, nova_conta_id, user_id))
    
    return jsonify({'success': True, 'message': 'Transação atualizada com sucesso'})
