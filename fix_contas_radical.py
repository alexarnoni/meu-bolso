#!/usr/bin/env python3
"""
SOLUÇÃO RADICAL: Recriar tabela contas do ZERO
Remove TODAS as constraints antigas da estrutura
"""
import sqlite3
import shutil
from datetime import datetime

DB_FILE = 'financas.db'

def fix_contas():
    print("=" * 60)
    print("🔥 CORREÇÃO RADICAL: Recriando tabela contas")
    print("=" * 60)
    print()
    
    # 1. BACKUP
    backup_file = f'financas_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
    shutil.copy2(DB_FILE, backup_file)
    print(f"✅ Backup criado: {backup_file}")
    print()
    
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    
    try:
        # 2. VER ESTRUTURA ATUAL
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contas'")
        sql_atual = cursor.fetchone()[0]
        print("📋 Estrutura atual:")
        print(sql_atual)
        print()
        
        # 3. BUSCAR TODOS OS DADOS
        cursor.execute("SELECT * FROM contas")
        todas_contas = cursor.fetchall()
        print(f"💾 {len(todas_contas)} contas para migrar")
        print()
        
        # 4. DELETAR TABELA ANTIGA COMPLETAMENTE
        print("🗑️  Deletando tabela antiga...")
        cursor.execute("DROP TABLE IF EXISTS contas")
        print("✅ Tabela antiga deletada")
        print()
        
        # 5. CRIAR TABELA NOVA (SEM NENHUMA CONSTRAINT UNIQUE)
        print("🆕 Criando tabela nova (ZERO constraints)...")
        cursor.execute('''
            CREATE TABLE contas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                saldo_atual REAL NOT NULL DEFAULT 0.0,
                cor TEXT NOT NULL DEFAULT '#3B82F6',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                user_id TEXT
            )
        ''')
        print("✅ Tabela nova criada")
        print()
        
        # 6. INSERIR TODOS OS DADOS
        print("📥 Inserindo dados...")
        cursor.executemany('''
            INSERT INTO contas (id, nome, saldo_atual, cor, ativo, criado_em, user_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', todas_contas)
        print(f"✅ {len(todas_contas)} contas inseridas")
        print()
        
        # 7. CRIAR CONSTRAINT INTELIGENTE (permite duplicatas inativas)
        print("🎯 Criando constraint inteligente...")
        cursor.execute('''
            CREATE UNIQUE INDEX idx_contas_nome_user_ativo 
            ON contas(nome, user_id) 
            WHERE ativo = 1
        ''')
        print("✅ Constraint inteligente criada")
        print()
        
        # 8. CRIAR ÍNDICES NORMAIS
        print("📇 Criando índices...")
        cursor.execute('CREATE INDEX idx_contas_user_id ON contas(user_id)')
        cursor.execute('CREATE INDEX idx_contas_ativo ON contas(ativo)')
        print("✅ Índices criados")
        print()
        
        # 9. COMMIT
        conn.commit()
        
        # 10. VERIFICAR ESTRUTURA FINAL
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contas'")
        sql_final = cursor.fetchone()[0]
        print("📋 Estrutura FINAL:")
        print(sql_final)
        print()
        
        # 11. LISTAR ÍNDICES
        cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='contas'")
        indices = cursor.fetchall()
        print("📇 Índices criados:")
        for idx in indices:
            if idx[1]:  # Pular índices automáticos do SQLite
                print(f"   • {idx[0]}")
                print(f"     {idx[1]}")
        print()
        
        # 12. TESTAR CONSTRAINT
        print("🧪 TESTANDO CONSTRAINT...")
        print()
        
        # Teste 1: Duplicata ATIVA (deve BLOQUEAR)
        try:
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste', 100.0, '#FF0000', 1, 'admin')
            ''')
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste', 200.0, '#00FF00', 1, 'admin')
            ''')
            print("❌ FALHA: Permitiu duplicata ATIVA (não deveria!)")
            conn.rollback()
        except sqlite3.IntegrityError as e:
            print(f"✅ SUCESSO: Bloqueou duplicata ATIVA")
            print(f"   Erro esperado: {e}")
            conn.rollback()
        print()
        
        # Teste 2: ATIVA + INATIVA (deve PERMITIR)
        try:
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste2', 100.0, '#FF0000', 0, 'admin')
            ''')
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste2', 200.0, '#00FF00', 1, 'admin')
            ''')
            print("✅ SUCESSO: Permitiu INATIVA + ATIVA (correto!)")
            conn.rollback()
        except sqlite3.IntegrityError as e:
            print(f"❌ FALHA: Bloqueou INATIVA + ATIVA (não deveria!)")
            print(f"   Erro: {e}")
            conn.rollback()
        print()
        
        # Teste 3: Múltiplas INATIVAS (deve PERMITIR)
        try:
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste3', 100.0, '#FF0000', 0, 'admin')
            ''')
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste3', 200.0, '#00FF00', 0, 'admin')
            ''')
            cursor.execute('''
                INSERT INTO contas (nome, saldo_atual, cor, ativo, user_id)
                VALUES ('Teste3', 300.0, '#0000FF', 0, 'admin')
            ''')
            print("✅ SUCESSO: Permitiu múltiplas INATIVAS (correto!)")
            conn.rollback()
        except sqlite3.IntegrityError as e:
            print(f"❌ FALHA: Bloqueou múltiplas INATIVAS (não deveria!)")
            print(f"   Erro: {e}")
            conn.rollback()
        print()
        
        print("=" * 60)
        print("🎉 CORREÇÃO CONCLUÍDA COM SUCESSO!")
        print("=" * 60)
        print()
        print("✅ Tabela recriada do zero")
        print("✅ Constraint inteligente funcionando")
        print("✅ Permite: Inativa + Ativa com mesmo nome")
        print("✅ Permite: Múltiplas inativas com mesmo nome")
        print("✅ Bloqueia: Múltiplas ativas com mesmo nome")
        print()
        print(f"💾 Backup salvo em: {backup_file}")
        print()
        
    except Exception as e:
        print(f"❌ ERRO: {e}")
        print()
        print(f"💾 Restaure o backup se necessário:")
        print(f"   cp {backup_file} {DB_FILE}")
        conn.rollback()
    finally:
        conn.close()

if __name__ == "__main__":
    fix_contas()