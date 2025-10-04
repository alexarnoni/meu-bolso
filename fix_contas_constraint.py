#!/usr/bin/env python3
"""
Migração: Corrigir constraint UNIQUE para considerar apenas contas ativas
Permite que usuários tenham contas com mesmo nome se as antigas estiverem inativas
"""
import sqlite3
import shutil
from datetime import datetime

def migrate():
    print("=" * 60)
    print("CORRECAO: Constraint UNIQUE para contas ativas")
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
        print("\nAnalisando estrutura atual...")
        
        # 2. Verificar constraint atual
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contas'")
        old_sql = cursor.fetchone()[0]
        print(f"   Estrutura atual: {old_sql[:100]}...")
        
        # 3. Verificar se já existe índice parcial
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_contas_nome_user_ativo'")
        if cursor.fetchone():
            print("   AVISO: Indice parcial ja existe - nada a fazer")
            return
        
        # 4. Criar índice parcial (constraint que ignora contas inativas)
        print("\nCriando constraint inteligente...")
        cursor.execute('''
            CREATE UNIQUE INDEX idx_contas_nome_user_ativo 
            ON contas(nome, user_id) WHERE ativo = 1
        ''')
        print("   OK - Constraint inteligente criada")
        
        # 5. Verificar funcionamento
        print("\nTestando constraint...")
        
        # Teste: Tentar criar contas duplicadas ativas (deve falhar)
        try:
            cursor.execute("INSERT INTO contas (nome, user_id, ativo) VALUES ('TESTE_DUPLICATA', 'admin', 1)")
            cursor.execute("INSERT INTO contas (nome, user_id, ativo) VALUES ('TESTE_DUPLICATA', 'admin', 1)")
            print("   ERRO: Constraint nao esta funcionando!")
            conn.rollback()
            return
        except sqlite3.IntegrityError:
            print("   OK - Constraint funcionando: Bloqueia duplicatas ativas")
            conn.rollback()
        
        # Teste: Permitir mesmo nome com uma inativa (deve funcionar)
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
