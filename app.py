from flask import Flask, jsonify
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
import logging
import os

app = Flask(__name__)

# Configuração de logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def extract_tracking_data(page, tracking_code):
    """Extrai dados de rastreamento da página"""
    try:
        # Aguarda elementos essenciais
        page.wait_for_selector("div.summary", timeout=15000)
        page.wait_for_selector(".nss-comp-tracking-content", timeout=15000)
        
        # Extrai summary
        summary_el = page.query_selector("div.summary")
        summary = summary_el.inner_text().strip() if summary_el else "Status não disponível"
        
        # Extrai eventos
        events = []
        items = page.query_selector_all(".nss-comp-tracking-item")
        
        for item in items:
            try:
                # Extrai tempo
                time_el = item.query_selector(".left .time")
                if time_el:
                    second_el = time_el.query_selector(".second")
                    day_el = time_el.query_selector(".day")
                    time_str = f"{second_el.inner_text().strip()} {day_el.inner_text().strip()}" if second_el and day_el else "Horário não informado"
                else:
                    time_str = "Horário não informado"
                
                # Extrai mensagem
                message_el = item.query_selector(".right .message")
                message = message_el.inner_text().strip() if message_el else "Detalhes não disponíveis"
                
                events.append({
                    "time": time_str,
                    "message": message
                })
            except Exception as e:
                logger.warning(f"Erro ao processar evento: {e}")
                continue
                
        return {
            "tracking_code": tracking_code,
            "summary": summary,
            "events": events,
            "status": "success"
        }
        
    except PlaywrightTimeoutError:
        raise Exception("Timeout ao carregar dados de rastreamento")
    except Exception as e:
        raise Exception(f"Erro ao extrair dados: {str(e)}")

@app.route("/track/<tracking_code>")
def track_package(tracking_code):
    """Endpoint para rastrear pacote"""
    try:
        if not tracking_code or len(tracking_code) < 5:
            return jsonify({
                "error": "Código de rastreamento inválido",
                "status": "error"
            }), 400
        
        with sync_playwright() as p:
            # Configuração do browser com timeout aumentado
            browser = p.chromium.launch(
                headless=True,
                args=['--no-sandbox', '--disable-setuid-sandbox', '--single-process', '--disable-dev-shm-usage']
            )
            
            page = browser.new_page()
            page.set_default_timeout(30000)
            
            url = f"https://spx.com.br/track?{tracking_code}"
            page.goto(url, timeout=40000, wait_until='domcontentloaded')
            
            tracking_data = extract_tracking_data(page, tracking_code)
            browser.close()
            
            return jsonify(tracking_data)
            
    except PlaywrightTimeoutError:
        return jsonify({
            "error": "Tempo limite excedido ao acessar o serviço de rastreamento",
            "status": "error"
        }), 504
        
    except Exception as e:
        logger.error(f"Erro no rastreamento {tracking_code}: {str(e)}")
        return jsonify({
            "error": "Não foi possível obter informações de rastreamento",
            "details": str(e),
            "status": "error"
        }), 500

@app.route("/health")
def health_check():
    """Endpoint de health check"""
    return jsonify({"status": "healthy", "service": "package-tracker"})

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Endpoint não encontrado", "status": "error"}), 404

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
