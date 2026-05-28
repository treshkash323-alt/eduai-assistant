# 1. ИМПОРТЫ
from flask import Flask, request, jsonify, Response, session, send_from_directory
from flask_cors import CORS
from openai import OpenAI
import logging
import time
import os
import json
from datetime import datetime
from functools import wraps

# 2. СОЗДАНИЕ ПРИЛОЖЕНИЯ (ЭТО ДОЛЖНО БЫТЬ ДО МАРШРУТОВ!)
app = Flask(__name__)
CORS(app)
app.secret_key = os.urandom(24)

# Инициализация OpenAI
client = OpenAI(
    base_url="http://localhost:1234/v1",
    api_key="not-needed"
)

# 3. МАРШРУТЫ (ТЕПЕРЬ МОЖНО!)
@app.route('/logo_gold_wings.png')
def serve_logo():
    return send_from_directory('.', 'logo_gold_wings.png')

@app.route('/')
def serve_index():
    return send_from_directory('.', 'index.html')

# ... остальной код (логирование, остальные маршруты) ...
logger = logging.getLogger("EduAI")

# --- Простая система ролей ---
USERS = {
    "admin": {"password": "edu2026", "role": "administrator", "name": "Администратор"},
    "teacher1": {"password": "t1", "role": "teacher", "name": "Учитель 1 (Математика)"},
    "teacher2": {"password": "t2", "role": "teacher", "name": "Учитель 2 (Физика)"},
    "parent1": {"password": "p1", "role": "parent", "name": "Родитель"},
    "baby": {"password": "b1", "role": "student", "name": "Малыш"},
    "preschool": {"password": "d1", "role": "student", "name": "Дошкольник"},
    "student0": {"password": "s0", "role": "student", "name": "Ученик 1-4 класс"},
    "student1": {"password": "s1", "role": "student", "name": "Школьник 5-7 класс"},
    "student2": {"password": "s2", "role": "student", "name": "Школьник 8-11 класс"}
}

MODELS = [
    {"id": "qwen/qwen3.6-27b", "name": "Qwen 3.6 (27B) — Универсал"},
    {"id": "google/gemma-4-31b", "name": "Gemma 4 (31B) — Педагог"},
    {"id": "meta-llama-3.1-70b-instruct", "name": "Llama 3.1 (70B) — Аналитик"}
]

# --- Middleware для проверки авторизации ---
def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user' not in session:
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated

# --- API Endpoints ---
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username')
    password = data.get('password')
    
    if username in USERS and USERS[username]['password'] == password:
        session['user'] = username
        session['role'] = USERS[username]['role']
        session['name'] = USERS[username]['name']
        logger.info(f"User logged in: {username} ({session['role']})")
        return jsonify({"success": True, "user": session['name'], "role": session['role']})
    return jsonify({"success": False, "error": "Invalid credentials"}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"success": True})

@app.route('/api/user', methods=['GET'])
def get_user():
    if 'user' in session:
        return jsonify({"name": session['name'], "role": session['role']})
    return jsonify({"authenticated": False})

@app.route('/api/models', methods=['GET'])
def get_models():
    return jsonify(MODELS)

@app.route('/api/health', methods=['GET'])
def health_check():
    start = time.time()
    try:
        client.models.list()
        latency = round((time.time() - start) * 1000, 2)
        return jsonify({"status": "online", "latency_ms": latency, "timestamp": datetime.now().isoformat()})
    except Exception as e:
        logger.error(f"LM Studio unreachable: {e}")
        return jsonify({"status": "offline", "error": str(e)}), 503

# --- SSE Streaming Endpoint ---
@app.route('/chat/stream', methods=['POST'])
@require_auth
def chat_stream():
    try:
        data = request.json
        user_msg = data['message'].strip()
        model_id = data.get('model', MODELS[0]['id'])
        
        logger.info(f"Stream request -> Model: {model_id} | User: {session['name']}")
        
        def generate():
            try:
                response = client.chat.completions.create(
                    model=model_id,
                    messages=[
                        {"role": "system", "content": "Ты полезный ассистент для обучения школьников. Отвечай просто, структурно и дружелюбно."},
                        {"role": "user", "content": user_msg}
                    ],
                    temperature=0.7,
                    stream=True
                )
                
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"
                
                yield f"data: {json.dumps({'type': 'done'})}\n\n"
                
            except Exception as e:
                logger.exception("Stream generation failed")
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        
        return Response(generate(), mimetype='text/event-stream')
    
    except Exception as e:
        logger.exception("Chat stream endpoint failed")
        return jsonify({"error": str(e)}), 500

# --- Экспорт в файл ---
@app.route('/api/export', methods=['POST'])
@require_auth
def export_chat():
    try:
        data = request.json
        chat_history = data.get('history', [])
        format_type = data.get('format', 'txt')
        
        if format_type == 'json':
            content = json.dumps(chat_history, ensure_ascii=False, indent=2)
            mime_type = 'application/json'
            filename = f"eduai_chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        elif format_type == 'md':
            content = "# EduAI Assistant Chat Log\n\n"
            for msg in chat_history:
                role = "👤 User" if msg['role'] == 'user' else "🤖 AI"
                content += f"### {role}\n{msg['content']}\n\n"
            mime_type = 'text/markdown'
            filename = f"eduai_chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        else:
            content = "EduAI Assistant - Chat Log\n" + "="*40 + "\n\n"
            for msg in chat_history:
                role = "User" if msg['role'] == 'user' else "AI"
                content += f"[{role}]: {msg['content']}\n\n"
            mime_type = 'text/plain'
            filename = f"eduai_chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        return Response(
            content,
            mimetype=mime_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    
    except Exception as e:
        logger.exception("Export failed")
        return jsonify({"error": str(e)}), 500

# --- Заглушка для RAG ---
@app.route('/api/rag/status', methods=['GET'])
def rag_status():
    return jsonify({
        "status": "coming_soon",
        "message": "RAG модуль в разработке. Ожидайте обновления.",
        "features": ["Загрузка документов (PDF, TXT, DOCX)", "Векторный поиск по базе знаний", "Контекстные ответы с цитатами"]
    })

if __name__ == '__main__':
    logger.info("🚀 EduAI Assistant Backend starting on port 5000")
    logger.info("📝 Default logins: admin/edu2026, teacher1/t1, parent1/p1")
    app.run(debug=True, port=5000, host='127.0.0.1')