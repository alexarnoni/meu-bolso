"""
Sistema de envio de emails para reset de senha
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from core import settings

def enviar_email_senha_resetada(email_destino, username, nova_senha):
    """
    Envia email com a nova senha temporária
    Retorna True se enviado com sucesso, False caso contrário
    """
    
    # Verificar configuração
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        print("⚠️  Configuração de email não encontrada (.env)")
        return False
    
    try:
        # Criar mensagem
        msg = MIMEMultipart('alternative')
        msg['Subject'] = '🔐 Senha Resetada - Meu Bolso'
        msg['From'] = settings.EMAIL_FROM
        msg['To'] = email_destino
        
        # Corpo do email em texto puro
        texto = f"""
Olá {username}!

Sua senha foi resetada pelo administrador do sistema.

Nova senha temporária: {nova_senha}

Por favor:
1. Faça login com esta senha
2. Vá em "⚙️ Meu Perfil" no menu
3. Altere sua senha imediatamente

IMPORTANTE: Esta senha é temporária e deve ser alterada.

Atenciosamente,
Equipe Meu Bolso

---
Esta é uma mensagem automática. Não responda este email.
        """
        
        # Corpo do email em HTML (mais bonito)
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 600px; margin: 0 auto; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9fafb; padding: 30px; border-radius: 0 0 10px 10px; }}
        .password-box {{ background: white; border: 2px solid #667eea; border-radius: 8px; padding: 20px; margin: 20px 0; text-align: center; }}
        .password {{ font-size: 24px; font-weight: bold; color: #667eea; letter-spacing: 2px; font-family: monospace; }}
        .warning {{ background: #fef3c7; border-left: 4px solid #f59e0b; padding: 15px; margin: 20px 0; }}
        .steps {{ background: white; padding: 20px; border-radius: 8px; margin: 20px 0; }}
        .step {{ margin: 10px 0; padding-left: 30px; position: relative; }}
        .step::before {{ content: "✓"; position: absolute; left: 0; color: #10b981; font-weight: bold; }}
        .footer {{ text-align: center; color: #6b7280; font-size: 12px; margin-top: 20px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🔐 Senha Resetada</h1>
    </div>
    <div class="content">
        <p>Olá <strong>{username}</strong>!</p>
        
        <p>Sua senha foi resetada pelo administrador do sistema.</p>
        
        <div class="password-box">
            <p style="margin: 0; color: #6b7280; font-size: 14px;">Nova senha temporária:</p>
            <p class="password">{nova_senha}</p>
        </div>
        
        <div class="warning">
            <strong>⚠️ IMPORTANTE:</strong> Esta senha é temporária e você deve alterá-la imediatamente após o login.
        </div>
        
        <div class="steps">
            <h3 style="margin-top: 0;">📋 Próximos passos:</h3>
            <div class="step">Faça login com esta senha temporária</div>
            <div class="step">Vá em "⚙️ Meu Perfil" no menu superior</div>
            <div class="step">Altere sua senha para uma nova segura (mínimo 6 caracteres)</div>
        </div>
        
        <p>Se você não solicitou esta alteração, entre em contato com o administrador imediatamente.</p>
        
        <div class="footer">
            <p>Atenciosamente,<br><strong>Equipe Meu Bolso</strong></p>
            <p style="margin-top: 20px;">Esta é uma mensagem automática. Não responda este email.</p>
        </div>
    </div>
</body>
</html>
        """
        
        # Anexar ambas as versões
        part1 = MIMEText(texto, 'plain', 'utf-8')
        part2 = MIMEText(html, 'html', 'utf-8')
        msg.attach(part1)
        msg.attach(part2)
        
        # Enviar
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT, timeout=10) as server:
            server.ehlo()
            if settings.SMTP_PORT == 587:
                server.starttls()
                server.ehlo()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        
        print(f"✅ Email enviado para {email_destino}")
        return True
        
    except Exception as e:
        print(f"❌ Erro ao enviar email: {e}")
        return False

def testar_configuracao_email():
    """
    Testa se a configuração de email está funcionando
    """
    print("Testando configuracao de email...")
    print(f"   SMTP Server: {settings.SMTP_SERVER}:{settings.SMTP_PORT}")
    print(f"   Usuario: {settings.SMTP_USER}")
    
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        print("ERRO: Variaveis de ambiente nao configuradas!")
        print("   Configure SMTP_USER e SMTP_PASSWORD no arquivo .env")
        return False
    
    try:
        with smtplib.SMTP(settings.SMTP_SERVER, settings.SMTP_PORT, timeout=10) as server:
            server.ehlo()
            if settings.SMTP_PORT == 587:
                server.starttls()
                server.ehlo()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        print("OK! Configuracao OK! Pronto para enviar emails.")
        return True
    except Exception as e:
        print(f"ERRO: {e}")
        print("\nDicas:")
        print("  • Gmail: Use 'Senha de App' (https://myaccount.google.com/apppasswords)")
        print("  • Verifique se as credenciais estao corretas no .env")
        print("  • Verifique sua conexao com a internet")
        return False

if __name__ == "__main__":
    # Teste
    testar_configuracao_email()
