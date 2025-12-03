from aiogram import F, Router
from aiogram.types import Message, CallbackQuery, ReplyKeyboardRemove
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
import logging

from app.keyboards import (
    DefinitionCallbackFactory, definitions_keyboard,
    add_concept_button, concept_button, concept_lookup_button,
    fuction_keyboard, knowledge_management_keyboard, recommend_keyboard
)
from add_defiition import add_definition_to_concept
from app.calorie_calculator import *
from app.reminder_instance import reminder_manager, get_reminder_manager
from app.user_utils import UserManager
from app.definition_handler import get_definition_command
from app.rag_system import rag_system
import app.keyboards as kb

router = Router()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Стейты ---
class Register(StatesGroup):
    name = State()
    age = State()
    phone = State()
    gender = State()
    weight = State()
    height = State()
    goal = State()
    diet = State()
    activity_level = State()
    allergies = State()

class CalorieCalculation(StatesGroup):
    age = State()
    gender = State()
    weight = State()
    height = State()
    activity_level = State()
    goal = State()

class ReminderStates(StatesGroup):
    waiting_for_times = State()

class AddConceptStates(StatesGroup):
    waiting_for_idtf = State()
    waiting_for_definition = State()

class NutritionQuestionStates(StatesGroup):
    waiting_for_nutrition_question = State()

# --- Основные команды ---
@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "🕐 Доброго времени суток!\n\n"
        "Я ваш персональный ассистент для управления здоровьем и продуктивностью.\n\n"
        "Доступные возможности:\n"
        "🔹 /register - Пройти регистрацию\n"
        "🔹 /profile - Посмотреть свой профиль\n"
        "🔹 /delete_me - Удалить аккаунт\n",
        reply_markup=kb.main
    )

@router.message(Command('help'))
async def cmd_help(message: Message):
    await message.answer("Если у вас возникли проблемы, свяжитесь с нами: walkyn9@gmail.com")

@router.message(F.text == "о системе")
async def about_system(message: Message):
    await message.answer("Позже будет добавлена информация о системе")

@router.message(F.text == "Поиск определения")
async def concept_lookup(message: Message):
    await message.answer("Выберите: ", reply_markup=kb.concept_lookup_button())

@router.message(F.text == "Функционал")
async def functionality(message: Message):
    await message.answer("Выберите функционал: ", reply_markup=kb.fuction_keyboard)

# --- Регистрация ---
@router.message(Command("register"))
async def start_registration(message: Message, state: FSMContext):
    user_id = message.from_user.id
    if await UserManager.is_registered(user_id):
        await message.answer("Вы уже зарегистрированы! Используйте /profile")
        return
    await state.set_state(Register.name)
    await message.answer("Введите ваше имя:")

@router.message(Register.name)
async def process_name(message: Message, state: FSMContext):
    if not message.text:
        await message.answer("Пожалуйста, введите текст")
        return
    await state.update_data(name=message.text)
    await state.set_state(Register.age)
    await message.answer("Введите ваш возраст:")

@router.message(Register.age)
async def process_age(message: Message, state: FSMContext):
    try:
        age = int(message.text)
        if age <= 0:
            raise ValueError
        await state.update_data(age=str(age))
        await state.set_state(Register.phone)
        await message.answer("Введите ваш телефон:", reply_markup=kb.get_number)
    except ValueError:
        await message.answer("Пожалуйста, введите корректный возраст (положительное число).")

@router.message(Register.phone, F.contact)
async def process_phone(message: Message, state: FSMContext):
    phone = message.contact.phone_number
    await state.update_data(phone=phone)
    await state.set_state(Register.gender)
    await message.answer("Введите ваш пол (M/W):", reply_markup=ReplyKeyboardRemove())

@router.message(Register.gender)
async def process_gender(message: Message, state: FSMContext):
    gender = message.text.strip().lower()
    if gender not in ['m', 'w']:
        await message.answer("Пожалуйста, введите M или W")
        return
    await state.update_data(gender=gender)
    await state.set_state(Register.weight)
    await message.answer("Введите ваш вес (кг):")

@router.message(Register.weight)
async def process_weight(message: Message, state: FSMContext):
    try:
        weight = float(message.text)
        if weight <= 0:
            raise ValueError
        await state.update_data(weight=str(weight))
        await state.set_state(Register.height)
        await message.answer("Введите ваш рост (см):")
    except ValueError:
        await message.answer("Пожалуйста, введите корректный вес (положительное число).")

@router.message(Register.height)
async def process_height(message: Message, state: FSMContext):
    try:
        height = float(message.text)
        if height <= 0:
            raise ValueError
        await state.update_data(height=str(height))
        await state.set_state(Register.goal)
        await message.answer("Укажите вашу цель (похудение, набор, поддержание):")
    except ValueError:
        await message.answer("Пожалуйста, введите корректный рост (положительное число).")

@router.message(Register.goal)
async def process_goal(message: Message, state: FSMContext):
    goal = message.text.lower()
    if goal not in ["похудение", "набор", "поддержание"]:
        await message.answer("Пожалуйста, выберите: похудение, набор или поддержание")
        return
    await state.update_data(goal=goal)
    await state.set_state(Register.diet)
    await message.answer("Укажите вашу диету (обычная, вегетарианская, веганская):")

@router.message(Register.diet)
async def process_diet(message: Message, state: FSMContext):
    diet = message.text.lower()
    if diet not in ["обычная", "вегетарианская", "веганская"]:
        await message.answer("Пожалуйста, выберите: обычная, вегетарианская или веганская")
        return
    await state.update_data(diet=diet)
    await state.set_state(Register.activity_level)
    await message.answer("Укажите уровень активности (1 - низкий, 2 - средний, 3 - высокий):")

@router.message(Register.activity_level)
async def process_activity_level(message: Message, state: FSMContext):
    try:
        activity_level = int(message.text.strip())
        if activity_level not in range(1, 6):
            raise ValueError
        await state.update_data(activity_level=activity_level)
        await message.answer("Введите ваши аллергии или непереносимости (например, 'орехи, глютен' или 'нет'):")
        await state.set_state(Register.allergies)
    except ValueError:
        await message.answer("Введите число от 1 до 5.")

@router.message(Register.allergies)
async def process_allergies(message: Message, state: FSMContext):
    allergies = message.text.strip().lower()
    await state.update_data(allergies=allergies)
    user_data = await state.get_data()
    user_id = message.from_user.id
    success = await UserManager.create_user(user_id, user_data)
    if success:
        await message.answer(f"Регистрация завершена!\nПрофиль: {user_data}", reply_markup=ReplyKeyboardRemove())
    else:
        await message.answer("Ошибка при сохранении профиля. Попробуйте снова.")
    await state.clear()

# --- Профиль ---
@router.message(Command("profile"))
async def show_profile(message: Message):
    if not await UserManager.is_registered(message.from_user.id):
        await message.answer("Вы еще не зарегистрированы. Используйте /register")
        return
    user_data = await UserManager.get_user_data(message.from_user.id)
    if not user_data:
        await message.answer("❌ Не удалось загрузить данные профиля")
        return
    await message.answer(
        f"📌 Ваш профиль:\n"
        f"Имя: {user_data.get('name', 'не указано')}\n"
        f"Возраст: {user_data.get('age', 'не указан')}\n"
        f"Телефон: {user_data.get('phone', 'не указан')}\n"
        f"Пол: {user_data.get('gender', 'не указан')}\n"
        f"Вес: {user_data.get('weight', 'не указан')} кг\n"
        f"Рост: {user_data.get('height', 'не указан')} см\n"
        f"Цель: {user_data.get('goal', 'не указана')}\n"
        f"Диета: {user_data.get('diet', 'не указана')}\n"
        f"Активность: {user_data.get('activity_level', 'не указана')}\n"
        f"Аллергии/непереносимости: {user_data.get('allergies', 'не указаны')}"
    )

# --- Удаление профиля ---
@router.message(Command("delete_me"))
async def delete_profile(message: Message):
    if not await UserManager.is_registered(message.from_user.id):
        await message.answer("Вы еще не зарегистрированы")
        return
    if await UserManager.delete_user(message.from_user.id):
        await message.answer("✅ Ваш профиль успешно удален")
    else:
        await message.answer("❌ Не удалось удалить профиль")

# --- Вопросы о питании (RAG) ---
@router.message(F.text == "💬 Спросить о питании")
async def ask_nutrition_question(message: Message, state: FSMContext):
    await message.answer(
        "🥗 Задайте вопрос о питании, продуктах или калорийности:\n"
        "Например:\n"
        "• 'Сколько калорий в банане?'\n"
        "• 'Какие продукты богаты белком?'\n"
        "• 'Что полезно есть на завтрак?'\n"
        "• 'Как считать калории?'\n"
        "• 'Какая еда полезна для сердца?'"
    )
    await state.set_state(NutritionQuestionStates.waiting_for_nutrition_question)

@router.message(NutritionQuestionStates.waiting_for_nutrition_question)
async def process_nutrition_question(message: Message, state: FSMContext):
    question = message.text.strip()
    if not question:
        await message.answer("Пожалуйста, введите вопрос о питании")
        return
    await message.answer("🔍 Ищу информацию о питании...")
    user_id = message.from_user.id
    user_data = await UserManager.get_user_data(user_id)
    try:
        result = await rag_system.ask_nutrition_question(question, user_data)
        if isinstance(result, tuple) and len(result) == 2:
            answer, sources = result
        else:
            answer, sources = result, None
        if not answer or "❌" in answer:
            response = (
                "❌ Не удалось найти информацию по вашему вопросу о питании.\n\n"
                "Попробуйте:\n"
                "• Переформулировать вопрос\n"
                "• Использовать более конкретные названия продуктов\n"
                "• Добавить информацию через '➕ Добавить знание'"
            )
        else:
            response = f"🥗 **Ответ на ваш вопрос:**\n\n{answer}"
            if sources:
                response += f"\n\n📚 *Источники:* {', '.join(sources)}"
    except Exception as e:
        logger.error(f"Ошибка при запросе о питании: {e}")
        response = "❌ Произошла ошибка при поиске информации. Попробуйте позже."
    await message.answer(response)
    await state.clear()

# --- Персональные рекомендации ---
@router.callback_query(F.data == "nutrition_advice")
async def nutrition_advice_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    user_data = await UserManager.get_user_data(user_id)
    if not user_data:
        await callback.message.answer("Сначала зарегистрируйтесь через /register")
        await callback.answer()
        return
    try:
        age = int(user_data['age'])
        gender = user_data['gender']
        weight = float(user_data['weight'])
        height = float(user_data['height'])
        activity_level = int(user_data['activity_level'])
        goal = user_data['goal']
        diet = user_data.get('diet', 'обычная')
        allergies = user_data.get('allergies', 'нет')

        bmr = calculate_bmr(age, gender, weight, height)
        calories = calculate_calories(bmr, activity_level)
        adjusted_calories = adjust_calories_for_goal(calories, goal)
        bmi, classification = calculate_bmi(weight, height)
        proteins, fats, carbs = calculate_macronutrients(adjusted_calories, gender)

        await callback.message.answer("🍎 Анализирую ваши данные и составляю рекомендации...")

        query = f"Рекомендации по питанию для {goal} веса при диете {diet}"
        result = await rag_system.ask_nutrition_question(query, user_data)
        if isinstance(result, tuple) and len(result) == 2:
            answer, sources = result
        else:
            answer, sources = result, None
        if not answer or "❌" in answer:
            answer = (
        f"📊 **Ваши показатели:**\n"
        f"Калории: {adjusted_calories:.0f} ккал/день\n"
        f"БЖУ: {proteins:.0f}г / {fats:.0f}г / {carbs:.0f}г\n"
        f"ИМТ: {bmi} ({classification})\n"
        f"Диета: {diet}\n"
        f"Аллергии: {allergies}\n"
    )

        response = (
            f"🍎 **ПЕРСОНАЛЬНЫЕ РЕКОМЕНДАЦИИ ПО ПИТАНИЮ**\n\n"
            f"{answer}"
        )

        await callback.message.answer(response)
    except Exception as e:
        logger.error(f"Ошибка генерации рекомендаций: {e}")
        await callback.message.answer("❌ Ошибка при составлении рекомендаций. Попробуйте позже.")
    await callback.answer()
