#!/usr/bin/env python3
"""
Migração: Adicionar user_id a todas as tabelas que precisam
"""
import sqlite3
from contextlib import contextmanager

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

def migrate():
    print("=" * 60)
    print("MIGRACAO: Adicionando user_id as tabelas")
    print("=" * 60)
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Adicionar user_id à tabela categorias
        print("\nTabela: categorias")
        try:
            cursor.execute('ALTER TABLE categorias ADD COLUMN user_id TEXT')
            print("   OK - Coluna user_id adicionada")
        except sqlite3.OperationalError:
            print("   AVISO - Coluna user_id ja existe")
        
        # 2. Adicionar user_id à tabela contas
        print("\nTabela: contas")
        try:
            cursor.execute('ALTER TABLE contas ADD COLUMN user_id TEXT')
            print("   OK - Coluna user_id adicionada")
        except sqlite3.OperationalError:
            print("   AVISO - Coluna user_id ja existe")
        
        # 3. Popular categorias existentes com usuário admin
        print("\nAtualizando dados existentes...")
        cursor.execute('UPDATE categorias SET user_id = ? WHERE user_id IS NULL', ('admin',))
        cat_count = cursor.rowcount
        print(f"   OK - {cat_count} categorias -> user_id='admin'")
        
        # 4. Popular contas existentes com usuário admin
        cursor.execute('UPDATE contas SET user_id = ? WHERE user_id IS NULL', ('admin',))
        conta_count = cursor.rowcount
        print(f"   OK - {conta_count} contas -> user_id='admin'")
        
        # 5. Criar índices para performance
        print("\nCriando indices...")
        try:
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_categorias_user_id ON categorias(user_id)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_contas_user_id ON contas(user_id)')
            print("   OK - Indices criados")
        except:
            print("   AVISO - Indices ja existem")
        
        # 6. Verificar estrutura final
        print("\nVerificacao final...")
        cursor.execute("PRAGMA table_info(categorias)")
        cols_cat = [row[1] for row in cursor.fetchall()]
        cursor.execute("PRAGMA table_info(contas)")
        cols_conta = [row[1] for row in cursor.fetchall()]
        
        assert 'user_id' in cols_cat, "ERRO - user_id nao existe em categorias!"
        assert 'user_id' in cols_conta, "ERRO - user_id nao existe em contas!"
        print("   OK - Estrutura verificada")
    
    print("\n" + "=" * 60)
    print("MIGRACAO CONCLUIDA COM SUCESSO!")
    print("=" * 60)

if __name__ == "__main__":
    migrate()
