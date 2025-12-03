import json
import asyncio
from ostis_manager import create_node_in_ostis, extract_data_from_ostis
from app.rag_data_manager import rag_data_manager

async def load_initial_data(file_path="initial_knowledge.json"):
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        for item in data:
            idtf = item['idtf']
            definition = item['definition']
            category = item['category']
            
            node = create_node_in_ostis(idtf, definition)
            if node:
                print(f"✅ Добавлено понятие '{idtf}' в OSTIS")
                extracted = extract_data_from_ostis(idtf, node)
                if extracted:
                    await rag_data_manager.add_knowledge_item(
                        title=idtf,
                        content=extracted["content"],
                        category=category
                    )
                    print(f"✅ Добавлено в Chroma: {idtf}")
                else:
                    print(f"❌ Не удалось извлечь данные для '{idtf}'")
            else:
                print(f"❌ Не удалось создать узел '{idtf}' в OSTIS")
    except FileNotFoundError:
        print(f"❌ Файл {file_path} не найден")
    except Exception as e:
        print(f"❌ Ошибка загрузки данных: {e}")
