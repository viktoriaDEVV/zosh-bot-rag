from sc_client.constants import sc_types
from sc_client.client import delete_elements
from sc_kpm import ScKeynodes
from app.rag_data_manager import rag_data_manager
import json
import asyncio
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def clean():
    with open("initial_knowledge.json", 'r', encoding='utf-8') as f:
        data = json.load(f)
    for item in data:
        node_idtf = item["idtf"]
        node = ScKeynodes.resolve(node_idtf, sc_types.NODE_CONST_CLASS)
        if node and node.is_valid():
            delete_elements(node)
            logger.info(f"Удалён узел {node_idtf} со всеми связями")
        else:
            logger.info(f"Узел {node_idtf} не найден, пропускаем")
    await rag_data_manager.clear_collection()
    logger.info("✅ Полная очистка завершена")

if __name__ == "__main__":
    asyncio.run(clean())