"""Rotas de contas.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db
from utils.security import csrf_protect, login_required
from routes.planos import check_plan_limit

contas_bp = Blueprint('contas', __name__)

# Usar o decorator do app.py

@contas_bp.route('/api/contas', methods=['GET', 'POST'])
@login_required
@csrf_protect
@check_plan_limit('contas_max')
def api_contas():
    user_id = session.get('user_id')
    
    if request.method == 'POST':
        dados = request.get_json(silent=True) or {}
        print(f"Dados recebidos: {dados}")
        
        nome = dados.get('nome')
        tipo_conta = dados.get('tipo_conta', 'corrente')  # NOVO
        cor = dados.get('cor', '#3B82F6')
        
        # Campos específicos por tipo
        if tipo_conta == 'corrente':
            saldo_atual = dados.get('saldo_atual', 0.0)
            limite_total = 0.0
            dia_fechamento = 10
            dia_vencimento = 15
        else:  # cartão
            saldo_atual = 0.0  # Cartões começam zerados
            limite_total = dados.get('limite_total', 0.0)
            dia_fechamento = dados.get('dia_fechamento', 10)
            dia_vencimento = dados.get('dia_vencimento', 15)
        
        if not nome:
            return jsonify({'success': False, 'error': 'Nome da conta é obrigatório'}), 400
        
        if tipo_conta == 'cartao' and limite_total <= 0:
            return jsonify({'success': False, 'error': 'Limite do cartão deve ser maior que zero'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar se já existe conta ativa com esse nome E tipo
                cursor.execute('SELECT id FROM contas WHERE nome = ? AND tipo_conta = ? AND ativo = 1 AND user_id = ?', (nome, tipo_conta, user_id))
                if cursor.fetchone():
                    return jsonify({'success': False, 'error': f'Já existe uma conta {tipo_conta} com esse nome'}), 400
                
                cursor.execute('''
                    INSERT INTO contas (nome, tipo_conta, saldo_atual, limite_total, 
                                       dia_fechamento, dia_vencimento, cor, user_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (nome, tipo_conta, saldo_atual, limite_total, dia_fechamento, dia_vencimento, cor, user_id))
                conn.commit()
                
            return jsonify({'success': True, 'message': f'{"Conta" if tipo_conta == "corrente" else "Cartão"} criado com sucesso!'})
        except Exception as e:
            print(f"Erro ao criar conta: {str(e)}")
            return jsonify({'success': False, 'error': f'Erro ao criar conta: {str(e)}'}), 500
    
    # GET - listar contas (compatível com esquemas simples)
    with get_db() as conn:
        cursor = conn.cursor()
        try:
            # Tenta esquema completo
            cursor.execute('''
                SELECT id, nome, tipo_conta, saldo_atual, limite_total,
                       dia_fechamento, dia_vencimento, cor, ativo
                FROM contas
                WHERE ativo = 1 AND user_id = ?
                ORDER BY tipo_conta, nome
            ''', (user_id,))
            rows = cursor.fetchall()
            contas = [dict(row) for row in rows]
        except Exception:
            # Fallback para esquema simplificado
            cursor.execute('''
                SELECT id, nome, saldo_atual, cor, ativo
                FROM contas
                WHERE ativo = 1 AND user_id = ?
                ORDER BY nome
            ''', (user_id,))
            rows = cursor.fetchall()
            contas = []
            for row in rows:
                d = dict(row)
                d.setdefault('tipo_conta', 'corrente')
                d.setdefault('limite_total', 0.0)
                d.setdefault('dia_fechamento', 10)
                d.setdefault('dia_vencimento', 15)
                contas.append(d)
    
    return jsonify(contas)

@contas_bp.route('/api/contas/<int:id>', methods=['PUT', 'DELETE'])
@login_required
@csrf_protect
def api_gerenciar_conta(id):
    user_id = session.get('user_id')
    
    if request.method == 'PUT':
        # Atualizar conta
        dados = request.get_json(silent=True) or {}
        
        # Se enviar apenas saldo_atual, só atualiza o saldo
        if 'saldo_atual' in dados and len(dados) == 1:
            saldo_atual = dados.get('saldo_atual', 0.0)
            try:
                with get_db() as conn:
                    cursor = conn.cursor()
                    cursor.execute('''
                        UPDATE contas 
                        SET saldo_atual = ?
                        WHERE id = ? AND ativo = 1 AND user_id = ?
                    ''', (saldo_atual, id, user_id))
                    conn.commit()
                return jsonify({'success': True, 'message': 'Saldo atualizado com sucesso!'})
            except Exception as e:
                print(f"Erro ao atualizar saldo: {str(e)}")
                return jsonify({'success': False, 'error': f'Erro ao atualizar saldo: {str(e)}'}), 500
        
        # Atualização completa da conta
        nome = dados.get('nome')
        saldo_atual = dados.get('saldo_atual', 0.0)
        cor = dados.get('cor', '#3B82F6')
        tipo_conta = dados.get('tipo_conta')
        
        if not nome:
            return jsonify({'success': False, 'error': 'Nome da conta é obrigatório'}), 400
        
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Verificar duplicidade apenas quando tipo_conta for fornecido
                if tipo_conta:
                    cursor.execute(
                        'SELECT id FROM contas WHERE nome = ? AND tipo_conta = ? AND ativo = 1 AND id != ? AND user_id = ?',
                        (nome, tipo_conta, id, user_id)
                    )
                    if cursor.fetchone():
                        return jsonify({'success': False, 'error': f'Já existe uma conta {tipo_conta} com esse nome'}), 400
                
                cursor.execute('''
                    UPDATE contas 
                    SET nome = ?, saldo_atual = ?, cor = ?
                    WHERE id = ? AND ativo = 1 AND user_id = ?
                ''', (nome, saldo_atual, cor, id, user_id))
                conn.commit()
                
            return jsonify({'success': True, 'message': 'Conta atualizada com sucesso!'})
        except Exception as e:
            print(f"Erro ao atualizar conta: {str(e)}")
            return jsonify({'success': False, 'error': f'Erro ao atualizar conta: {str(e)}'}), 500
    
    elif request.method == 'DELETE':
        # Deletar conta realmente do banco
        try:
            with get_db() as conn:
                cursor = conn.cursor()
                # Primeiro deletar transações relacionadas
                cursor.execute('DELETE FROM transacoes WHERE conta_id = ? AND user_id = ?', (id, user_id))
                # Depois deletar a conta
                cursor.execute('DELETE FROM contas WHERE id = ? AND user_id = ?', (id, user_id))
                conn.commit()
            
            return jsonify({'success': True})
        except Exception as e:
            print(f"Erro ao deletar conta: {str(e)}")
            return jsonify({'success': False, 'error': f'Erro ao deletar conta: {str(e)}'}), 500
    
    # Se chegou até aqui sem ser PUT nem DELETE, retorna erro
    return jsonify({'success': False, 'error': 'Método não permitido'}), 405

@contas_bp.route('/api/contas/saldos', methods=['POST'])
@login_required
@csrf_protect
def api_atualizar_saldos():
    user_id = session.get('user_id')
    
    dados = request.get_json(silent=True) or {}
    alteracoes = dados.get('alteracoes', {})
    
    with get_db() as conn:
        cursor = conn.cursor()
        for conta_id, novo_saldo in alteracoes.items():
            cursor.execute('UPDATE contas SET saldo_atual = ? WHERE id = ? AND user_id = ?', (novo_saldo, conta_id, user_id))
    
    return jsonify({'success': True})

@contas_bp.route('/api/contas/<int:id>/fatura', methods=['GET'])
@login_required
def api_fatura_cartao(id):
    """Retorna a fatura do cartão para o mês especificado"""
    user_id = session.get('user_id')
    mes = request.args.get('mes', type=int)
    ano = request.args.get('ano', type=int)
    
    # Se não especificado, usar mês/ano atual
    if not mes or not ano:
        from datetime import datetime
        hoje = datetime.now()
        mes = hoje.month
        ano = hoje.year
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # Verificar se é cartão
        cursor.execute('SELECT nome, tipo_conta, limite_total, dia_fechamento, dia_vencimento FROM contas WHERE id = ? AND user_id = ?', (id, user_id))
        conta = cursor.fetchone()
        
        if not conta:
            return jsonify({'error': 'Conta não encontrada'}), 404
        
        if conta['tipo_conta'] != 'cartao':
            return jsonify({'error': 'Esta conta não é um cartão de crédito'}), 400
        
        # Buscar todas as transações do cartão neste mês
        cursor.execute('''
            SELECT id, descricao, valor, categoria, mes, ano, pago, criado_em
            FROM transacoes 
            WHERE conta_id = ? AND mes = ? AND ano = ? AND tipo = 'despesa' AND user_id = ?
            ORDER BY criado_em DESC
        ''', (id, mes, ano, user_id))
        
        transacoes = [dict(row) for row in cursor.fetchall()]
        
        # Calcular totais
        total_fatura = sum(t['valor'] for t in transacoes)
        total_pago = sum(t['valor'] for t in transacoes if t['pago'])
        total_pendente = total_fatura - total_pago
        
        # Calcular limite disponível
        cursor.execute('''
            SELECT COALESCE(SUM(valor), 0) as usado
            FROM transacoes 
            WHERE conta_id = ? AND tipo = 'despesa' AND pago = 0 AND user_id = ?
        ''', (id, user_id))
        
        usado = cursor.fetchone()['usado']
        limite_disponivel = conta['limite_total'] - usado
    
    return jsonify({
        'conta': {
            'id': id,
            'nome': conta['nome'],
            'limite_total': conta['limite_total'],
            'limite_usado': usado,
            'limite_disponivel': limite_disponivel,
            'dia_fechamento': conta['dia_fechamento'],
            'dia_vencimento': conta['dia_vencimento']
        },
        'fatura': {
            'mes': mes,
            'ano': ano,
            'total': total_fatura,
            'pago': total_pago,
            'pendente': total_pendente,
            'transacoes': transacoes
        }
    })

@contas_bp.route('/api/contas/<int:cartao_id>/pagar-fatura', methods=['POST'])
@login_required
def api_pagar_fatura(cartao_id):
    """Paga a fatura do cartão (transferência da conta corrente)"""
    user_id = session.get('user_id')
    dados = request.get_json(silent=True) or {}
    
    conta_origem_id = dados.get('conta_origem_id')
    mes = dados.get('mes')
    ano = dados.get('ano')
    
    if not conta_origem_id or not mes or not ano:
        return jsonify({'success': False, 'error': 'Dados incompletos'}), 400
    
    try:
        with get_db() as conn:
            cursor = conn.cursor()
            
            # Verificar conta origem (deve ser corrente)
            cursor.execute('SELECT tipo_conta, saldo_atual FROM contas WHERE id = ? AND user_id = ?', (conta_origem_id, user_id))
            conta_origem = cursor.fetchone()
            
            if not conta_origem or conta_origem['tipo_conta'] != 'corrente':
                return jsonify({'success': False, 'error': 'Conta origem inválida'}), 400
            
            # Verificar cartão
            cursor.execute('SELECT tipo_conta, nome FROM contas WHERE id = ? AND user_id = ?', (cartao_id, user_id))
            cartao = cursor.fetchone()
            
            if not cartao or cartao['tipo_conta'] != 'cartao':
                return jsonify({'success': False, 'error': 'Cartão inválido'}), 400
            
            # Calcular total da fatura
            cursor.execute('''
                SELECT COALESCE(SUM(valor), 0) as total
                FROM transacoes 
                WHERE conta_id = ? AND mes = ? AND ano = ? AND tipo = 'despesa' AND pago = 0 AND user_id = ?
            ''', (cartao_id, mes, ano, user_id))
            
            total_fatura = cursor.fetchone()['total']
            
            if total_fatura <= 0:
                return jsonify({'success': False, 'error': 'Não há fatura pendente'}), 400
            
            if conta_origem['saldo_atual'] < total_fatura:
                return jsonify({'success': False, 'error': 'Saldo insuficiente na conta origem'}), 400
            
            # Marcar todas as transações como pagas
            cursor.execute('''
                UPDATE transacoes 
                SET pago = 1 
                WHERE conta_id = ? AND mes = ? AND ano = ? AND tipo = 'despesa' AND pago = 0 AND user_id = ?
            ''', (cartao_id, mes, ano, user_id))
            
            # Deduzir da conta origem
            cursor.execute('''
                UPDATE contas 
                SET saldo_atual = saldo_atual - ? 
                WHERE id = ? AND user_id = ?
            ''', (total_fatura, conta_origem_id, user_id))
            
            # Registrar transferência (opcional - para histórico)
            from datetime import datetime
            cursor.execute('''
                INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago)
                VALUES (?, 'despesa', ?, ?, 'Fatura Cartão', ?, ?, ?, 1)
            ''', (user_id, f'Pagamento Fatura {cartao["nome"]}', total_fatura, conta_origem_id, mes, ano))
            
            conn.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Fatura de R$ {total_fatura:.2f} paga com sucesso!',
            'valor': total_fatura
        })
        
    except Exception as e:
        print(f"Erro ao pagar fatura: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500
