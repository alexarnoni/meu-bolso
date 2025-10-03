import hashlib
import secrets

def hash_password(password, salt):
    """Cria hash da senha com salt"""
    return hashlib.sha256((password + salt).encode()).hexdigest()

def verify_password(username, password):
    """Verifica se a senha está correta"""
    from models.database import get_db
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('SELECT password_hash, salt FROM usuarios WHERE username = ? AND ativo = 1', (username,))
        result = cursor.fetchone()
        
        if not result:
            return False
        
        stored_hash, salt = result
        password_hash = hash_password(password, salt)
        return password_hash == stored_hash

def update_last_login(username):
    """Atualiza último login do usuário"""
    from models.database import get_db
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute('UPDATE usuarios SET ultimo_login = CURRENT_TIMESTAMP WHERE username = ?', (username,))
