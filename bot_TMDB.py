import asyncio
import requests
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
import re

TOKEN = "8677215207:AAF3_hZ3VrWgxh0qnOzhDvtviSGSeKKwIyA"
TMDB_API_KEY = "22c0bc8b73630b6a4c3bac993304b2cd"

bot = Bot(token=TOKEN)
dp = Dispatcher()

bot = Bot(token=TOKEN)
dp = Dispatcher()


user_movies ={} #


def normalize_text(text):
    replacements = {
        "a": "а",
        "b": "в",
        "c": "с",
        "e": "е",
        "k": "к",
        "m": "м",
        "h": "н",
        "o": "о",
        "p": "р",
        "r": "р",
        "t": "т",
        "x": "х",
        "y": "у"
    }

    result = ""

    for char in text:
        lower = char.lower()

        if lower in replacements:
            new_char = replacements[lower]

            if char.isupper():
                new_char = new_char.upper()

            result += new_char
        else:
            result += char

    return result


# 🔥 1. ИИ угадывает фильм
def ask_ai(user_text):
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": "mistral",
            "prompt": f"""
Угадай фильм по описанию.

Правила:
- Только реальные фильмы
- Дай РОВНО 2 варианта
- Каждый вариант с новой строки
- Только название
- Без объяснений
- Без года
- Без скобок
- Без кавычек
- На русском языке
- Без нумерации

Пример ответа:
Матрица
Терминатор

Описание: {user_text}
""",
            "stream": False
        }
    )

    text = response.json()["response"].strip()

    # убираем [] и кавычки
    text = text.replace("[", "").replace("]", "").replace("'", "").replace('"', "")

    lines = text.replace(",", "\n").split("\n")

    cleaned = []

    for line in lines:

        # убираем скобки
        line = re.sub(r"\(.*?\)", "", line)

        # убираем цифры и точки
        line = re.sub(r"^\d+[\.\-\)]\s*", "", line)

        # убираем тире и маркеры
        line = re.sub(r"^[\-\•\*]\s*", "", line)

        # убираем кавычки
        line = line.replace('"', "").replace("'", "")

        # убираем лишние пробелы
        line = line.strip()

        # исправляем английские буквы
        line = normalize_text(line)

        if line:
            cleaned.append(line)

    answers = cleaned[:2]

    return answers

# 🔥 2. Ищем фильм в TMDB
def get_movie(title):
    url = "https://api.themoviedb.org/3/search/movie"
    params = {
        "api_key": TMDB_API_KEY,
        "query": title,
        "language": "ru-RU"
    }

    response = requests.get(url, params=params)
    data = response.json()

    if data["results"]:
        movie = data["results"][0]
        return {
            "title": movie["title"],
            "year": movie["release_date"][:4] if movie["release_date"] else "—",
            "rating": movie["vote_average"],
            "overview": movie["overview"],
            "poster": movie["poster_path"]
        }
    return None



def get_actor_movies(actor_name):

    # ищем актёра
    person_url = "https://api.themoviedb.org/3/search/person"

    params = {
        "api_key": TMDB_API_KEY,
        "query": actor_name,
        "language": "ru-RU"
    }

    response = requests.get(person_url, params=params)
    data = response.json()

    if not data["results"]:
        return None

    actor = data["results"][0]

    movies = actor.get("known_for", [])

    result = []

    for movie in movies:

        title = movie.get("title")

        if title:
            result.append(title)

    return result

# 🚀 /start
@dp.message(Command("start"))
async def start_handler(message: types.Message):

    photo = FSInputFile("start2.jpg")

    text = """
🍿 Добро пожаловать в MovieClips

🎬 Опиши фильм:
• сюжет
• персонажей
• сцену
• концовку

А я напомню название 😏
"""

    await message.answer_photo(
        photo=photo,
        caption=text
    )

@dp.message(Command("film"))
async def start_handler(message: types.Message):
    await message.answer("🎬 Напиши описание фильма")

@dp.message(Command("actor"))
async def start_handler(message: types.Message):
    await message.answer("🎬 Напиши строго \"Фильмы с...\" + имя актера⭐")


# 🎯 Основная логика
@dp.message()
async def handle_message(message: types.Message):
    user_text = message.text

    # поиск фильмов по актёру
    if user_text.lower().startswith("фильмы с"):

        actor_name = user_text[9:].strip()

        movies = get_actor_movies(actor_name)

        if movies:

            text = f"🎭 Фильмы с {actor_name}:\n\n"

            for movie in movies[:10]:
                text += f"• {movie}\n"

            await message.answer(text)

        else:
            await message.answer("😢 Актёр не найден")

        return

    await message.answer("🔍 Думаю...")

    # 1. ИИ угадывает
    ai_answer = ask_ai(user_text)

    user_movies[message.from_user.id] = ai_answer #

    movie = None

    for title in ai_answer:
        print("ИЩУ:", title)
        movie = get_movie(title)
        if movie:
            break

    if not movie:
        await message.answer(f"🤔 Похоже на: {', '.join(ai_answer)}")
        return
    
    print("AI ANSWERS:", ai_answer)

    # 2. TMDB ищет

    if movie:
        poster_url = None

        if movie["poster"]:
            poster_url = "https://image.tmdb.org/t/p/w500" + movie["poster"]

        text = f"""
    🎬 {movie['title']} ({movie['year']})
    ⭐ Рейтинг: {movie['rating']}

    📝 {movie['overview']}
    """
        keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="❌ Не тот", callback_data="wrong_movie"),
     InlineKeyboardButton(text="➡️ Следующий", callback_data="next_movie")] #
])

        if poster_url:
            await message.answer_photo(poster_url, caption=text, reply_markup=keyboard)
        else:
            await message.answer(text, reply_markup=keyboard)

    else:
        await message.answer(f"🤔 Похоже на: {ai_answer}")


@dp.callback_query(lambda c: c.data == "wrong_movie")
async def wrong_movie_handler(callback: types.CallbackQuery):
    await callback.answer()  # убирает "часики"

    await callback.message.answer(
        "😅 Попробуй ещё раз описать фильм более точно"
    )

@dp.callback_query(lambda c: c.data == "next_movie")
async def next_movie_handler(callback: types.CallbackQuery):

    user_id = callback.from_user.id

    if user_id not in user_movies:
        await callback.answer("Нет других вариантов")
        return

    movies = user_movies[user_id]

    if len(movies) < 2:
        await callback.answer("Других вариантов нет")
        return

    second_title = movies[1]

    movie = get_movie(second_title)

    if not movie:
        await callback.answer("Фильм не найден")
        return

    poster_url = None

    if movie["poster"]:
        poster_url = (
            "https://image.tmdb.org/t/p/w500"
            + movie["poster"]
        )

    text = f"""
🎬 {movie['title']} ({movie['year']})
⭐ Рейтинг: {movie['rating']}

📝 {movie['overview']}
"""

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="❌ Не тот",
                    callback_data="wrong_movie"
                )
            ]
        ]
    )

    if poster_url:
        await callback.message.answer_photo(
            poster_url,
            caption=text,
            reply_markup=keyboard
        )
    else:
        await callback.message.answer(
            text,
            reply_markup=keyboard
        )

    await callback.answer()

# ▶️ запуск
async def main():
    print("Бот запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())