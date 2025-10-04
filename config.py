"""
Configurações centralizadas da aplicação
"""
import os
from dotenv import load_dotenv

# Carregar variáveis de ambiente uma vez só
load_dotenv()

class EmailConfig:
    """Configurações de email"""
    SMTP_SERVER = os.environ.get('SMTP_SERVER', 'smtp.gmail.com')
    SMTP_PORT = int(os.environ.get('SMTP_PORT', '587'))
    SMTP_USER = os.environ.get('SMTP_USER', '')
    SMTP_PASSWORD = os.environ.get('SMTP_PASSWORD', '')
    EMAIL_FROM = os.environ.get('EMAIL_FROM', 'Meu Bolso <noreply@meubolso.com>')

class DatabaseConfig:
    """Configurações de banco de dados"""
    DATABASE_PATH = os.environ.get('DATABASE_PATH', 'financas.db')

class AppConfig:
    """Configurações gerais da aplicação"""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key')
    DEBUG = os.environ.get('DEBUG', 'False').lower() == 'true'
