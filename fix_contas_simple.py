#!/usr/bin/env python3
"""
Migração Simples: Apenas criar constraint inteligente
"""
import sqlite3
import shutil
from datetime import datetime

def migrate():
    print("=" * 60)
    print("CORRECAO SIMPLES: Constraint inteligente")
    print("=" * 60)
    
    # 1. Fazer backup
    backup_file = f"financas_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    print(f"\nCriando backup: {backup_file}")
    shutil.copy2('financas.db', backup_file)
    print(f"   OK - Backup criado")
    
    conn = sqlite3.connect('financas.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    try:
        print("\nVerificando constraint atual...")
        
        # 2. Verificar se já existe constraint inteligente
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_contas_nome_user_ativo'")
        if cursor.fetchone():
            print("   AVISO: Constraint inteligente ja existe")
            return
        
        # 3. Criar constraint inteligente (ignora constraint antiga)
        print("\nCriando constraint inteligente...")
        cursor.execute('''
            CREATE UNIQUE INDEX idx_contas_nome_user_ativo 
            ON contas(nome, user_id) WHERE ativo = 1
        ''')
        print("   OK - Constraint inteligente criada")
        
        # 4. Testar funcionamento
        print("\nTestando constraint...")
        
        # Teste: Bloquear duplicatas ativas
        try:
            cursor.execute("INSERT INTO contas (nome, user_id, ativo) VALUES ('TESTE_DUPLICATA', 'admin', 1)")
            cursor.execute("INSERT INTO contas (nome, user_id, ativo) VALUES ('TESTE_DUPLICATA', 'admin', 1)")
            print("   ERRO: Constraint nao esta funcionando!")
            conn.rollback()
            return
        except sqlite3.IntegrityError:
            print("   OK - Constraint funcionando: Bloqueia duplicatas ativas")
            conn.rollback()
        
        # Teste: Permitir reutilizar nome de conta inativa
        try:
            cursor.execute("INSERT INTO contas (nome, user_id, ativo) VALUES ('TESTE_INATIVA', 'admin', 0)")
            cursor.execute("INSERT INTO contas (nome, user_id, ativo) VALUES ('TESTE_INATIVA', 'admin', 1)")
            print("   OK - Constraint funcionando: Permite reutilizar nome de conta inativa")
            # Limpar dados de teste
            cursor.execute("DELETE FROM contas WHERE nome = 'TESTE_INATIVA'")
        except sqlite3.IntegrityError as e:
            print(f"   ERRO: {e}")
            conn.rollback()
            return
        
        conn.commit()
        
        print("\n" + "=" * 60)
        print("MIGRACAO CONCLUIDA COM SUCESSO!")
        print("=" * 60)
        print(f"\nBackup salvo em: {backup_file}")
        print("Agora usuarios podem reutilizar nomes de contas inativas")
        print("Constraint ainda impede duplicatas ativas")
        
    except Exception as e:
        conn.rollback()
        print(f"\nERRO: {e}")
        print(f"Restaure o backup se necessario: {backup_file}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
