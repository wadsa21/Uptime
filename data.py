# -*- coding: utf-8 -*-
"""Генератор мок-данных для системы предиктивного обслуживания.
Данные создаются один раз при старте и хранятся в памяти (в app.py)."""

import math
import random
from datetime import date, timedelta

# Пороги по параметрам (превышение = деградация)
THRESHOLDS = {"vibration": 7.0, "temperature": 85.0, "current": 45.0}

# Рекомендации по типу оборудования (зашитые тексты)
RECOMMENDATIONS = {
    "Насос":       "Проверить центровку вала и состояние подшипников. Рост вибрации указывает на износ опорного узла — заменить подшипник до планового останова.",
    "Компрессор":  "Проверить клапанную группу и уровень масла. Повышение температуры и тока — признак загрязнения теплообменника, выполнить чистку.",
    "Лифт":        "Проверить натяжение и износ тяговых канатов, состояние тормозной системы. Провести ревизию редуктора лебёдки.",
    "Дымосос":     "Очистить рабочее колесо от отложений, проверить балансировку. Осмотреть подшипниковые опоры на предмет люфта.",
    "Конвейер":    "Проверить натяжение ленты и центровку роликоопор. Осмотреть редуктор привода, при необходимости заменить смазку.",
    "Редуктор":    "Взять пробу масла на анализ, проверить зазоры в зацеплении. Рост вибрации — вероятен износ зубчатой пары.",
    "Вентилятор":  "Провести балансировку рабочего колеса, очистить лопатки. Проверить крепление на фундаменте и состояние подшипников.",
    "Дробилка":    "Осмотреть футеровку и молотки на износ, проверить крепёж. Резкий рост вибрации — возможна разбалансировка ротора.",
}

# Базовые описания 8 единиц оборудования
_MACHINES = [
    {"type": "Насос",      "location": "Насосная №2",         "inv": "НС-1042", "profile": "norm"},
    {"type": "Компрессор", "location": "Компрессорная А",     "inv": "КМ-2210", "profile": "degrade"},
    {"type": "Лифт",       "location": "Корпус 3, подъезд 1", "inv": "ЛФ-0071", "profile": "norm"},
    {"type": "Дымосос",    "location": "Котельная Восточная", "inv": "ДС-3301", "profile": "critical"},
    {"type": "Конвейер",   "location": "Цех обогащения",      "inv": "КВ-5590", "profile": "norm"},
    {"type": "Редуктор",   "location": "Насосная №2",         "inv": "РД-1180", "profile": "degrade"},
    {"type": "Вентилятор", "location": "Котельная Западная",  "inv": "ВН-4412", "profile": "norm"},
    {"type": "Дробилка",   "location": "Цех дробления",       "inv": "ДБ-8803", "profile": "norm"},
]

# Базовые значения параметров по типам (норма)
_BASE = {
    "Насос":      {"vibration": 3.0, "temperature": 55, "current": 30},
    "Компрессор": {"vibration": 3.5, "temperature": 62, "current": 34},
    "Лифт":       {"vibration": 2.2, "temperature": 40, "current": 22},
    "Дымосос":    {"vibration": 3.8, "temperature": 68, "current": 36},
    "Конвейер":   {"vibration": 2.8, "temperature": 48, "current": 28},
    "Редуктор":   {"vibration": 3.2, "temperature": 58, "current": 31},
    "Вентилятор": {"vibration": 2.6, "temperature": 45, "current": 25},
    "Дробилка":   {"vibration": 4.0, "temperature": 60, "current": 38},
}

DAYS = 90  # длина временного ряда


def _series(base, profile, seed):
    """Строит ряд из DAYS точек по одному параметру base-значений.
    Возвращает dict с тремя списками: vibration, temperature, current."""
    rnd = random.Random(seed)
    out = {"vibration": [], "temperature": [], "current": []}

    for i in range(DAYS):
        # доля прогресса аварийного сценария (0..1) на последних днях
        for param in out:
            b = base[param]
            noise = rnd.uniform(-0.04, 0.04) * b  # шум ±4%
            val = b + noise

            if profile == "degrade":
                # деградация: последние 25 дней экспоненциальный рост
                start = DAYS - 25
                if i >= start:
                    t = (i - start) / 25.0
                    # вибрация растёт сильнее прочих — главный признак
                    k = 0.62 if param == "vibration" else 0.15
                    val += b * k * (math.exp(2.2 * t) - 1) / (math.exp(2.2) - 1)

            elif profile == "critical":
                # резкий скачок за последние 3 дня
                if i >= DAYS - 3:
                    t = (i - (DAYS - 3)) / 2.0
                    k = 2.2 if param == "vibration" else 1.1
                    val += b * k * t

            out[param].append(round(val, 2))
    return out


def _health(machine):
    """Health score 0-100: взвешенная сумма отклонений последних значений
    параметров от порога. Вибрация имеет наибольший вес."""
    weights = {"vibration": 0.55, "temperature": 0.25, "current": 0.20}
    penalty = 0.0
    for param, w in weights.items():
        cur = machine["series"][param][-1]
        thr = THRESHOLDS[param]
        # отклонение сверх 60% порога начинает штрафовать
        ratio = cur / thr
        over = max(0.0, ratio - 0.6) / 0.4  # 0 при 60% порога, 1 при 100%
        penalty += w * min(1.2, over) * 100
    return max(0, min(100, round(100 - penalty)))


def _health_at(machine, idx):
    """Health на конкретный день idx — для оценки тренда."""
    weights = {"vibration": 0.55, "temperature": 0.25, "current": 0.20}
    penalty = 0.0
    for param, w in weights.items():
        cur = machine["series"][param][idx]
        thr = THRESHOLDS[param]
        over = max(0.0, cur / thr - 0.6) / 0.4
        penalty += w * min(1.2, over) * 100
    return max(0, min(100, 100 - penalty))


def _forecast(machine):
    """Прогноз отказа: линейная экстраполяция падения health до 30.
    Возвращает число дней или None, если тренд не падает."""
    h_now = _health_at(machine, DAYS - 1)
    h_prev = _health_at(machine, DAYS - 8)  # неделю назад
    drop_per_day = (h_prev - h_now) / 7.0
    # уже за критическим порогом — отказ фактически наступил
    if h_now <= 30:
        return 0
    # для машин в норме прогноз не показываем (падение — это шум)
    if h_now > 70 or drop_per_day <= 0.05:
        return None
    days = (h_now - 30) / drop_per_day
    return max(1, round(days))


def _status(health):
    if health > 70:
        return "Норма"
    if health >= 40:
        return "Внимание"
    return "Критично"


def build_data():
    """Собирает полный набор данных по всем машинам. Вызывается при старте."""
    today = date.today()
    dates = [(today - timedelta(days=DAYS - 1 - i)).isoformat() for i in range(DAYS)]

    machines = {}
    for idx, m in enumerate(_MACHINES, start=1):
        series = _series(_BASE[m["type"]], m["profile"], seed=idx * 17)
        machine = {
            "id": idx,
            "name": m["type"],
            "type": m["type"],
            "location": m["location"],
            "inv": m["inv"],
            "last_service": (today - timedelta(days=90 + idx * 11)).isoformat(),
            "runtime_hours": 12000 + idx * 3175,
            "series": series,
            "dates": dates,
            "request_created": False,
        }
        machine["health"] = _health(machine)
        machine["status"] = _status(machine["health"])
        machine["forecast_days"] = _forecast(machine)
        machine["recommendation"] = RECOMMENDATIONS[m["type"]]
        # текущие (последние) значения параметров
        machine["current"] = {p: series[p][-1] for p in series}
        machines[idx] = machine

    return machines
