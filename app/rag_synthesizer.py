from langchain_ollama.llms import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate
import logging

logger = logging.getLogger(__name__)

class NutritionAnswerSynthesizer:
    """
    Мягкий режим синтеза ответа:
    - Если есть facts -> модель формирует ответ строго на их основе (без домыслов).
    - Если facts пустые -> возвращается fallback (научно-верный краткий ответ).
    """

    def __init__(self, model_name: str = "llama3.2:latest", temperature: float = 0.0):
        # низкая температура — меньше творчества
        self.llm = OllamaLLM(model=model_name, temperature=temperature)

        # Строгий, но мягкий промпт: предпочтение фактам, fallback допустим
        self.template_with_facts = """
Ты — экспертный ассистент по питанию. У тебя есть блок FACTS ниже — это проверённые данные
(векторная БД, USDA, Spoonacular и т.п.). Ты обязан использовать ТОЛЬКО информацию из FACTS,
переформулировать её ясно и коротко на русском языке и не добавлять новых фактов.

Если FACTS содержит явный ответ — дай его (коротко, 2-6 предложений максимум).
Если FACTS частично отвечает — укажи, какие данные подтверждают ответ, и дополни аккуратной логикой,
но не придумывай неизвестных фактов.

Формат ответа:
ANSWER:
<короткий ответ на русском>

SOURCES:
<короткий список источников или пусто>

FACTS:
{facts}

QUESTION:
{question}
"""

        self.template_no_facts = """
Ты — экспертный ассистент по питанию. У тебя нет конкретных данных по вопросу (FACTS пуст).
Дай короткий, научно обоснованный ответ на русском языке (2–4 предложения), основанный на общепринятых рекомендациях.
Не придумывай конкретных рецептов и не утверждай несомненные факты. Заверши краткой рекомендацией, и предложи варианты, как пользователь может получить точные данные (например: "уточните продукт" или "добавьте данные в базу знаний").

Формат ответа:
ANSWER:
<короткий ответ на русском>

SUGGESTION:
<что сделать дальше>

QUESTION:
{question}
"""

    def synthesize(self, question: str, facts: str, fallback: str, sources: list | None = None) -> str:
        """
        Возвращает строку — аккуратный ответ. Если facts пустой — возвращает fallback (мягко).
        `sources` — опциональный список источников (строк), будет включён в поле SOURCES.
        """

        if not facts or not facts.strip():
            # Нет фактов — мягкий fallback (без вызова LLM или с ним — здесь вернём fallback прямо)
            if fallback and fallback.strip():
                # Формируем аккуратный текст на основе fallback
                return f"ANSWER:\n{fallback.strip()}\n\nSUGGESTION:\nДля более точного ответа добавьте релевантные знания в базу или уточните продукт/вопрос."
            else:
                # Если fallback не задан — даём общий совет
                return ("ANSWER:\nПо вашему вопросу нет точных данных в базе знаний. "
                        "Рекомендую уточнить запрос (например: 'Сколько калорий в 100 г банана') "
                        "или добавить релевантную информацию в базу.\n\nSUGGESTION:\nУточните продукт или добавьте данные в БД.")

        # Есть факты — формируем строгий промпт и вызываем LLM
        try:
            prompt = ChatPromptTemplate.from_template(self.template_with_facts)
            chain = prompt | self.llm

            # Преобразуем источники в короткую строку (если есть)
            sources_text = ""
            if sources:
                sources_text = "\n".join([f"- {s}" for s in sources])

            invocation = {
                "question": question,
                "facts": facts,
            }

            raw = chain.invoke(invocation)  # ожидаем строку в формате, указанном в промпте

            # Если LLM вернул что-то — постобработка: гарантируем наличие ANSWER
            if not raw or not raw.strip():
                logger.warning("Synthesizer: LLM вернул пустой ответ, используем fallback")
                return f"ANSWER:\n{fallback.strip() if fallback else 'Нет данных.'}\n\nSUGGESTION:\nУточните запрос."
            # Добавляем SOURCES в конец, если были
            if sources_text:
                return raw.strip() + f"\n\nSOURCES:\n{sources_text}"
            return raw.strip()

        except Exception as e:
            logger.exception(f"Synthesizer error: {e}")
            # На случай падения LLM даём fallback
            return f"ANSWER:\n{fallback.strip() if fallback else 'По вашему вопросу данных нет.'}\n\nSUGGESTION:\nПопробуйте уточнить запрос."
