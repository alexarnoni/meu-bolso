import sqlite3

conn = sqlite3.connect('financas.db')
cursor = conn.cursor()

# Verificar estrutura da tabela contas
cursor.execute("PRAGMA table_info(contas)")
cols = cursor.fetchall()
print("Estrutura da tabela contas:")
for col in cols:
    print(f"  {col[1]} - {col[2]}")

# Verificar se tipo_conta existe
tipo_conta_exists = any(col[1] == 'tipo_conta' for col in cols)
print(f"\ntipo_conta existe: {tipo_conta_exists}")

# Testar inserção
try:
    cursor.execute("INSERT INTO contas (nome, tipo_conta, saldo_atual, limite_total, dia_fechamento, dia_vencimento, cor, user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", 
                   ('Teste2', 'corrente', 0.0, 0.0, 10, 15, '#3B82F6', 'teste2'))
    conn.commit()
    print("Inserção de teste bem-sucedida")
except Exception as e:
    print(f"Erro na inserção: {e}")

conn.close()
