const statusMessage = document.querySelector("#status-message");
const weatherSection = document.querySelector("#weather-section");
let currentWeather = null;

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function showMessage(message, success = false) {
  statusMessage.textContent = message;
  statusMessage.classList.toggle("success", success);
  statusMessage.hidden = false;
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (response.status === 204) return null;
  const payload = await response.json();
  if (!response.ok) {
    const detail = payload.detail;
    throw new Error(typeof detail === "string" ? detail : "Не удалось выполнить запрос.");
  }
  return payload;
}

function iconFor(code, isDay = true) {
  if (code === 0 || code === 1) return isDay ? "☀️" : "🌙";
  if ([2, 3, 45, 48].includes(code)) return "☁️";
  if ([71, 73, 75, 77, 85, 86].includes(code)) return "❄️";
  if ([95, 96, 99].includes(code)) return "⛈️";
  return "🌧️";
}

function renderWeather(weather) {
  currentWeather = weather;
  weatherSection.hidden = false;
  document.querySelector("#weather-title").textContent =
    [weather.city, weather.admin1, weather.country].filter(Boolean).join(", ");

  const current = document.querySelector("#current-weather");
  current.replaceChildren();
  const temperature = node("div", "current-temperature");
  temperature.append(
    node("span", "weather-icon", iconFor(weather.weather_code, weather.is_day)),
  );
  const temperatureText = node("div");
  temperatureText.append(
    node("div", "temperature-value", `${Math.round(weather.temperature_c)}°`),
    node("div", "weather-description", weather.description),
  );
  temperature.append(temperatureText);
  const metrics = node("div", "weather-metrics");
  [
    ["Ощущается", `${Math.round(weather.feels_like_c)}°`],
    ["Влажность", `${weather.humidity_pct}%`],
    ["Ветер", `${weather.wind_kmh} км/ч`],
    ["Осадки", `${weather.precipitation_mm} мм`],
  ].forEach(([label, value]) => {
    const metric = node("div", "metric");
    metric.append(node("span", "metric-label", label), node("span", "metric-value", value));
    metrics.append(metric);
  });
  current.append(temperature, metrics);

  const forecast = document.querySelector("#forecast-list");
  forecast.replaceChildren();
  weather.forecast.forEach((day, index) => {
    const date = new Date(`${day.date}T12:00:00`);
    const label = index === 0
      ? "Сегодня"
      : new Intl.DateTimeFormat("ru-RU", { weekday: "short", day: "numeric" }).format(date);
    const card = node("div", "forecast-card");
    card.append(
      node("div", "forecast-day", label),
      node("div", "forecast-icon", iconFor(day.weather_code)),
    );
    const range = node("div", "forecast-range");
    range.append(
      node("span", "", `${Math.round(day.temperature_max_c)}°`),
      node("span", "forecast-low", `${Math.round(day.temperature_min_c)}°`),
    );
    card.append(range);
    forecast.append(card);
  });
}

document.querySelector("#search-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const city = document.querySelector("#city-input").value.trim();
  if (!city) {
    showMessage("Введите название города.");
    return;
  }
  const button = event.currentTarget.querySelector("button");
  button.disabled = true;
  button.textContent = "Ищем…";
  statusMessage.hidden = true;
  try {
    renderWeather(await request(`/api/weather?city=${encodeURIComponent(city)}`));
  } catch (error) {
    showMessage(error.message);
  } finally {
    button.disabled = false;
    button.innerHTML = 'Найти погоду <span aria-hidden="true">→</span>';
  }
});

document.querySelector("#save-weather").addEventListener("click", async () => {
  if (!currentWeather) return;
  try {
    await request("/api/saved", {
      method: "POST",
      body: JSON.stringify(currentWeather),
    });
    showMessage("Наблюдение сохранено.", true);
    await refreshSaved();
  } catch (error) {
    showMessage(error.message);
  }
});

async function refreshSaved() {
  const params = new URLSearchParams();
  const search = document.querySelector("#filter-search").value.trim();
  const minimum = document.querySelector("#min-temperature").value;
  const maximum = document.querySelector("#max-temperature").value;
  if (search) params.set("search", search);
  if (minimum !== "") params.set("min_temperature", minimum);
  if (maximum !== "") params.set("max_temperature", maximum);
  const records = await request(`/api/saved?${params}`);
  const list = document.querySelector("#saved-list");
  list.replaceChildren();
  document.querySelector("#record-count").textContent =
    `${records.length} ${records.length === 1 ? "запись" : "записей"}`;
  document.querySelector("#empty-saved").hidden = records.length > 0;
  document.querySelector("#empty-filter").hidden = true;
  if (records.length === 0 && (search || minimum !== "" || maximum !== "")) {
    document.querySelector("#empty-saved").hidden = true;
    document.querySelector("#empty-filter").hidden = false;
  }

  records.forEach((record) => {
    const card = node("article", "saved-card");
    const location = node("div");
    location.append(
      node("div", "saved-location", [record.city, record.country].filter(Boolean).join(", ")),
      node("div", "saved-subtitle", `${record.latitude.toFixed(2)}, ${record.longitude.toFixed(2)}`),
    );
    const temperature = node("div");
    temperature.append(
      node("div", "saved-temperature", `${Math.round(record.temperature_c)}°C`),
      node("div", "saved-description", record.description),
    );
    const details = node("div", "saved-note");
    details.append(
      node("div", "", `Ощущается как ${Math.round(record.feels_like_c)}° · влажность ${record.humidity_pct}%`),
      node("div", "saved-time", record.note || `Наблюдение: ${record.observed_at}`),
    );
    const actions = node("div", "saved-actions");
    const edit = node("button", "icon-button", "✎");
    edit.type = "button";
    edit.title = "Изменить заметку";
    edit.setAttribute("aria-label", `Изменить заметку: ${record.city}`);
    edit.addEventListener("click", async () => {
      const note = window.prompt("Заметка к наблюдению (до 500 символов):", record.note);
      if (note === null) return;
      try {
        await request(`/api/saved/${record.id}`, {
          method: "PATCH",
          body: JSON.stringify({ note }),
        });
        await refreshSaved();
      } catch (error) {
        showMessage(error.message);
      }
    });
    const remove = node("button", "icon-button delete", "×");
    remove.type = "button";
    remove.title = "Удалить наблюдение";
    remove.setAttribute("aria-label", `Удалить наблюдение: ${record.city}`);
    remove.addEventListener("click", async () => {
      if (!window.confirm(`Удалить наблюдение для города «${record.city}»?`)) return;
      try {
        await request(`/api/saved/${record.id}`, { method: "DELETE" });
        await refreshSaved();
      } catch (error) {
        showMessage(error.message);
      }
    });
    actions.append(edit, remove);
    card.append(location, temperature, details, actions);
    list.append(card);
  });
  await refreshAnalysis();
}

async function refreshAnalysis() {
  const analysis = await request("/api/analysis");
  const summary = document.querySelector("#analysis-summary");
  const chart = document.querySelector("#temperature-chart");
  chart.replaceChildren();
  if (!analysis.count) {
    summary.textContent = "Добавьте первую запись";
    chart.setAttribute("aria-label", "Пока нет сохранённых наблюдений для анализа");
    return;
  }
  summary.textContent =
    `Средняя ${analysis.average_temperature_c.toFixed(1)}°C · ${analysis.count} наблюдений`;
  const records = await request("/api/saved");
  const temperatures = records.map((record) => record.temperature_c);
  const minimum = Math.min(...temperatures);
  const maximum = Math.max(...temperatures);
  records.slice(0, 12).reverse().forEach((record) => {
    const wrapper = node("div", "chart-bar-wrap");
    const value = node("span", "chart-value", `${record.temperature_c.toFixed(1)}°`);
    const bar = node("span", "chart-bar");
    const proportion = maximum === minimum
      ? 0.6
      : 0.25 + 0.75 * ((record.temperature_c - minimum) / (maximum - minimum));
    bar.style.height = `${Math.max(14, proportion * 58)}px`;
    bar.title = `${record.city}: ${record.temperature_c.toFixed(1)}°C`;
    wrapper.append(value, bar, node("span", "chart-city", record.city));
    chart.append(wrapper);
  });
}

document.querySelector("#filter-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await refreshSaved();
  } catch (error) {
    showMessage(error.message);
  }
});
document.querySelector("#clear-filters").addEventListener("click", async () => {
  document.querySelector("#filter-form").reset();
  try {
    await refreshSaved();
  } catch (error) {
    showMessage(error.message);
  }
});
document.querySelector("#filter-search").addEventListener("input", () => {
  window.clearTimeout(window.filterTimer);
  window.filterTimer = window.setTimeout(() => {
    refreshSaved().catch((error) => showMessage(error.message));
  }, 250);
});

refreshSaved().catch((error) => showMessage(error.message));
