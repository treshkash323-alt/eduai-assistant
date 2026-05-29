from openai import OpenAI

# 1. Настройка клиента
# LM Studio эмулирует API OpenAI, поэтому используем их библиотеку
client = OpenAI(
    base_url="http://localhost:1234/v1",
    api_key="not-needed" # Ключ не важен для локалки
)


def safe_print(message):
    try:
        print(message)
    except UnicodeEncodeError:
        print(message.encode("cp1251", errors="replace").decode("cp1251"))

def test_connection():
    safe_print("Проверяю подключение к LM Studio...")
    try:
        # Пытаемся получить список моделей
        models = client.models.list()
        safe_print("[OK] Подключение успешно!")
        safe_print("Доступные модели:")
        for model in models.data:
            safe_print(f"   - {model.id}")
        return True
    except Exception as e:
        safe_print(f"[ERROR] Ошибка подключения: {e}")
        safe_print("Убедись, что LM Studio запущен и модель загружена.")
        return False

def ask_question(question):
    safe_print("\nОтправляю запрос...")
    try:
        models = client.models.list()
        model_id = next((model.id for model in models.data if "embed" not in model.id.lower()), None)
        if not model_id:
            safe_print("[ERROR] Не нашёл текстовую или vision-модель для теста.")
            return

        response = client.chat.completions.create(
            model=model_id,
            
            messages=[
                {"role": "system", "content": "Ты полезный ассистент для обучения школьников."},
                {"role": "user", "content": question}
            ],
            temperature=0.7
        )
        
        safe_print("Ответ модели:")
        safe_print(f"Модель: {model_id}")
        safe_print("-" * 30)
        safe_print(response.choices[0].message.content)
        safe_print("-" * 30)
        
    except Exception as e:
        safe_print(f"[ERROR] Ошибка генерации: {e}")

if __name__ == "__main__":
    # Если подключение есть, задаем вопрос
    if test_connection():
        ask_question("Расскажи коротко, почему небо голубое?")
