import copy
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
SAMPLE_PATH = Path("Образец для ПЗ EduAI Assistant от_DzenNeuro_ДЗ-5_PZ_WebApp_2026-05-27.docx")
OUTPUT_PATH = Path("EduAI Assistant — Пояснительная записка.docx")
BACKUP_PATH = Path("EduAI Assistant — Пояснительная записка (старый вариант).docx")


TITLE_LINES = [
    "Университет искусственного интеллекта",
    "Курс VibeCoder • Урок 5 (резервный вариант)",
    "ПОЯСНИТЕЛЬНАЯ ЗАПИСКА",
    "к проекту",
    "EduAI Assistant",
    "Локальный AI-помощник для образования",
    "Автор: Игорь Кашинцев",
    "Дата: 28 мая 2026",
    "github.com/treshkash323-alt/EduAI-Assistant",
]

TECH_STACK_ROWS = [
    ("Слой", "Технологии"),
    ("Фронтенд", "HTML5 + CSS3 + JavaScript (Vanilla)"),
    ("Стилизация", "Tailwind CSS v4 + кастомные стили (Gold Theme)"),
    ("Бэкенд", "Flask 3.x + Python 3.14"),
    ("AI-интеграция", "OpenAI SDK + LM Studio API (localhost:1234)"),
    ("AI-модели", "Динамический список моделей LM Studio: Qwen VL, Llama 3.1, Gemma, Qwen 3.6 и др."),
    ("Работа с файлами", "TXT/MD/RTF/DOCX/PDF + vision OCR fallback для сканированных PDF"),
    ("Локальный сервер", "LM Studio 0.4.14 (GGUF модели)"),
    ("Локальные зависимости", "vendor_runtime: pypdf, PyMuPDF"),
    ("Репозиторий", "GitHub: treshkash323-alt/EduAI-Assistant"),
]

FUNCTION_ROWS = [
    ("Роль", "Описание"),
    ("Администратор", "Полный доступ к системе, выбор локальной модели, проверка LM Studio, просмотр статуса и служебных событий."),
    ("Учитель", "Генерация объяснений, тестов и учебных материалов, проверка формулировок и подготовка ответов для учеников."),
    ("Родитель", "Безопасное объяснение тем ребёнку, контроль тона ответа и работа с материалами без отправки данных в облако."),
    ("Малыш и дошкольник", "Максимально простые формулировки, мягкий тон, короткие ответы и адаптация под ранний возраст."),
    ("Ученик 1-4 класс", "Объяснения простыми словами, локализация технических ошибок, поддержка картинок и файлов."),
    ("Ученик 5-7 / 8-11", "Более содержательные ответы, работа с кодом, файлами, стилями объяснения и сложными темами."),
]

SECTIONS = [
    (
        "1. Описание проекта",
        [
            "EduAI Assistant — локальное веб-приложение для обучения с помощью AI-моделей, работающих через LM Studio. Проект сделан как практический резервный вариант учебной работы с упором на автономность, приватность и возможность использовать разные локальные модели без облачных API.",
            "Главная идея проекта — дать школьнику, родителю и учителю единое пространство, где можно получить объяснение темы, переформулировать ответ под нужный возраст, разобрать изображение, приложить документ и сохранить всё это в полностью локальном контуре.",
            "На текущем этапе реализован рабочий чат с ролями, динамическим выбором моделей, альтернативными стилями объяснения, поддержкой файлов и защитой от типовых сбоев локальных моделей. Архитектура оставляет место для последующего перехода к полноценному RAG-модулю.",
        ],
    ),
    (
        "2. Технический стек",
        [],
    ),
    (
        "3. Функциональность",
        [
            "Приложение реализует ролевую систему и адаптацию поведения AI под несколько групп пользователей:",
            "Технические особенности реализации:",
            "SSE-стриминг ответов — пользователь видит генерацию текста по мере появления токенов и может остановить её кнопкой «Стоп» или клавишей Esc.",
            "Альтернативные стили ответа — готовые кнопки «сердито», «весело», «мультгерой», «профессор», «философ», «оптимист», «пессимист», «разгильдяй», «вундеркинд» формируют новый ответ без ручной правки промпта.",
            "Динамический список моделей — интерфейс получает реальные модели из LM Studio API и не зависит от статического списка в коде.",
            "Вложения — изображения, TXT, MD, RTF, DOCX и PDF можно прикреплять кнопкой, вставкой из буфера и drag-and-drop.",
            "Vision-сценарии — для изображений и сканов пользователь получает подсказку о подходящей vision-модели и может переключиться на неё одной кнопкой.",
            "Локальный разбор файлов — текстовые документы читаются на стороне Python и попадают в контекст запроса, а сканированные PDF используют OCR fallback через vision-модель.",
            "Защита от сбоев — реализованы стоп-кнопка, детектор циклических повторов, сценарий восстановления после автоостановки и понятные русские сообщения вместо технических англоязычных ошибок.",
            "Полностью локальная работа — данные остаются на компьютере пользователя, что особенно важно для образовательного контента и требований приватности.",
        ],
    ),
    (
        "4. Архитектура",
        [
            "Приложение построено по классической схеме клиент-сервер:",
            "1. Frontend (статика): HTML/CSS/JS отдаются Flask напрямую. Интерфейс реализует чат, панель статуса, выбор роли, стили ответа, переключение моделей, drag-and-drop вложений, экспорт и локальное хранение части пользовательских настроек в LocalStorage.",
            "2. Backend (Flask): app.py работает на порту 5000 и обслуживает маршруты авторизации, проверки состояния, списка моделей, стриминга чата и экспорта. На сервере также происходит подготовка вложений, извлечение текста из документов и преобразование сканированных PDF в изображения для vision-режима.",
            "3. AI Layer (LM Studio): локальный OpenAI-совместимый API работает на порту 1234. Flask получает список активных моделей, отправляет chat completion запросы и проксирует поток ответа обратно в интерфейс.",
            "4. Local parsing layer: библиотека pypdf извлекает текст из PDF, PyMuPDF рендерит страницы сканов, а встроенный Python-код разбирает DOCX/RTF/TXT/MD без необходимости отдельного офисного ПО.",
            "Схема работы: Пользователь → Flask (5000) → LM Studio (1234) → локальная модель → SSE Stream → интерфейс пользователя.",
        ],
    ),
    (
        "5. Реализованные улучшения в ходе работы",
        [
            "В процессе разработки проект был дополнен рядом практических улучшений:",
            "Интеграция с LM Studio 0.4.14 — приложение теперь получает актуальный список моделей напрямую из API и позволяет быстро проверять разные локальные LLM и vision-модели.",
            "Усиление ролевых промптов — для каждого типа пользователя пересобраны системные инструкции, чтобы локальные модели заметнее меняли тон, сложность и подачу.",
            "Переформулирование по стилям — добавлен отдельный слой стилевых инструкций для повторного ответа без ручного переписывания исходного запроса.",
            "Работа с файлами — реализована отправка изображений, drag-and-drop, вставка из буфера, локальный разбор TXT/MD/RTF/DOCX/PDF и OCR fallback для сканов.",
            "Улучшение UX генерации — добавлены стоп-кнопка, предупреждения о тяжёлых моделях, защита от зацикливания и recovery-сценарий без потери полезной части ответа.",
            "Локализация ошибок — технические сообщения LM Studio переводятся в понятный русский, а для младших школьников формулируются максимально мягко и просто.",
            "Фирменный дизайн Golden Wings — сохранён тёмный стиль с золотыми акцентами, панелью статуса, историей событий и правой колонкой быстрых действий.",
        ],
    ),
    (
        "6. Планы развития (TODO)",
        [
            "6.1. Полноценный RAG-модуль.",
            "Следующий крупный этап — перейти от локального прикладывания документов в контекст к устойчивой базе знаний с индексом, цитированием источников, сохранением материалов и выборочным поиском по ним.",
            "6.2. Отдельный OCR-слой.",
            "Сейчас сканированные PDF обрабатываются через vision-модели. В дальнейшем планируется добавить отдельный OCR-процесс, чтобы уменьшить зависимость от конкретной мультимодальной модели и повысить качество распознавания.",
            "6.3. Развитие аналитики.",
            "Правую панель можно расширить до полноценного блока метрик: история запросов, качество ответов по моделям, частота автоостановок, типы загруженных материалов и рекомендации по выбору режима.",
            "6.4. Учебные сценарии и библиотека.",
            "В будущих версиях стоит добавить библиотеку материалов, шаблоны занятий, историю ученика, наборы быстрых сценариев для учителя и более явную навигацию по темам.",
            "6.5. Геймификация и прогресс.",
            "Для младших возрастов логично развивать систему достижений, мягких наград, дневников прогресса и наглядных индикаторов освоения тем.",
            "6.6. Расширение локальной платформы.",
            "После стабилизации базового чата проект можно развивать в сторону полноценного локального образовательного рабочего места с поддержкой кода, документов, базы знаний и специализированных режимов для разных ролей.",
        ],
    ),
    (
        "7. Итог",
        [
            "Проект EduAI Assistant доведён до состояния рабочего локального прототипа, в котором уже сочетаются роли, потоковый чат, живой выбор моделей, стили ответов и прикладывание учебных материалов без выхода в облако.",
            "Ключевое преимущество текущей версии — практичность: приложение уже умеет объяснять материал по возрасту, работать с изображениями и документами, останавливать неудачную генерацию и помогать тестировать разные локальные модели в одном интерфейсе.",
            "Таким образом, проект вышел за рамки демонстрационного задания и превратился в основу для дальнейшей локальной образовательной платформы, где приватность, доступность и адаптация под ученика являются центральными требованиями.",
            "Ссылка на репозиторий: https://github.com/treshkash323-alt/EduAI-Assistant.",
            "Скриншоты работы приложения: [Прилагаются отдельные файлы].",
        ],
    ),
]


def p_text(para: ET.Element) -> str:
    return "".join(t.text or "" for t in para.findall(".//w:t", NS)).strip()


def clone_template_with_text(template: ET.Element, text: str) -> ET.Element:
    para = copy.deepcopy(template)
    ppr = para.find("w:pPr", NS)
    rpr_template = para.find("w:r/w:rPr", NS)
    for child in list(para):
        if child.tag != f"{W_NS}pPr":
            para.remove(child)
    if text:
        run = ET.SubElement(para, f"{W_NS}r")
        if rpr_template is not None:
            run.append(copy.deepcopy(rpr_template))
        t = ET.SubElement(run, f"{W_NS}t")
        if text.startswith(" ") or text.endswith(" "):
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        t.text = text
    elif ppr is None:
        ET.SubElement(para, f"{W_NS}r")
    return para


def fill_cell(cell: ET.Element, text: str) -> None:
    paragraphs = cell.findall("w:p", NS)
    template_para = paragraphs[0] if paragraphs else ET.Element(f"{W_NS}p")
    tc_pr = cell.find("w:tcPr", NS)
    for child in list(cell):
        if child.tag != f"{W_NS}tcPr":
            cell.remove(child)
    cell.append(clone_template_with_text(template_para, text))


def build_table(template_tbl: ET.Element, rows: list[tuple[str, str]]) -> ET.Element:
    table = copy.deepcopy(template_tbl)
    row_templates = table.findall("w:tr", NS)
    header_template = row_templates[0]
    data_template = row_templates[1] if len(row_templates) > 1 else row_templates[0]
    for row in list(table.findall("w:tr", NS)):
        table.remove(row)

    for idx, row_data in enumerate(rows):
        row_tpl = header_template if idx == 0 else data_template
        row = copy.deepcopy(row_tpl)
        cells = row.findall("w:tc", NS)
        for cell, value in zip(cells, row_data):
            fill_cell(cell, value)
        table.append(row)
    return table


def replace_body(sample_root: ET.Element) -> ET.Element:
    body = sample_root.find("w:body", NS)
    sect_pr = copy.deepcopy(body.find("w:sectPr", NS))

    paras = [child for child in body if child.tag == f"{W_NS}p"]
    tables = [child for child in body if child.tag == f"{W_NS}tbl"]

    blank_tpl = next(p for p in paras if not p_text(p))
    uni_tpl = next(p for p in paras if p_text(p) == "Университет искусственного интеллекта")
    course_tpl = next(p for p in paras if p_text(p) == "Курс VibeCoder • Урок 5")
    note_tpl = next(p for p in paras if p_text(p) == "ПОЯСНИТЕЛЬНАЯ ЗАПИСКА")
    project_tpl = next(p for p in paras if p_text(p) == "к проекту")
    name_tpl = next(p for p in paras if p_text(p) == "Dzen Neuro Editor")
    subtitle_tpl = next(p for p in paras if p_text(p) == "Нейропомощник редактора Дзен-канала")
    author_tpl = next(p for p in paras if p_text(p).startswith("Автор:"))
    date_tpl = next(p for p in paras if p_text(p).startswith("Дата:"))
    repo_tpl = next(p for p in paras if p_text(p).startswith("github.com/"))
    heading_tpl = next(p for p in paras if p.find("w:pPr/w:pStyle", NS) is not None and p.find("w:pPr/w:pStyle", NS).get(f"{W_NS}val") == "Heading1")
    body_tpl = next(p for p in paras if p_text(p).startswith("Dzen Neuro Editor — веб-приложение"))

    while list(body):
        body.remove(list(body)[0])

    body.extend([
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(uni_tpl, TITLE_LINES[0]),
        clone_template_with_text(course_tpl, TITLE_LINES[1]),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(note_tpl, TITLE_LINES[2]),
        clone_template_with_text(project_tpl, TITLE_LINES[3]),
        clone_template_with_text(name_tpl, TITLE_LINES[4]),
        clone_template_with_text(subtitle_tpl, TITLE_LINES[5]),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(author_tpl, TITLE_LINES[6]),
        clone_template_with_text(date_tpl, TITLE_LINES[7]),
        clone_template_with_text(repo_tpl, TITLE_LINES[8]),
        clone_template_with_text(blank_tpl, ""),
        clone_template_with_text(blank_tpl, ""),
    ])

    for title, paragraphs in SECTIONS:
        body.append(clone_template_with_text(heading_tpl, title))
        if title == "2. Технический стек":
            body.append(build_table(tables[0], TECH_STACK_ROWS))
            body.append(clone_template_with_text(blank_tpl, ""))
            continue

        if title == "3. Функциональность":
            body.append(clone_template_with_text(body_tpl, paragraphs[0]))
            body.append(clone_template_with_text(blank_tpl, ""))
            body.append(build_table(tables[1], FUNCTION_ROWS))
            body.append(clone_template_with_text(blank_tpl, ""))
            for paragraph in paragraphs[1:]:
                body.append(clone_template_with_text(body_tpl, paragraph))
                body.append(clone_template_with_text(blank_tpl, ""))
            continue

        for paragraph in paragraphs:
            body.append(clone_template_with_text(body_tpl, paragraph))
            body.append(clone_template_with_text(blank_tpl, ""))

    body.append(sect_pr)
    return sample_root


def update_header_footer(zf: zipfile.ZipFile, out_zip: zipfile.ZipFile) -> None:
    header_xml = zf.read("word/header1.xml").decode("utf-8")
    header_xml = header_xml.replace(
        "Dzen Neuro Editor — Пояснительная записка",
        "EduAI Assistant — Пояснительная записка",
    )
    footer_xml = zf.read("word/footer1.xml").decode("utf-8")
    footer_xml = footer_xml.replace(
        " | VibeCoder Course, урок 5 | Игорь Кашинцев | 27 мая 2026",
        " | VibeCoder Course, урок 5 (резервный вариант) | Игорь Кашинцев | 28 мая 2026",
    )
    out_zip.writestr("word/header1.xml", header_xml)
    out_zip.writestr("word/footer1.xml", footer_xml)


def main() -> int:
    if OUTPUT_PATH.exists() and not BACKUP_PATH.exists():
        BACKUP_PATH.write_bytes(OUTPUT_PATH.read_bytes())

    with zipfile.ZipFile(SAMPLE_PATH, "r") as sample_zip:
        sample_root = ET.fromstring(sample_zip.read("word/document.xml"))
        rebuilt_root = replace_body(sample_root)
        document_xml = ET.tostring(rebuilt_root, encoding="utf-8", xml_declaration=True)

        with zipfile.ZipFile(OUTPUT_PATH, "w", compression=zipfile.ZIP_DEFLATED) as out_zip:
            for item in sample_zip.infolist():
                if item.filename in {"word/document.xml", "word/header1.xml", "word/footer1.xml"}:
                    continue
                out_zip.writestr(item, sample_zip.read(item.filename))
            out_zip.writestr("word/document.xml", document_xml)
            update_header_footer(sample_zip, out_zip)

    print(f"Rebuilt: {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
