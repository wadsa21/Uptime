# -*- coding: utf-8 -*-
"""Flask-приложение: предиктивное обслуживание оборудования.
Запуск: python app.py — данные генерируются в памяти при старте."""

from datetime import date, timedelta

from flask import Flask, render_template, redirect, url_for, jsonify

from data import build_data, THRESHOLDS

app = Flask(__name__)

# Мок-данные в памяти (словарь id -> машина)
MACHINES = build_data()

# Средняя стоимость предотвращённой аварии, тенге (для метрики на главной)
PREVENTED_LOSS_PER_CASE = 5_000_000


def _forecast_text(m):
    """Человекочитаемая плашка прогноза для карточки."""
    days = m["forecast_days"]
    if m["status"] == "Норма" or days is None:
        return "Оборудование в норме. Плановое ТО по графику."
    if days == 0:
        return "Критическое отклонение параметров. Требуется немедленный осмотр."
    due = (date.today() + timedelta(days=days)).strftime("%d.%m")
    return f"Расчётный отказ через {days} дн. Рекомендуется ТО до {due}."


@app.route("/")
def index():
    machines = list(MACHINES.values())
    # критичные — вверх, дальше по возрастанию health
    order = {"Критично": 0, "Внимание": 1, "Норма": 2}
    machines.sort(key=lambda m: (order[m["status"]], m["health"]))

    attention = sum(1 for m in machines if m["status"] == "Внимание")
    critical = sum(1 for m in machines if m["status"] == "Критично")
    # предотвращённые убытки: за каждый выявленный проблемный случай
    prevented = (attention + critical) * PREVENTED_LOSS_PER_CASE

    metrics = {
        "total": len(machines),
        "attention": attention,
        "critical": critical,
        "prevented": f"{prevented:,}".replace(",", " "),
    }
    return render_template("index.html", machines=machines, metrics=metrics)


@app.route("/machine/<int:mid>")
def machine(mid):
    m = MACHINES.get(mid)
    if not m:
        return "Оборудование не найдено", 404
    return render_template(
        "machine.html",
        m=m,
        thresholds=THRESHOLDS,
        forecast_text=_forecast_text(m),
    )


@app.route("/machine/<int:mid>/request", methods=["POST"])
def create_request(mid):
    """Создать заявку на ТО — меняет статус в памяти, редирект обратно."""
    m = MACHINES.get(mid)
    if m:
        m["request_created"] = True
    return redirect(url_for("machine", mid=mid))


@app.route("/api/data")
def api_data():
    """JSON со всеми данными — для графиков и будущих интеграций."""
    return jsonify(MACHINES)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
