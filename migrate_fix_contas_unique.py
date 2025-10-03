#!/usr/bin/env python3
"""
Migração: Corrigir constraint UNIQUE em contas
De: UNIQUE(nome)
Para: UNIQUE(nome, user_id)
"""
import sqlite3
import shutil
from datetime import datetime

def migrate():
    print("=" * 60)
    print("CORRECAO: Constraint UNIQUE em contas")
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
        
        # 2. Buscar estrutura da tabela contas
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contas'")
        old_sql = cursor.fetchone()[0]
        print(f"   Estrutura atual: {old_sql[:100]}...")
        
        # 3. Buscar todos os dados
        cursor.execute("SELECT * FROM contas")
        contas_data = cursor.fetchall()
        print(f"   OK - {len(contas_data)} contas encontradas")
        
        # 4. Criar tabela temporária com a estrutura correta
        print("\nCriando nova estrutura...")
        cursor.execute("DROP TABLE IF EXISTS contas_temp")
        cursor.execute('''
            CREATE TABLE contas_temp (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                saldo_atual REAL NOT NULL DEFAULT 0.0,
                cor TEXT NOT NULL DEFAULT '#3B82F6',
                ativo BOOLEAN NOT NULL DEFAULT 1,
                user_id TEXT NOT NULL,
                criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES usuarios (username),
                UNIQUE(nome, user_id)
            )
        ''')
        print("   OK - Tabela temporaria criada")
        
        # 5. Copiar dados
        print("\nCopiando dados...")
        for conta in contas_data:
            cursor.execute('''
                INSERT INTO contas_temp (id, nome, saldo_atual, cor, ativo, user_id, criado_em)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                conta['id'],
                conta['nome'],
                conta['saldo_atual'],
                conta['cor'],
                conta['ativo'],
                conta['user_id'],
                conta['criado_em']
            ))
        print(f"   OK - {len(contas_data)} contas copiadas")
        
        # 6. Substituir tabela antiga
        print("\nSubstituindo tabela...")
        cursor.execute("DROP TABLE contas")
        cursor.execute("ALTER TABLE contas_temp RENAME TO contas")
        print("   OK - Tabela substituida")
        
        # 7. Recriar índices
        print("\nRecriando indices...")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_user_id ON contas(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_ativo ON contas(ativo)")
        print("   OK - Indices criados")
        
        # 8. Verificar
        print("\nVerificando resultado...")
        cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contas'")
        new_sql = cursor.fetchone()[0]
        
        if "UNIQUE(nome, user_id)" in new_sql:
            print("   OK - Constraint corrigida!")
        else:
            raise Exception("ERRO - Constraint nao foi aplicada corretamente")
        
        cursor.execute("SELECT COUNT(*) FROM contas")
        count = cursor.fetchone()[0]
        print(f"   OK - {count} contas na nova tabela")
        
        conn.commit()
        
        print("\n" + "=" * 60)
        print("MIGRACAO CONCLUIDA COM SUCESSO!")
        print("=" * 60)
        print(f"\nBackup salvo em: {backup_file}")
        print("Agora cada usuario pode ter contas com o mesmo nome")
        
    except Exception as e:
        conn.rollback()
        print(f"\nERRO: {e}")
        print(f"Restaure o backup se necessario: {backup_file}")
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    migrate()
