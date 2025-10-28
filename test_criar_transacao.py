#!/usr/bin/env python3
"""
Script de teste para diagnosticar erro de FOREIGN KEY ao criar transação
"""
import sqlite3
from datetime import datetime
from db_core import get_db

def testar_criacao_transacao():
    print("=" * 70)
    print("TESTE: Criação de Transação")
    print("=" * 70)
    print()
    
    # Simular dados que vêm do frontend
    user_id = 'admin'  # ajuste se seu usuário for diferente
    
    print(f"🔍 Testando com user_id: {user_id}")
    print()
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Verificar se usuário existe
        print("1️⃣ Verificando usuário...")
        cursor.execute('SELECT username FROM usuarios WHERE username = ?', (user_id,))
        user = cursor.fetchone()
        if user:
            print(f"   ✅ Usuário '{user_id}' encontrado")
        else:
            print(f"   ❌ Usuário '{user_id}' NÃO existe na tabela usuarios")
            print()
            print("   Usuários disponíveis:")
            cursor.execute('SELECT username FROM usuarios')
            for row in cursor.fetchall():
                print(f"      - {row[0]}")
            return
        print()
        
        # 2. Listar contas do usuário
        print("2️⃣ Listando contas do usuário...")
        cursor.execute('SELECT id, nome, tipo_conta, saldo_atual FROM contas WHERE user_id = ? AND ativo = 1', (user_id,))
        contas = cursor.fetchall()
        
        if not contas:
            print(f"   ❌ Usuário '{user_id}' não tem contas ativas")
            return
        
        print(f"   ✅ {len(contas)} conta(s) encontrada(s):")
        for conta in contas:
            tipo = conta[2] if conta[2] else 'corrente'
            print(f"      ID {conta[0]}: {conta[1]} ({tipo}) - Saldo: R$ {conta[3]:.2f}")
        print()
        
        conta_id = contas[0][0]  # Usar primeira conta
        print(f"📝 Usando conta ID {conta_id} para o teste")
        print()
        
        # 3. Verificar se categoria existe
        print("3️⃣ Verificando categoria...")
        categoria = 'Teste'
        cursor.execute('SELECT nome FROM categorias WHERE nome = ? AND user_id = ?', (categoria, user_id))
        cat = cursor.fetchone()
        
        if not cat:
            print(f"   ⚠️  Categoria '{categoria}' não existe, criando...")
            try:
                cursor.execute('INSERT INTO categorias (nome, user_id) VALUES (?, ?)', (categoria, user_id))
                print(f"   ✅ Categoria '{categoria}' criada")
            except Exception as e:
                print(f"   ❌ Erro ao criar categoria: {e}")
                return
        else:
            print(f"   ✅ Categoria '{categoria}' já existe")
        print()
        
        # 4. Verificar estrutura da tabela transacoes
        print("4️⃣ Verificando estrutura da tabela transacoes...")
        cursor.execute('PRAGMA table_info(transacoes)')
        colunas = cursor.fetchall()
        print(f"   Colunas disponíveis ({len(colunas)}):")
        for col in colunas:
            col_name = col[1]
            col_type = col[2]
            not_null = "NOT NULL" if col[3] else ""
            default = f"DEFAULT {col[4]}" if col[4] else ""
            print(f"      - {col_name} {col_type} {not_null} {default}".strip())
        print()
        
        # 5. Verificar FOREIGN KEYs
        print("5️⃣ Verificando FOREIGN KEYs da tabela transacoes...")
        cursor.execute('PRAGMA foreign_key_list(transacoes)')
        fks = cursor.fetchall()
        if fks:
            print(f"   {len(fks)} constraint(s) encontrada(s):")
            for fk in fks:
                print(f"      - Coluna '{fk[3]}' → tabela '{fk[2]}' (coluna '{fk[4]}')")
        else:
            print("   ⚠️  Nenhuma FOREIGN KEY definida (PRAGMA foreign_keys pode estar OFF)")
        print()
        
        # 6. Tentar criar transação
        print("6️⃣ Tentando criar transação de teste...")
        now = datetime.now()
        dados_teste = {
            'user_id': user_id,
            'tipo': 'receita',
            'descricao': 'Teste de transação',
            'valor': 100.00,
            'categoria': categoria,
            'conta_id': conta_id,
            'mes': now.month,
            'ano': now.year,
            'pago': True
        }
        
        print(f"   Dados:")
        for k, v in dados_teste.items():
            print(f"      {k}: {v}")
        print()
        
        try:
            cursor.execute('''
                INSERT INTO transacoes (user_id, tipo, descricao, valor, categoria, conta_id, mes, ano, pago)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                dados_teste['user_id'],
                dados_teste['tipo'],
                dados_teste['descricao'],
                dados_teste['valor'],
                dados_teste['categoria'],
                dados_teste['conta_id'],
                dados_teste['mes'],
                dados_teste['ano'],
                dados_teste['pago']
            ))
            
            # Se chegou aqui, deu certo
            transacao_id = cursor.lastrowid
            print(f"   ✅ Transação criada com sucesso! ID: {transacao_id}")
            print()
            
            # Rollback para não sujar o banco
            conn.rollback()
            print("   ℹ️  Transação revertida (rollback) - banco não foi alterado")
            
        except sqlite3.IntegrityError as e:
            print(f"   ❌ ERRO de Integridade: {e}")
            print()
            
            # Diagnóstico detalhado
            if "FOREIGN KEY constraint failed" in str(e):
                print("   🔍 Diagnóstico FOREIGN KEY:")
                print()
                
                # Verificar cada FK individualmente
                # 1. user_id → usuarios.username
                cursor.execute('SELECT username FROM usuarios WHERE username = ?', (dados_teste['user_id'],))
                if not cursor.fetchone():
                    print(f"      ❌ user_id '{dados_teste['user_id']}' não existe em usuarios")
                else:
                    print(f"      ✅ user_id '{dados_teste['user_id']}' existe")
                
                # 2. categoria → categorias.nome
                cursor.execute('SELECT nome FROM categorias WHERE nome = ? AND user_id = ?', 
                             (dados_teste['categoria'], dados_teste['user_id']))
                if not cursor.fetchone():
                    print(f"      ❌ categoria '{dados_teste['categoria']}' não existe para user_id '{dados_teste['user_id']}'")
                else:
                    print(f"      ✅ categoria '{dados_teste['categoria']}' existe")
                
                # 3. conta_id → contas.id
                cursor.execute('SELECT id FROM contas WHERE id = ? AND user_id = ?', 
                             (dados_teste['conta_id'], dados_teste['user_id']))
                if not cursor.fetchone():
                    print(f"      ❌ conta_id '{dados_teste['conta_id']}' não existe para user_id '{dados_teste['user_id']}'")
                else:
                    print(f"      ✅ conta_id '{dados_teste['conta_id']}' existe")
                
        except Exception as e:
            print(f"   ❌ ERRO: {e}")
            import traceback
            traceback.print_exc()
    
    print()
    print("=" * 70)
    print("FIM DO TESTE")
    print("=" * 70)

if __name__ == '__main__':
    testar_criacao_transacao()
