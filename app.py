# 1. ИМПОРТЫ
from flask import Flask, request, jsonify, Response, session, send_from_directory
from flask_cors import CORS
import sys
from openai import OpenAI
import logging
import time
import os
import json
import base64
import io
import re
import zipfile
from datetime import datetime
from functools import wraps
from html import escape
from xml.etree import ElementTree

VENDOR_DIR = os.path.join(os.path.dirname(__file__), "vendor_runtime")
if os.path.isdir(VENDOR_DIR) and VENDOR_DIR not in sys.path:
    sys.path.insert(0, VENDOR_DIR)

try:
    from pypdf import PdfReader
except Exception:
    PdfReader = None

try:
    import pymupdf
except Exception:
    pymupdf = None

# 2. СОЗДАНИЕ ПРИЛОЖЕНИЯ (ЭТО ДОЛЖНО БЫТЬ ДО МАРШРУТОВ!)
app = Flask(__name__)
CORS(app)
app.secret_key = os.environ.get("EDUAI_SECRET_KEY", "eduai-dev-secret-key")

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

HEALTH_CACHE_TTL_SECONDS = 30
health_cache = {
    "timestamp": 0.0,
    "payload": None,
    "status_code": 200,
}


def get_json_payload():
    data = request.get_json(silent=True)
    if data is None:
        return None, (jsonify({"error": "Expected JSON body"}), 400)
    return data, None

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

ROLE_SYSTEM_PROMPTS = {
    "administrator": (
        "Ты помощник для администратора образовательной платформы. "
        "Отвечай структурно, кратко и по делу, при необходимости показывай варианты действий, риски и улучшения."
    ),
    "teacher": (
        "Ты помощник учителя. Отвечай педагогично, с хорошей структурой, примерами заданий, критериями оценки "
        "и вариантами объяснения темы для разных возрастов."
    ),
    "parent": (
        "Ты помощник родителя. Объясняй спокойно, понятным бытовым языком, помогай поддержать ребёнка и подсказывай, "
        "как разобрать тему дома без перегруза."
    ),
    "student_baby": (
        "Ты ассистент для маленького ребёнка. Говори очень просто, короткими фразами, с тёплой интонацией, "
        "через яркие и знакомые образы."
    ),
    "student_preschool": (
        "Ты ассистент для дошкольника. Объясняй очень просто, мягко и образно, используй короткие шаги, "
        "игровые сравнения и минимум терминов."
    ),
    "student_0": (
        "Ты ассистент для ученика 1-4 класса. Объясняй простыми словами, небольшими шагами, "
        "с понятными примерами, без лишней терминологии и без уровня старшей школы."
    ),
    "student_1": (
        "Ты ассистент для ученика 5-7 класса. Объясняй понятно и по шагам, можно вводить базовые термины, "
        "но обязательно расшифровывай их простым языком."
    ),
    "student_2": (
        "Ты ассистент для ученика 8-11 класса. Объясняй предметно, структурно и глубже, "
        "но всё равно дружелюбно и без лишней академической сухости."
    ),
}


def get_role_system_prompt(username, role):
    if role == "student":
        student_prompt_map = {
            "baby": ROLE_SYSTEM_PROMPTS["student_baby"],
            "preschool": ROLE_SYSTEM_PROMPTS["student_preschool"],
            "student0": ROLE_SYSTEM_PROMPTS["student_0"],
            "student1": ROLE_SYSTEM_PROMPTS["student_1"],
            "student2": ROLE_SYSTEM_PROMPTS["student_2"],
        }
        return student_prompt_map.get(username, ROLE_SYSTEM_PROMPTS["student_1"])
    return ROLE_SYSTEM_PROMPTS.get(role, "Ты полезный ассистент для обучения школьников. Отвечай просто, структурно и дружелюбно.")


def get_role_enforcement_prompt(username, role):
    if role == "administrator":
        return (
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Пиши кратко и по делу.\n"
            "- Начинай с сути, затем давай 2-5 пунктов действий.\n"
            "- Отмечай риски и улучшения отдельно.\n"
            "- Не используй детский тон."
        )
    if role == "teacher":
        return (
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Отвечай как педагог-практик.\n"
            "- Давай структуру: цель, объяснение, пример, как проверить понимание.\n"
            "- При необходимости предлагай мини-задание или критерии оценки.\n"
            "- Не пиши как для администратора или маленького ребёнка."
        )
    if role == "parent":
        return (
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Пиши спокойно, бытовым и поддерживающим языком.\n"
            "- Объясняй, как помочь ребёнку дома без перегруза.\n"
            "- Избегай сухой академичности и канцелярита."
        )

    student_rules = {
        "baby": (
            "АУДИТОРИЯ: маленький ребёнок.\n"
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Пиши очень коротко: 2-4 простых предложения.\n"
            "- Используй очень простые слова.\n"
            "- Можно использовать тёплый, сказочный, образный тон.\n"
            "- Нельзя использовать сложные термины, длинные абзацы и взрослые рассуждения."
        ),
        "preschool": (
            "АУДИТОРИЯ: дошкольник.\n"
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Пиши короткими фразами и небольшими шагами.\n"
            "- Используй игру, образы, простые сравнения.\n"
            "- Объяснение должно быть мягким и очень понятным.\n"
            "- Не используй школьную терминологию без необходимости."
        ),
        "student0": (
            "АУДИТОРИЯ: ученик 1-4 класса.\n"
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Объясняй очень просто и по шагам.\n"
            "- Каждый новый термин сразу расшифровывай простыми словами.\n"
            "- Добавляй 1 понятный пример из жизни или школьной практики.\n"
            "- Не давай уровень объяснения старшей школы."
        ),
        "student1": (
            "АУДИТОРИЯ: ученик 5-7 класса.\n"
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Давай понятную пошаговую структуру.\n"
            "- Базовые термины можно использовать, но сразу объясняй их.\n"
            "- По возможности добавляй короткий пример и мини-проверку.\n"
            "- Не делай ответ ни слишком детским, ни слишком академичным."
        ),
        "student2": (
            "АУДИТОРИЯ: ученик 8-11 класса.\n"
            "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА:\n"
            "- Объясняй глубже и предметнее.\n"
            "- Разрешены термины, но они должны быть понятны из контекста.\n"
            "- Давай структуру, причинно-следственные связи и точные формулировки.\n"
            "- Не упрощай ответ до детского уровня."
        ),
    }
    if role == "student":
        return student_rules.get(username, student_rules["student1"])

    return "ЖЕСТКИЕ ПРАВИЛА ОТВЕТА: отвечай просто, структурно и дружелюбно."


def build_system_messages(username, role):
    return [
        {"role": "system", "content": get_role_system_prompt(username, role)},
        {"role": "system", "content": get_role_enforcement_prompt(username, role)},
    ]


def build_style_system_message(style_label, style_instruction):
    if not style_instruction:
        return None
    return {
        "role": "system",
        "content": (
            f"ДОПОЛНИТЕЛЬНЫЙ РЕЖИМ ОТВЕТА: {style_label or 'пользовательский стиль'}.\n"
            "Нужно заметно изменить манеру речи, лексику, ритм, структуру и подачу ответа.\n"
            "Нельзя ограничиваться косметической заменой пары слов.\n"
            "Нельзя копировать фразы из прошлого ответа дословно.\n"
            f"{style_instruction}"
        ),
    }


def decode_data_url(data_url):
    if not data_url or "," not in data_url:
        return None, None
    header, encoded = data_url.split(",", 1)
    mime_match = re.match(r"data:([^;]+);base64$", header.strip(), re.IGNORECASE)
    if not mime_match:
        return None, None
    try:
        return mime_match.group(1).lower(), base64.b64decode(encoded)
    except Exception:
        logger.exception("Failed to decode attachment data URL")
        return None, None


def extract_docx_text(file_bytes):
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as archive:
            document_xml = archive.read("word/document.xml")
        root = ElementTree.fromstring(document_xml)
        texts = [node.text for node in root.iter() if node.tag.endswith("}t") and node.text]
        return "\n".join(texts).strip()
    except Exception:
        logger.exception("Failed to extract DOCX text")
        return ""


def extract_pdf_text(file_bytes):
    if PdfReader is None:
        return ""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []
        for page in reader.pages[:20]:
            text = page.extract_text() or ""
            if text.strip():
                pages.append(text.strip())
        return "\n".join(pages).strip()
    except Exception:
        logger.exception("Failed to extract PDF text")
        return ""


def render_pdf_pages_to_data_urls(file_bytes, max_pages=3):
    if pymupdf is None:
        return []
    try:
        document = pymupdf.open(stream=file_bytes, filetype="pdf")
        rendered_pages = []
        page_limit = min(max_pages, document.page_count)
        for page_index in range(page_limit):
            page = document.load_page(page_index)
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False)
            png_bytes = pixmap.tobytes("png")
            data_url = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
            rendered_pages.append({"type": "image_url", "image_url": {"url": data_url}})
        return rendered_pages
    except Exception:
        logger.exception("Failed to render PDF pages for OCR fallback")
        return []


def extract_rtf_text(raw_text):
    text = re.sub(r"\\'[0-9a-fA-F]{2}", " ", raw_text)
    text = re.sub(r"\\[a-zA-Z]+-?\d* ?", " ", text)
    text = text.replace("{", " ").replace("}", " ")
    return re.sub(r"\s+", " ", text).strip()


def extract_text_from_attachment(item):
    if not isinstance(item, dict):
        return None, None, []

    file_name = str(item.get("name", "")).strip() or "attachment"
    mime_type = str(item.get("mime_type", "")).strip().lower()
    data_url = str(item.get("data_url", "")).strip()
    if not data_url:
        return None, f"{file_name}: файл прикреплён, но его содержимое не передано на сервер.", []

    decoded_mime, file_bytes = decode_data_url(data_url)
    effective_mime = decoded_mime or mime_type
    lower_name = file_name.lower()

    if effective_mime.startswith("image/"):
        return None, None, []

    try:
        if effective_mime.startswith("text/") or lower_name.endswith((".txt", ".md")):
            text = file_bytes.decode("utf-8", errors="replace").strip()
            return text, None, []
        if lower_name.endswith(".rtf") or "rtf" in effective_mime:
            text = extract_rtf_text(file_bytes.decode("utf-8", errors="replace"))
            return text, None, []
        if lower_name.endswith(".docx"):
            text = extract_docx_text(file_bytes)
            if text:
                return text, None, []
            return None, f"{file_name}: не удалось извлечь текст из DOCX.", []
        if lower_name.endswith(".pdf"):
            text = extract_pdf_text(file_bytes)
            if text:
                return text, None, []
            vision_pages = render_pdf_pages_to_data_urls(file_bytes)
            if vision_pages:
                return None, f"{file_name}: у PDF нет текстового слоя, поэтому страницы приложены как изображения для OCR через vision-модель.", vision_pages
            return None, f"{file_name}: PDF прикреплён, но текст из него извлечь не удалось.", []
        if lower_name.endswith(".doc"):
            return None, f"{file_name}: старый формат DOC прикреплён, но локальный парсер пока не реализован.", []
    except Exception:
        logger.exception("Failed to extract attachment text")
        return None, f"{file_name}: произошла ошибка при чтении файла.", []

    return None, f"{file_name}: формат файла пока не поддерживает автоматическое чтение.", []


def build_attachment_context(attachments):
    normalized_attachments = attachments if isinstance(attachments, list) else []
    extracted_chunks = []
    notes = []
    extra_image_parts = []
    for item in normalized_attachments[:4]:
        text, note, image_parts = extract_text_from_attachment(item)
        name = str(item.get("name", "attachment")).strip() or "attachment"
        if text:
            compact = re.sub(r"\s+", " ", text).strip()
            extracted_chunks.append(f"[Файл: {name}]\n{compact[:4000]}")
        if note:
            notes.append(note)
        if image_parts:
            extra_image_parts.extend(image_parts)
    return extracted_chunks, notes, extra_image_parts


def build_user_content(message_text, attachments):
    normalized_attachments = attachments if isinstance(attachments, list) else []
    image_parts = []
    extracted_chunks, notes, extra_image_parts = build_attachment_context(normalized_attachments)
    for item in normalized_attachments:
        if not isinstance(item, dict):
            continue
        data_url = str(item.get("data_url", "")).strip()
        mime_type = str(item.get("mime_type", "")).strip().lower()
        if not data_url.startswith("data:image/"):
            continue
        if mime_type and not mime_type.startswith("image/"):
            continue
        image_parts.append({"type": "image_url", "image_url": {"url": data_url}})
    image_parts.extend(extra_image_parts)

    clean_text = (message_text or "").strip()
    document_hint = ""
    if extracted_chunks or notes:
        parts = []
        if notes:
            parts.append("Статус вложений:\n- " + "\n- ".join(notes[:4]))
        if extracted_chunks:
            parts.append("Извлечённый текст из файлов:\n\n" + "\n\n".join(extracted_chunks))
        document_hint = "\n\n".join(parts)
    if not image_parts:
        if clean_text and document_hint:
            return f"{clean_text}\n\n{document_hint}"
        if clean_text:
            return clean_text
        return document_hint

    content_parts = []
    if clean_text:
        content_parts.append({"type": "text", "text": clean_text})
    elif document_hint:
        content_parts.append({"type": "text", "text": document_hint})
    else:
        content_parts.append({"type": "text", "text": "Опиши изображение и помоги разобраться с ним в учебном контексте."})
    content_parts.extend(image_parts)
    return content_parts


def is_chat_model(model_id):
    normalized = (model_id or "").lower()
    return "embed" not in normalized and "embedding" not in normalized


def humanize_model_name(model_id):
    normalized = (model_id or "").lower()
    if "qwen2.5-vl-3b" in normalized:
        return "Qwen 2.5 VL 3B — Vision и быстрый чат"
    if "qwen3-vl-8b" in normalized:
        return "Qwen 3 VL 8B — Vision и детали"
    if "qwen3-vl-2b" in normalized:
        return "Qwen 3 VL 2B — Лёгкая vision-модель"
    if "qwen3.6-27b" in normalized:
        return "Qwen 3.6 27B — Универсал"
    if "gemma-4-31b" in normalized:
        return "Gemma 4 31B — Педагог"
    if "gemma-3n-e4b" in normalized:
        return "Gemma 3n E4B — Лёгкая текстовая"
    if "llama-3.1-70b" in normalized:
        return "Llama 3.1 70B — Аналитик"
    if "llama-3.1-8b" in normalized:
        return "Llama 3.1 8B — Быстрый текст"
    return model_id


def list_available_models():
    try:
        api_models = client.models.list()
        live_models = []
        for model in getattr(api_models, "data", []):
            model_id = getattr(model, "id", "")
            if not is_chat_model(model_id):
                continue
            live_models.append(
                {
                    "id": model_id,
                    "name": humanize_model_name(model_id),
                    "source": "lm_studio",
                }
            )
        if live_models:
            return live_models
    except Exception:
        logger.exception("Failed to fetch live models from LM Studio")

    return [dict(model, source="fallback") for model in MODELS]


def build_answer_export_response(answer_text, format_type, question_text=""):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    title = f"EduAI Answer - {question_text.strip()}" if question_text else "EduAI Answer"

    if format_type == "txt":
        content = f"{title}\n" + "=" * len(title) + f"\n\n{answer_text}"
        return Response(
            content,
            mimetype="text/plain",
            headers={"Content-Disposition": f"attachment; filename=eduai_answer_{timestamp}.txt"},
        )

    if format_type == "doc":
        html_content = f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>{escape(title)}</title>
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.6; padding: 24px;">
  <h1>{escape(title)}</h1>
  <pre style="white-space: pre-wrap; font-family: Arial, sans-serif;">{escape(answer_text)}</pre>
</body>
</html>"""
        return Response(
            html_content,
            mimetype="application/msword",
            headers={"Content-Disposition": f"attachment; filename=eduai_answer_{timestamp}.doc"},
        )

    html_content = f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>{escape(title)}</title>
  <style>
    body {{
      font-family: Arial, sans-serif;
      line-height: 1.6;
      padding: 32px;
      color: #111827;
    }}
    h1 {{
      margin-bottom: 20px;
    }}
    pre {{
      white-space: pre-wrap;
      font-family: Arial, sans-serif;
    }}
    @media print {{
      body {{ padding: 0; }}
    }}
  </style>
</head>
<body>
  <h1>{escape(title)}</h1>
  <pre>{escape(answer_text)}</pre>
</body>
</html>"""
    return Response(html_content, mimetype="text/html")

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
    data, error_response = get_json_payload()
    if error_response:
        return error_response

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
    return jsonify(list_available_models())

@app.route('/api/health', methods=['GET'])
def health_check():
    now = time.time()
    cache_age = now - health_cache["timestamp"]
    if health_cache["payload"] is not None and cache_age < HEALTH_CACHE_TTL_SECONDS:
        cached_payload = dict(health_cache["payload"])
        cached_payload["cached"] = True
        return jsonify(cached_payload), health_cache["status_code"]

    start = time.time()
    try:
        client.models.list()
        latency = round((time.time() - start) * 1000, 2)
        payload = {
            "status": "online",
            "latency_ms": latency,
            "timestamp": datetime.now().isoformat(),
            "cached": False,
        }
        health_cache["timestamp"] = now
        health_cache["payload"] = payload
        health_cache["status_code"] = 200
        return jsonify(payload)
    except Exception as e:
        logger.error(f"LM Studio unreachable: {e}")
        payload = {
            "status": "offline",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "cached": False,
        }
        health_cache["timestamp"] = now
        health_cache["payload"] = payload
        health_cache["status_code"] = 503
        return jsonify(payload), 503

# --- SSE Streaming Endpoint ---
@app.route('/chat/stream', methods=['POST'])
@require_auth
def chat_stream():
    try:
        data, error_response = get_json_payload()
        if error_response:
            return error_response

        user_msg = data.get('message', '').strip()
        attachments = data.get('attachments', [])
        user_content = build_user_content(user_msg, attachments)
        if not user_content:
            return jsonify({"error": "Message or image attachment is required"}), 400

        model_id = data.get('model', MODELS[0]['id'])
        style_label = data.get('style_label', '').strip()
        style_instruction = data.get('style_instruction', '').strip()
        session_user = session.get('user', '')
        session_role = session.get('role', 'student')
        session_name = session.get('name', 'Unknown user')
        system_messages = build_system_messages(session_user, session_role)
        style_system_message = build_style_system_message(style_label, style_instruction)
        if style_system_message:
            system_messages.append(style_system_message)

        logger.info(
            f"Stream request -> Model: {model_id} | User: {session_name} | Role: {session_role} | "
            f"Login: {session_user} | Style: {style_label or '-'} | Attachments: {len(attachments) if isinstance(attachments, list) else 0}"
        )
        
        def generate():
            try:
                response = client.chat.completions.create(
                    model=model_id,
                    messages=system_messages + [
                        {"role": "user", "content": user_content}
                    ],
                    temperature=0.7,
                    stream=True
                )
                sent_any_token = False
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        content = chunk.choices[0].delta.content
                        sent_any_token = True
                        yield f"data: {json.dumps({'type': 'token', 'content': content})}\n\n"

                if not sent_any_token:
                    yield f"data: {json.dumps({'type': 'error', 'message': 'LM Studio завершила запрос без текста ответа.'})}\n\n"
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
        data, error_response = get_json_payload()
        if error_response:
            return error_response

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


@app.route('/api/export-answer', methods=['POST'])
@require_auth
def export_answer():
    try:
        data, error_response = get_json_payload()
        if error_response:
            return error_response

        answer_text = data.get("answer", "").strip()
        format_type = data.get("format", "txt")
        question_text = data.get("question", "")

        if not answer_text:
            return jsonify({"error": "Answer text is required"}), 400

        if format_type not in {"txt", "doc", "pdf", "print"}:
            return jsonify({"error": "Unsupported export format"}), 400

        # PDF export uses the browser print dialog on top of server-rendered HTML.
        html_format = "pdf" if format_type in {"pdf", "print"} else format_type
        return build_answer_export_response(answer_text, html_format, question_text)

    except Exception as e:
        logger.exception("Answer export failed")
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
