#!/usr/bin/env python3
"""
Migração Final: Remover constraint antiga e criar apenas constraint inteligente
"""
import sqlite3
import shutil
from datetime import datetime

def migrate():
    print("=" * 60)
    print("CORRECAO FINAL: Remover constraint antiga")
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
        
        # 4. Criar tabela temporária SEM constraint antiga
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
                FOREIGN KEY (user_id) REFERENCES usuarios (username)
            )
        ''')
        print("   OK - Tabela temporaria criada (SEM constraint antiga)")
        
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
        
        # 7. Criar APENAS constraint inteligente
        print("\nCriando constraint inteligente...")
        cursor.execute('''
            CREATE UNIQUE INDEX idx_contas_nome_user_ativo 
            ON contas(nome, user_id) WHERE ativo = 1
        ''')
        print("   OK - Constraint inteligente criada")
        
        # 8. Recriar índices normais
        print("\nRecriando indices...")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_user_id ON contas(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_contas_ativo ON contas(ativo)")
        print("   OK - Indices criados")
        
        # 9. Testar funcionamento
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
        print("Constraint antiga removida")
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
