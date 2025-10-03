#!/usr/bin/env python3
"""
Servidor simples para manter a porta 80 sempre ocupada.
Este script cria um servidor HTTP básico que responde na porta 80.
"""

import socket
import threading
import time
import signal
import sys
from datetime import datetime

class Port80Server:
    def __init__(self):
        self.running = True
        self.server_socket = None
        
    def handle_client(self, client_socket, address):
        """Manipula conexões de clientes"""
        try:
            # Recebe a requisição
            request = client_socket.recv(1024).decode('utf-8')
            
            # Resposta simples
            response = """HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Connection: close

<!DOCTYPE html>
<html>
<head>
    <title>Porta 80 Ocupada</title>
    <meta charset="utf-8">
</head>
<body>
    <h1>Porta 80 está ocupada!</h1>
    <p>Servidor ativo desde: {}</p>
    <p>Timestamp: {}</p>
</body>
</html>""".format(datetime.now().strftime("%Y-%m-%d %H:%M:%S"), 
                 datetime.now().isoformat())
            
            client_socket.send(response.encode('utf-8'))
            
        except Exception as e:
            print(f"Erro ao processar cliente {address}: {e}")
        finally:
            client_socket.close()
    
    def start_server(self):
        """Inicia o servidor na porta 80"""
        try:
            # Cria o socket
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            # Tenta bind na porta 80
            try:
                self.server_socket.bind(('0.0.0.0', 80))
                print("✓ Servidor iniciado na porta 80")
            except PermissionError:
                print("❌ Erro: Precisa de privilégios de root para usar a porta 80")
                print("Execute com: sudo python3 port_80_server.py")
                return False
            except OSError as e:
                print(f"❌ Erro ao fazer bind na porta 80: {e}")
                return False
            
            # Escuta conexões
            self.server_socket.listen(5)
            print("✓ Aguardando conexões na porta 80...")
            
            while self.running:
                try:
                    client_socket, address = self.server_socket.accept()
                    print(f"✓ Conexão recebida de {address}")
                    
                    # Cria thread para cada cliente
                    client_thread = threading.Thread(
                        target=self.handle_client, 
                        args=(client_socket, address)
                    )
                    client_thread.daemon = True
                    client_thread.start()
                    
                except socket.error as e:
                    if self.running:
                        print(f"Erro no socket: {e}")
                    break
                    
        except KeyboardInterrupt:
            print("\n✓ Interrompido pelo usuário")
        except Exception as e:
            print(f"❌ Erro no servidor: {e}")
        finally:
            self.stop_server()
            
        return True
    
    def stop_server(self):
        """Para o servidor"""
        self.running = False
        if self.server_socket:
            self.server_socket.close()
            print("✓ Servidor parado")

def signal_handler(signum, frame):
    """Manipula sinais para parada limpa"""
    print(f"\n✓ Recebido sinal {signum}, parando servidor...")
    server.stop_server()
    sys.exit(0)

if __name__ == "__main__":
    server = Port80Server()
    
    # Registra handlers para sinais
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    print("=== Servidor Porta 80 ===")
    print("Mantendo a porta 80 sempre ocupada...")
    print("Pressione Ctrl+C para parar")
    print()
    
    server.start_server()