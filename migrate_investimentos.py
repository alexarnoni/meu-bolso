import sqlite3, shutil
from datetime import datetime

conn = sqlite3.connect('financas.db')
cursor = conn.cursor()

# Backup
shutil.copy2('financas.db', f'backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db')

# Criar tabela
cursor.execute('''
    CREATE TABLE IF NOT EXISTS investimentos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        nome TEXT NOT NULL,
        tipo TEXT NOT NULL,
        valor_investido REAL NOT NULL,
        valor_atual REAL NOT NULL,
        data_investimento DATE NOT NULL,
        instituicao TEXT,
        observacoes TEXT,
        ativo BOOLEAN DEFAULT 1,
        criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES usuarios(username)
    )
''')

cursor.execute('CREATE INDEX IF NOT EXISTS idx_investimentos_user ON investimentos(user_id)')

conn.commit()
conn.close()
print("OK - Tabela investimentos criada")
