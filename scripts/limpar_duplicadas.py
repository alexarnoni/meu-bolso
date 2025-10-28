#!/usr/bin/env python3
"""Script para remover contas duplicadas mantendo a mais antiga"""
import sqlite3
import os

def limpar_contas_duplicadas():
    db_path = 'financas.db'
    if not os.path.exists(db_path):
        print(f"Erro: Banco não encontrado: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # Encontrar duplicadas (mesmo user_id + nome + ativo=1)
    cursor.execute('''
        SELECT user_id, nome, COUNT(*) as qtd, GROUP_CONCAT(id) as ids
        FROM contas
        WHERE ativo = 1
        GROUP BY user_id, nome
        HAVING COUNT(*) > 1
    ''')
    
    duplicadas = cursor.fetchall()
    
    if not duplicadas:
        print("✅ Nenhuma conta duplicada encontrada.")
        conn.close()
        return
    
    print(f"🔍 Encontradas {len(duplicadas)} contas duplicadas:\n")
    
    for dup in duplicadas:
        user_id = dup['user_id']
        nome = dup['nome']
        ids_str = dup['ids']
        ids = [int(x) for x in ids_str.split(',')]
        
        print(f"   {user_id} / {nome}: {len(ids)} duplicatas (IDs: {ids})")
        
        # Manter a com menor ID (mais antiga), remover as outras
        id_manter = min(ids)
        ids_remover = [x for x in ids if x != id_manter]
        
        for id_rem in ids_remover:
            # Mover transações para a conta que vai ficar
            cursor.execute('UPDATE transacoes SET conta_id = ? WHERE conta_id = ?', (id_manter, id_rem))
            # Remover conta duplicada
            cursor.execute('DELETE FROM contas WHERE id = ?', (id_rem,))
            print(f"      ✅ Removida ID {id_rem}, transações movidas para ID {id_manter}")
    
    conn.commit()
    print(f"\n✅ Limpeza concluída! {len(duplicadas)} grupos de duplicatas resolvidos.")
    conn.close()

if __name__ == '__main__':
    limpar_contas_duplicadas()
