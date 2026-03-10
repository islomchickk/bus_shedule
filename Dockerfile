FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Копируем файл зависимостей и устанавливаем
COPY requirements.txt .
RUN uv pip install --system -r requirements.txt

# Копируем код
COPY bus_schedule/ ./bus_schedule/

WORKDIR /app/bus_schedule

CMD ["python", "bot.py"]
