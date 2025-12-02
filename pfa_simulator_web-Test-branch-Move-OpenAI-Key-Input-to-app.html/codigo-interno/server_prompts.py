#!/usr/bin/env python3
"""
Servidor Simple para Editor de Prompts - PFA Simulator

Obra Propietaria © 2025 Rodrigo A. Figueroa. Uso educativo restringido.
Prohibida redistribución o creación de derivados sin autorización escrita.
Ver LICENSE y TERMS_OF_USE.md.

Este servidor permite guardar automáticamente los prompts editados
en el archivo prompts.json sin necesidad de conocimientos técnicos.

Uso:
    python server_prompts.py

Luego abre editor_prompts.html en tu navegador.
"""

import json
import os
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
import logging

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class PromptsHandler(SimpleHTTPRequestHandler):
    """Manejador personalizado para el servidor de prompts."""
    
    def do_POST(self):
        """Manejar solicitudes POST para guardar prompts."""
        try:
            # Obtener la ruta de la solicitud
            parsed_path = urlparse(self.path)
            
            if parsed_path.path == '/save_prompts':
                # Guardar prompts
                self.save_prompts()
            elif parsed_path.path == '/save_feedback':
                # Guardar feedback y (opcional) crear GitHub Issue desde servidor
                self.save_feedback()
            else:
                # Para otras rutas, usar el comportamiento por defecto
                return SimpleHTTPRequestHandler.do_POST(self)
                
        except Exception as e:
            logging.error(f"Error en POST: {e}")
            self.send_error(500, f"Error interno: {str(e)}")
    
    def save_prompts(self):
        """Guardar los prompts recibidos en el archivo prompts.json."""
        try:
            # Obtener el contenido del cuerpo de la solicitud
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            # Parsear el JSON
            prompts_data = json.loads(post_data.decode('utf-8'))
            
            # Guardar en el archivo prompts.json
            with open('prompts.json', 'w', encoding='utf-8') as f:
                json.dump(prompts_data, f, indent=2, ensure_ascii=False)
            
            logging.info("Prompts guardados exitosamente")
            
            # Enviar respuesta de éxito
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            
            response = {"status": "success", "message": "Prompts guardados correctamente"}
            self.wfile.write(json.dumps(response).encode('utf-8'))
            
        except json.JSONDecodeError as e:
            logging.error(f"Error al parsear JSON: {e}")
            self.send_error(400, "JSON inválido")
        except Exception as e:
            logging.error(f"Error al guardar prompts: {e}")
            self.send_error(500, f"Error al guardar: {str(e)}")
    
    def do_OPTIONS(self):
        """Manejar solicitudes OPTIONS para CORS."""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def save_feedback(self):
        """Guardar reporte de feedback recibido y opcionalmente crear un Issue en GitHub.

        Recibe JSON con keys: type, description, email (optional), context.
        Guarda un registro local en feedback_reports/ y, si está configurado,
        crea un issue en GitHub usando GITHUB_TOKEN y GITHUB_REPO del entorno.
        """
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            payload = json.loads(post_data.decode('utf-8'))

            # Guardar en carpeta de registros de feedback
            os.makedirs('feedback_reports', exist_ok=True)
            from datetime import datetime
            ts = datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
            filename = os.path.join('feedback_reports', f'feedback_{ts}.json')
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)

            # Añadir a un log acumulado
            log_file = 'feedback_reports.json'
            logs = []
            if os.path.exists(log_file):
                try:
                    with open(log_file, 'r', encoding='utf-8') as fh:
                        logs = json.load(fh)
                except Exception:
                    logs = []

            logs.append({'timestamp': ts, 'payload': payload})
            with open(log_file, 'w', encoding='utf-8') as fh:
                json.dump(logs, fh, indent=2, ensure_ascii=False)

            # Intentar crear Issue en GitHub si está configurado
            gh_token = os.environ.get('GITHUB_TOKEN')
            gh_repo = os.environ.get('GITHUB_REPO')
            issue_url = None

            if gh_token and gh_repo:
                try:
                    import requests
                    # Build issue
                    t = payload.get('type', 'feedback')
                    desc = payload.get('description', '')[:200]
                    title = f"[{t.upper()}] {desc}"
                    body = """
Automatic report from PFA Simulator feedback widget

---
"""
                    # Try to include payload details in the body
                    body += '\n' + json.dumps(payload, indent=2, ensure_ascii=False)
                    label_map = {
                        'bug': ['bug'],
                        'suggestion': ['enhancement'],
                        'comment': ['discussion']
                    }
                    labels = label_map.get(payload.get('type'), ['feedback'])

                    headers = {
                        'Accept': 'application/vnd.github+json',
                        'Authorization': f'token {gh_token}'
                    }
                    api_url = f'https://api.github.com/repos/{gh_repo}/issues'
                    res = requests.post(api_url, json={'title': title, 'body': body, 'labels': labels}, headers=headers, timeout=10)
                    if res.status_code in (200, 201):
                        jr = res.json()
                        issue_url = jr.get('html_url')
                        logging.info(f'GitHub issue created: {issue_url}')
                    else:
                        logging.error(f'GitHub issue creation failed: {res.status_code} - {res.text}')
                except Exception as e:
                    logging.error(f'Error creando issue en GitHub: {e}')

            # Responder con éxito y posible issue_url
            resp = {'status': 'ok', 'saved_to': filename}
            if issue_url:
                resp['issue_url'] = issue_url

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            self.wfile.write(json.dumps(resp).encode('utf-8'))

        except json.JSONDecodeError as e:
            logging.error(f'Error al parsear JSON del feedback: {e}')
            self.send_error(400, 'JSON inválido en payload')
        except Exception as e:
            logging.error(f'Error al guardar feedback: {e}')
            self.send_error(500, f'Error interno: {e}')
    
    def end_headers(self):
        """Agregar headers CORS a todas las respuestas."""
        self.send_header('Access-Control-Allow-Origin', '*')
        SimpleHTTPRequestHandler.end_headers(self)

def create_backup():
    """Crear una copia de seguridad del archivo prompts.json."""
    if os.path.exists('prompts.json'):
        import shutil
        from datetime import datetime
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_name = f'prompts_backup_{timestamp}.json'
        
        try:
            shutil.copy2('prompts.json', backup_name)
            logging.info(f"Copia de seguridad creada: {backup_name}")
        except Exception as e:
            logging.error(f"Error al crear copia de seguridad: {e}")

def main():
    """Función principal del servidor."""
    # Puerto del servidor
    PORT = 8000
    
    # Crear copia de seguridad antes de iniciar
    create_backup()
    
    try:
        # Crear y configurar el servidor
        server = HTTPServer(('localhost', PORT), PromptsHandler)
        
        print("🚀 Servidor de Prompts PFA Simulator iniciado!")
        print(f"📡 Servidor ejecutándose en: http://localhost:{PORT}")
        print("🌐 Abre '1. Editor de Prompts.html' en tu navegador")
        print("💾 Los prompts se guardarán automáticamente")
        print("⏹️  Presiona Ctrl+C para detener el servidor")
        print("-" * 50)
        
        # Iniciar el servidor
        server.serve_forever()
        
    except KeyboardInterrupt:
        print("\n⏹️  Servidor detenido por el usuario")
        print("👋 ¡Hasta luego!")
    except Exception as e:
        print(f"❌ Error al iniciar el servidor: {e}")
        logging.error(f"Error del servidor: {e}")

if __name__ == "__main__":
    main()
