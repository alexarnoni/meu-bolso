#!/usr/bin/env python3
"""
Script para configurar HTTPS com certificado SSL auto-assinado
"""
import os
import ssl
import subprocess
from datetime import datetime, timedelta

def create_self_signed_cert():
    """Criar certificado SSL auto-assinado"""
    print("🔐 Criando certificado SSL auto-assinado...")
    
    # Criar diretório para certificados
    os.makedirs('certs', exist_ok=True)
    
    # Comando para gerar certificado
    cmd = [
        'openssl', 'req', '-x509', '-newkey', 'rsa:4096', '-keyout', 'certs/key.pem',
        '-out', 'certs/cert.pem', '-days', '365', '-nodes',
        '-subj', '/C=BR/ST=SP/L=SaoPaulo/O=MeuBolso/CN=144.22.239.128'
    ]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        print("✅ Certificado SSL criado com sucesso!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Erro ao criar certificado: {e}")
        return False
    except FileNotFoundError:
        print("❌ OpenSSL não encontrado. Instalando...")
        return install_openssl()

def install_openssl():
    """Instalar OpenSSL se não estiver disponível"""
    try:
        # Tentar instalar via apt (Ubuntu/Debian)
        subprocess.run(['sudo', 'apt', 'update'], check=True)
        subprocess.run(['sudo', 'apt', 'install', '-y', 'openssl'], check=True)
        print("✅ OpenSSL instalado com sucesso!")
        return create_self_signed_cert()
    except subprocess.CalledProcessError:
        print("❌ Não foi possível instalar OpenSSL automaticamente.")
        print("📋 Instale manualmente:")
        print("   Ubuntu/Debian: sudo apt install openssl")
        print("   CentOS/RHEL: sudo yum install openssl")
        return False

def create_https_app():
    """Criar versão HTTPS da aplicação"""
    https_code = '''
import os
import ssl

os.environ.setdefault('MEU_BOLSO_USE_HTTPS', '1')

from app import app

if __name__ == '__main__':
    # Configurar contexto SSL
    context = ssl.SSLContext(ssl.PROTOCOL_TLSv1_2)
    context.load_cert_chain('certs/cert.pem', 'certs/key.pem')
    
    print("🔐 Iniciando servidor HTTPS...")
    print("🌐 Acesse: https://144.22.239.128:5000")
    print("⚠️  Seu navegador pode mostrar aviso de segurança (normal para certificado auto-assinado)")
    
    app.run(
        host='0.0.0.0',
        port=5000,
        ssl_context=context,
        debug=False
    )
'''
    
    with open('app_https.py', 'w') as f:
        f.write(https_code)

    print("✅ Arquivo app_https.py criado!")

def main():
    print("🚀 Configurando HTTPS para Meu Bolso...")
    print("=" * 50)
    
    if create_self_signed_cert():
        create_https_app()
        print("\n🎉 Configuração HTTPS concluída!")
        print("\n📋 Próximos passos:")
        print("1. Execute: python app_https.py")
        print("2. Acesse: https://144.22.239.128:5000")
        print("3. Aceite o aviso de segurança do navegador")
        print("4. (Serviços) Configure a variável MEU_BOLSO_USE_HTTPS=1 antes de iniciar o processo")

        print("\n🔒 Sua aplicação agora está protegida com HTTPS!")
    else:
        print("\n❌ Falha na configuração HTTPS")
        print("💡 Você ainda pode usar HTTP, mas sem criptografia")

if __name__ == "__main__":
    main()
