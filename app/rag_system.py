import aiohttp
import os
import logging
from typing import Dict, List
from deep_translator import GoogleTranslator
from langchain_ollama.llms import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate
from app.rag_data_manager import rag_data_manager

logger = logging.getLogger(__name__)

class NutritionRAGSystem:
    def __init__(self):
        self.llm = OllamaLLM(model="llama3.2:latest")
        self.translator_en_ru = GoogleTranslator(source='en', target='ru')
        self.translator_ru_en = GoogleTranslator(source='ru', target='en')
        self.spoonacular_api_key = os.getenv("SPOONACULAR_API_KEY")

    async def ask_nutrition_question(self, question: str, user_data: Dict) -> str:
        relevant_docs = await rag_data_manager.search_knowledge(question, k=3)
        context_text = "\n\n".join([doc.page_content for doc in relevant_docs]) if relevant_docs else ""
        recipes_data = await self.get_spoonacular_recipes(user_data)
        usda_queries = self._get_usda_queries_for_user(user_data)
        usda_data = await self.get_usda_nutrition_data(usda_queries)
        fallback_text = ""
        if not context_text and recipes_data.startswith("Нет") and usda_data.startswith("Нет"):
            fallback_text = self._general_nutrition_advice(question)
        prompt = ChatPromptTemplate.from_template("""
Ты — эксперт по питанию. Используй только данные ниже, не выдумывай блюда.

### ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ:
Возраст: {age}
Пол: {gender}
Вес: {weight} кг
Рост: {height} см
Активность: {activity_level}
Цель: {goal}
Диета: {diet}
Аллергии: {allergies}

### РЕЦЕПТЫ И ПРОДУКТЫ:
{recipes_data}
{usda_data}

### РЕЛЕВАНТНЫЕ ЗНАНИЯ:
{context}

### ВОПРОС ПОЛЬЗОВАТЕЛЯ:
{question}

### ЗАПАСНОЙ ОТВЕТ:
{fallback_text}

Ответь на русском языке, используя данные выше.
""")
        answer = prompt | self.llm
        return answer.invoke({
            "age": user_data.get("age"),
            "gender": user_data.get("gender"),
            "weight": user_data.get("weight"),
            "height": user_data.get("height"),
            "activity_level": user_data.get("activity_level"),
            "goal": user_data.get("goal"),
            "diet": user_data.get("diet", "обычная"),
            "allergies": user_data.get("allergies", "нет"),
            "recipes_data": recipes_data,
            "usda_data": usda_data,
            "context": context_text,
            "question": question,
            "fallback_text": fallback_text
        })

    async def get_spoonacular_recipes(self, user_data: Dict) -> str:
        if not self.spoonacular_api_key:
            return "Нет доступа к базе рецептов"
        try:
            diet_map = {"веганская": "vegan", "вегетарианская": "vegetarian"}
            intolerance_map = {"лактоза": "dairy", "глютен": "gluten", "орехи": "nuts"}
            params = {"apiKey": self.spoonacular_api_key, "number": 5, "addRecipeInformation": True, "fillIngredients": True}
            diet = user_data.get("diet")
            allergies = user_data.get("allergies")
            if diet in diet_map:
                params["diet"] = diet_map[diet]
            if allergies in intolerance_map:
                params["intolerances"] = intolerance_map[allergies]
            async with aiohttp.ClientSession() as session:
                async with session.get("https://api.spoonacular.com/recipes/complexSearch", params=params) as resp:
                    data = await resp.json()
                    return self._parse_spoonacular_recipes(data.get("results", []))
        except Exception as e:
            logger.error(f"Spoonacular error: {e}")
            return "Ошибка получения рецептов"

    def _parse_spoonacular_recipes(self, recipes: List[Dict]) -> str:
        results = []
        for r in recipes[:3]:
            title = self._translate_to_russian(r.get("title", "Без названия"))
            ready_in = r.get("readyInMinutes", 0)
            nutrients = {n["name"]: n["amount"] for n in r.get("nutrition", {}).get("nutrients", [])}
            calories = nutrients.get("Calories", 0)
            protein = nutrients.get("Protein", 0)
            fat = nutrients.get("Fat", 0)
            carbs = nutrients.get("Carbohydrates", 0)
            ingredients = [self._translate_to_russian(i.get("name", "")) for i in r.get("extendedIngredients", [])[:5]]
            results.append(f"⏱ {ready_in} мин | 🔥 {calories} ккал | 🥚 {protein}г белка | 🥑 {fat}г жира | 🍞 {carbs}г углеводов\nИнгредиенты: {', '.join(ingredients)}")
        return "\n\n".join(results) if results else "Рецепты не найдены"

    async def get_usda_nutrition_data(self, queries: List[str]) -> str:
        results = []
        for q in queries:
            try:
                query_en = self._translate_to_english(q)
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        "https://api.nal.usda.gov/fdc/v1/foods/search",
                        params={"query": query_en, "pageSize": 2, "api_key": os.getenv("USDA_API_KEY", "DEMO_KEY")}
                    ) as resp:
                        data = await resp.json()
                        for food in data.get("foods", [])[:2]:
                            desc = self._translate_to_russian(food.get("description", "Неизвестный продукт"))
                            nutrients = {n["nutrient"]["name"]: n["amount"] for n in food.get("foodNutrients", []) if n.get("nutrient")}
                            energy = nutrients.get("Energy", 0)
                            protein = nutrients.get("Protein", 0)
                            fat = nutrients.get("Total lipid (fat)", 0)
                            carbs = nutrients.get("Carbohydrate, by difference", 0)
                            results.append(f"{desc}: {energy} ккал, Белки: {protein}г, Жиры: {fat}г, Углеводы: {carbs}г")
            except Exception as e:
                logger.warning(f"USDA error for {q}: {e}")
        return "\n".join(results) if results else "Нет данных из USDA"

    def _get_usda_queries_for_user(self, user_data: Dict) -> List[str]:
        diet = user_data.get("diet", "обычная")
        goal = user_data.get("goal", "поддержание")
        queries = ["куриная грудка", "лосось", "яйца", "овсянка", "рис", "брокколи", "яблоко"]
        if diet == "веганская":
            queries = ["тофу", "чечевица", "нут", "киноа", "миндаль", "шпинат", "банан"]
        elif diet == "вегетарианская":
            queries = ["яйца", "сыр", "греческий йогурт", "чечевица", "фасоль", "батат", "ягоды"]
        if goal == "похудение":
            queries += ["капуста", "огурец", "зелёный чай"]
        elif goal == "набор":
            queries += ["авокадо", "арахисовая паста", "цельное молоко", "паста"]
        return queries

    def _translate_to_russian(self, text: str) -> str:
        try:
            return self.translator_en_ru.translate(text) if text else text
        except:
            return text

    def _translate_to_english(self, text: str) -> str:
        try:
            return self.translator_ru_en.translate(text) if text else text
        except:
            return text

    def _general_nutrition_advice(self, question: str) -> str:
        q = question.lower()
        if "калорий" in q:
            return "Калории можно считать, используя таблицы пищевой ценности продуктов или приложения."
        elif "белком" in q:
            return "Продукты, богатые белком: мясо, рыба, яйца, бобовые и орехи."
        elif "завтрак" in q:
            return "Полезный завтрак содержит белки, сложные углеводы и овощи или фрукты."
        elif "сердце" in q:
            return "Для сердца полезны продукты с омега-3, клетчаткой, антиоксидантами, овощи, фрукты, рыба и орехи."
        else:
            return "Сбалансированное питание: белки, жиры, углеводы, овощи и фрукты."

rag_system = NutritionRAGSystem()
