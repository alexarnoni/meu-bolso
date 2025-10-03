
import ssl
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
