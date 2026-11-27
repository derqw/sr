"""FastAPI application for searching, saving, and analyzing local weather data."""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field

import database
from weather_service import ExternalAPIError, get_weather


BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.init_db()
    yield


app = FastAPI(
    title="Погода рядом",
    description="Поиск погоды Open-Meteo и локальное хранилище наблюдений.",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


class WeatherSnapshot(BaseModel):
    model_config = ConfigDict(extra="ignore")

    external_id: int = Field(gt=0)
    city: str = Field(min_length=1, max_length=120)
    country: str = Field(default="", max_length=120)
    admin1: str = Field(default="", max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timezone: str = Field(min_length=1, max_length=80)
    observed_at: str = Field(min_length=1, max_length=40)
    temperature_c: float = Field(ge=-100, le=80)
    feels_like_c: float = Field(ge=-100, le=80)
    humidity_pct: int = Field(ge=0, le=100)
    precipitation_mm: float = Field(ge=0)
    wind_kmh: float = Field(ge=0)
    weather_code: int = Field(ge=0)
    description: str = Field(min_length=1, max_length=100)


class NoteUpdate(BaseModel):
    note: str = Field(max_length=500)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"request": request},
    )


@app.get("/api/weather")
def search_weather(city: str = Query(min_length=1, max_length=120)):
    city = city.strip()
    if not city:
        raise HTTPException(status_code=422, detail="Введите название города.")
    try:
        result = get_weather(city)
    except ExternalAPIError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail="Город не найден.")
    return result


@app.post("/api/saved", status_code=201)
def save_weather(snapshot: WeatherSnapshot):
    if not snapshot.city.strip():
        raise HTTPException(status_code=422, detail="Название города не может быть пустым.")
    try:
        return database.save_record(snapshot.model_dump())
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Это наблюдение уже сохранено или нарушает ограничения базы данных.",
        ) from exc


@app.get("/api/saved")
def saved_weather(
    search: str | None = Query(default=None, max_length=120),
    min_temperature: float | None = Query(default=None, ge=-100, le=80),
    max_temperature: float | None = Query(default=None, ge=-100, le=80),
):
    if (
        min_temperature is not None
        and max_temperature is not None
        and min_temperature > max_temperature
    ):
        raise HTTPException(
            status_code=422,
            detail="Минимальная температура не может быть выше максимальной.",
        )
    return database.list_records(
        search=search.strip() if search else None,
        min_temperature=min_temperature,
        max_temperature=max_temperature,
    )


@app.get("/api/saved/{record_id}")
def saved_weather_by_id(record_id: int):
    record = database.get_record(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Сохранённая запись не найдена.")
    return record


@app.patch("/api/saved/{record_id}")
def edit_saved_weather(record_id: int, update: NoteUpdate):
    record = database.update_note(record_id, update.note.strip())
    if record is None:
        raise HTTPException(status_code=404, detail="Сохранённая запись не найдена.")
    return record


@app.delete("/api/saved/{record_id}", status_code=204)
def delete_saved_weather(record_id: int):
    if not database.delete_record(record_id):
        raise HTTPException(status_code=404, detail="Сохранённая запись не найдена.")
    return None


@app.get("/api/analysis")
def saved_weather_analysis():
    return database.get_analysis()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
