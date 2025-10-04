import sqlite3

conn = sqlite3.connect('financas.db')
cursor = conn.cursor()

# Verificar constraints da tabela contas
cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='contas'")
create_sql = cursor.fetchone()[0]
print("CREATE TABLE contas:")
print(create_sql)

# Verificar índices únicos
cursor.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name LIKE '%contas%'")
indexes = cursor.fetchall()
print("\nÍndices:")
for idx in indexes:
    print(idx[0])

conn.close()
