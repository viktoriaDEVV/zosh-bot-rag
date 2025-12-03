from typing import Dict, List
from .retrievers import NutritionRetrievers
from .validators import NutritionValidators
from .utils import NutritionUtils
from .fallback import NutritionFallback
from .synthesizer import NutritionAnswerSynthesizer
import logging

logger = logging.getLogger(__name__)

class NutritionRAGEngine:

    def __init__(self):
        self.ret = NutritionRetrievers()
        self.val = NutritionValidators()
        self.utils = NutritionUtils()
        self.fallback = NutritionFallback()
        self.synth = NutritionAnswerSynthesizer()

    async def ask(self, question: str, user: Dict) -> tuple:
        """
        Возвращает (answer_text, sources_list)
        answer_text — строка с форматом из synthesizer (ANSWER:, возможно SOURCES/SUGGESTION)
        sources_list — список использованных источников (строк)
        """

        # 1) Vector search — получаем как текст и отмечаем источник
        try:
            context = await self.ret.vector_search(question)
        except Exception as e:
            logger.warning(f"Vector search error: {e}")
            context = ""

        # 2) Spoonacular
        try:
            raw_recipes = await self.ret.get_spoonacular(
                diet=user.get("diet", "обычная"),
                allergies=user.get("allergies", "нет")
            )
            recipes = self.val.validate_spoonacular(raw_recipes)
            recipes_text = self.utils.format_spoonacular(recipes) if recipes else ""
        except Exception as e:
            logger.warning(f"Spoonacular retrieval error: {e}")
            recipes_text = ""
            recipes = []

        # 3) USDA
        try:
            usda_queries = user.get("usda_base_queries", ["salmon", "apple", "oatmeal"])
            raw_usda = await self.ret.get_usda(usda_queries)
            usda = self.val.validate_usda(raw_usda)
            usda_text = self.utils.format_usda(usda) if usda else ""
        except Exception as e:
            logger.warning(f"USDA retrieval error: {e}")
            usda_text = ""
            usda = []

        # 4) Собираем факты в единый блок (только непустые)
        facts_parts: List[str] = []
        sources: List[str] = []

        if context and context.strip():
            facts_parts.append("Векторная БД:\n" + context.strip())
            sources.append("VectorDB")
        if recipes_text:
            facts_parts.append("Spoonacular (рецепты):\n" + recipes_text.strip())
            sources.append("Spoonacular")
        if usda_text:
            facts_parts.append("USDA (питательные данные):\n" + usda_text.strip())
            sources.append("USDA")

        facts = "\n\n".join(facts_parts).strip()

        # 5) Fallback (научно-верный) — всегда есть, но используется мягко
        fallback_text = self.fallback.get(question)

        # 6) Synthesize (мягкий режим внутри synthesizer)
        answer = self.synth.synthesize(question=question, facts=facts, fallback=fallback_text, sources=sources)

        return answer, sources
