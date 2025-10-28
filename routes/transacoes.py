"""Rotas de transações.

Segurança: todas as rotas POST, PUT e DELETE exigem o cabeçalho 'X-CSRF-Token' com o valor de session['csrf_token']."""

from flask import Blueprint, request, jsonify, session
from db_core import get_db

import uuid
import unicodedata

from utils.security import csrf_protect, login_required
from routes.planos import check_plan_limit

transacoes_bp = Blueprint('transacoes', __name__)

def normalizar_categoria(nome):
    """
    Normaliza nome de categoria de forma inteligente e consistente.
    
    Estratégia:
    1. Remove acentos: "Alimentação" -> "Alimentacao"
    2. Normaliza espaços: remove extras e padroniza
    3. Title Case: "vale transporte" -> "Vale Transporte"
    
    Esta função é usada TANTO no backend quanto pode ser reproduzida no SQLite
    para garantir consistência total.
    """
    if not nome:
        return nome
    
    # Remove espaços extras
    nome = ' '.join(nome.strip().split())
    
    # Remove acentos usando Unicode NFD (Normalization Form Decomposition)
    # Isso separa caracteres compostos: "á" vira "a" + acento
    # Depois filtramos apenas os non-spacing marks (acentos)
    nome_sem_acento = ''.join(
        c for c in unicodedata.normalize('NFD', nome)
        if unicodedata.category(c) != 'Mn'  # Mn = Mark, Nonspacing
    )
    
    # Title Case para padronizar capitalização
    return nome_sem_acento.title()

def buscar_ou_criar_categoria(cursor, nome_digitado, user_id):
    """
    Busca categoria normalizada ou cria se não existir.
    
    Estratégia inteligente:
    1. Normaliza o input do usuário
    2. Busca no banco por categoria normalizada (case-insensitive via LOWER)
    3. Se encontrar, retorna a existente (evita duplicata)
    4. Se não encontrar, cria nova com nome normalizado
    
    Returns:
        str: Nome da categoria normalizada que deve ser usada
    """
    nome_normalizado = normalizar_categoria(nome_digitado)
    
    # Busca case-insensitive pela categoria normalizada
    # Isso pega variações como "Vale Transporte" vs "vale transporte"
    cursor.execute('''
        SELECT nome FROM categorias 
        WHERE LOWER(nome) = LOWER(?) AND user_id = ?
        LIMIT 1
    ''', (nome_normalizado, user_id))
    
    categoria_existente = cursor.fetchone()
    
    if categoria_existente:
        # Reutiliza a categoria existente (mantém capitalização do banco)
        return categoria_existente['nome']
    
    # Categoria não existe, criar com nome normalizado
    cursor.execute('''
        INSERT INTO categorias (nome, user_id) 
        VALUES (?, ?)
    ''', (nome_normalizado, user_id))
    
    return nome_normalizado

@transacoes_bp.route('/api/categorias/sugestoes', methods=['GET'])
@login_required
def sugestoes_categorias():
    """Retorna lista de categorias existentes do usuário para autocomplete"""
    user_id = session['user_id']
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT DISTINCT nome 
            FROM categorias 
            WHERE user_id = ?
            ORDER BY nome
        ''', (user_id,))
        
        categorias = [row['nome'] for row in cursor.fetchall()]
    
    return jsonify(categorias)

@transacoes_bp.route('/api/transacoes', methods=['GET', 'POST'])
@login_required
@csrf_protect
@check_plan_limit('transacoes_mes_max')
def api_transacoes():
    if request.method == 'POST':
        dados = request.get_json(silent=True) or {}
        
        try:
            user_id = session.get('user_id')
            
            # LOG detalhado dos dados recebidos
            print("=" * 70)
            print("📥 POST /api/transacoes - Dados recebidos:")
            print(f"   user_id (session): {user_id}")
            print(f"   Payload completo: {dados}")
            print("=" * 70)
            
            with get_db() as conn:
                cursor = conn.cursor()
                
                # Buscar ou criar categoria (normalização automática)
                categoria_digitada = dados.get('categoria', '')
                categoria_final = buscar_ou_criar_categoria(cursor, categoria_digitada, user_id)
                
                print(f"   📝 Categoria: '{categoria_digitada}' -> '{categoria_final}'")
                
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
                            categoria_final,  # Usa categoria normalizada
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
                    # Transação normal (categoria já normalizada acima)
                    cursor.execute('''
                        INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        user_id,
                        dados['tipo'],
                        dados['descricao'],
                        dados['valor'],
                        categoria_final,  # Usa a categoria normalizada
                        dados['conta_id'],
                        dados['mes'],
                        dados['ano'],
                        dados['pago']
                    ))
                    
                    # Atualizar saldo da conta (com fallback para esquemas sem tipo_conta)
                    tipo_conta = 'corrente'
                    try:
                        cursor.execute('SELECT tipo_conta FROM contas WHERE id = ? AND user_id = ?', (dados['conta_id'], user_id))
                        row = cursor.fetchone()
                        if row and row['tipo_conta']:
                            tipo_conta = row['tipo_conta']
                    except Exception:
                        # Esquema antigo sem coluna tipo_conta
                        tipo_conta = 'corrente'

                    if tipo_conta == 'corrente':
                        if dados['tipo'] == 'receita':
                            cursor.execute('UPDATE contas SET saldo_atual = saldo_atual + ? WHERE id = ? AND user_id = ?', 
                                         (dados['valor'], dados['conta_id'], user_id))
                        elif dados['tipo'] == 'despesa':
                            cursor.execute('UPDATE contas SET saldo_atual = saldo_atual - ? WHERE id = ? AND user_id = ?', 
                                         (dados['valor'], dados['conta_id'], user_id))
                    # Para cartões, não ajusta aqui; será ajustado ao pagar fatura
        
            return jsonify({'success': True})
        except Exception as e:
            print(f"❌ Erro ao criar transação: {str(e)}")
            import traceback
            traceback.print_exc()
            return jsonify({'success': False, 'error': f'Erro ao criar transação: {str(e)}'}), 500
    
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
    dados = request.get_json(silent=True) or {}
    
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
