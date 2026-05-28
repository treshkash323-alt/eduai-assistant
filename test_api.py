from openai import OpenAI

# 1. Настройка клиента
# LM Studio эмулирует API OpenAI, поэтому используем их библиотеку
client = OpenAI(
    base_url="http://localhost:1234/v1",
    api_key="not-needed" # Ключ не важен для локалки
)

def test_connection():
    print(" Проверяю подключение к LM Studio...")
    try:
        # Пытаемся получить список моделей
        models = client.models.list()
        print("✅ Подключение успешно!")
        print("📦 Доступные модели:")
        for model in models.data:
            print(f"   - {model.id}")
        return True
    except Exception as e:
        print(f"❌ Ошибка подключения: {e}")
        print("💡 Убедись, что LM Studio запущен и модель загружена!")
        return False

def ask_question(question):
    print("\n Отправляю запрос...")
    try:
        response = client.chat.completions.create(
            # ВАЖНО: Здесь нужно указать ID модели, который вывел список выше.
            # Обычно это путь к файлу, например "qwen/qwen3.6-27b"
            model="qwen/qwen3.6-27b", 
            
            messages=[
                {"role": "system", "content": "Ты полезный ассистент для обучения школьников."},
                {"role": "user", "content": question}
            ],
            temperature=0.7
        )
        
        print("📝 Ответ модели:")
        print("-" * 30)
        print(response.choices[0].message.content)
        print("-" * 30)
        
    except Exception as e:
        print(f"❌ Ошибка генерации: {e}")

if __name__ == "__main__":
    # Если подключение есть, задаем вопрос
    if test_connection():
        ask_question("Расскажи коротко, почему небо голубое?")