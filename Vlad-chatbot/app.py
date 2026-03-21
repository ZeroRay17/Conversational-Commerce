import os
import traceback
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from config import DevelopmentConfig, ProductionConfig

# ✅ carrega .env ANTES de importar o agent
load_dotenv()

from agent import chat  # noqa: E402

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ✅ aponta templates para a pasta do projeto (index.html pode ficar na raiz)
app = Flask(
    __name__,
    template_folder=BASE_DIR,
    static_folder=BASE_DIR,
    static_url_path=""
)

if os.getenv("FLASK_ENV") == "production":
    app.config.from_object(ProductionConfig)
    print("⚠️ MODO DE PRODUÇÃO ATIVO: Debugger Desativado por Segurança.")
else:
    app.config.from_object(DevelopmentConfig)
    print("🚀 MODO DE DESENVOLVIMENTO: Debugger Ativo (Atenção ao PIN no console).")

@app.get("/")
def home():
    return render_template("index.html")

@app.post("/api/chat")
def api_chat():
    data = request.get_json(force=True) or {}
    user_message = (data.get("message") or "").strip()

    if not user_message:
        return jsonify({"error": "A mensagem não pode estar vazia."}), 400

    try:
        reply = chat(user_message)
        return jsonify({"reply": reply})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"Erro interno no processamento: {str(e)}"}), 500

if __name__ == "__main__":
    host = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_RUN_PORT", 5000))
    debug = os.getenv("FLASK_ENV") != "production"
    app.run(host=host, port=port, debug=debug)
