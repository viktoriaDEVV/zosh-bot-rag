import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

import json
import os
from typing import Dict, Optional

class UserManager:
    @staticmethod
    async def create_user(user_id: int, user_data: Dict[str, str]) -> bool:
        try:
            logger.info(f"Создание пользователя с ID: {user_id} (временное локальное сохранение)")
            logger.debug(f"Входящие данные: {user_data}")
            
            # Путь к файлу пользователя
            user_file = f"user_{user_id}.json"
            with open(user_file, "w") as f:
                json.dump(user_data, f, ensure_ascii=False, indent=4)
            logger.info(f"Данные пользователя {user_id} сохранены в {user_file}")
            return True
        except Exception as e:
            logger.error(f"Ошибка сохранения данных пользователя {user_id}: {e}", exc_info=True)
            return False

    @staticmethod
    async def get_user_data(user_id: int) -> Optional[Dict[str, str]]:
        try:
            user_file = f"user_{user_id}.json"
            if os.path.exists(user_file):
                with open(user_file, "r") as f:
                    data = json.load(f)
                logger.info(f"Данные пользователя {user_id} загружены из {user_file}")
                return data
            logger.warning(f"Файл данных для пользователя {user_id} не найден")
            return None
        except Exception as e:
            logger.error(f"Ошибка загрузки данных пользователя {user_id}: {e}", exc_info=True)
            return None

    @staticmethod
    async def delete_user(user_id: int) -> bool:
        try:
            user_file = f"user_{user_id}.json"
            if os.path.exists(user_file):
                os.remove(user_file)
                logger.info(f"Данные пользователя {user_id} удалены")
                return True
            logger.warning(f"Файл пользователя {user_id} не найден для удаления")
            return False
        except Exception as e:
            logger.error(f"Ошибка удаления данных пользователя {user_id}: {e}", exc_info=True)
            return False
        
    @staticmethod
    async def is_registered(user_id: int) -> bool:
        try:
            user_file = f"user_{user_id}.json"
            return os.path.exists(user_file)
        except Exception as e:
            logger.error(f"Ошибка проверки регистрации пользователя {user_id}: {e}", exc_info=True)
            return False