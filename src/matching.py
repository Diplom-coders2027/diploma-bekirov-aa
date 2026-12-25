import re

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


# Вес каждого критерия в процентах.
WEIGHTS = {
    "mmr": 35,
    "roles": 30,
    "schedule": 25,
    "voice": 10,
}

# Названия критериев для будущего интерфейса.
LABELS = {
    "mmr": "Близкий MMR",
    "roles": "Совпадение игровых ролей",
    "schedule": "Совпадение расписания",
    "voice": "Похожие настройки общения",
}

# Приводим разные варианты написания ролей к общему виду.
ROLE_ALIASES = {
    "керри": "carry",
    "carry": "carry",
    "pos 1": "carry",
    "позиция 1": "carry",

    "мид": "mid",
    "мидер": "mid",
    "mid": "mid",
    "midlane": "mid",
    "pos 2": "mid",
    "позиция 2": "mid",

    "оффлейн": "offlane",
    "оффлейнер": "offlane",
    "offlane": "offlane",
    "offlaner": "offlane",
    "pos 3": "offlane",
    "позиция 3": "offlane",

    "саппорт 4": "support 4",
    "четверка": "support 4",
    "pos 4": "support 4",
    "soft support": "support 4",
    "позиция 4": "support 4",

    "саппорт 5": "support 5",
    "пятерка": "support 5",
    "pos 5": "support 5",
    "hard support": "support 5",
    "позиция 5": "support 5",

    "саппорт": "support",
    "support": "support",
}


def normalize_roles(value):
    """Разбивает строку ролей на нормализованный набор."""

    if not isinstance(value, str):
        return set()

    parts = re.split(r"[,;/|\n]+", value.casefold())

    roles = set()

    for part in parts:
        role = " ".join(part.strip().split())

        if role:
            roles.add(ROLE_ALIASES.get(role, role))

    return roles


def calculate_mmr_score(first_mmr, second_mmr):
    """
    Чем меньше разница MMR, тем выше оценка.

    Одинаковый MMR = 100%.
    Разница 2500 и более = 0%.
    """

    try:
        first_mmr = int(first_mmr)
        second_mmr = int(second_mmr)
    except (TypeError, ValueError):
        return None

    if first_mmr < 0 or second_mmr < 0:
        return None

    difference = abs(first_mmr - second_mmr)

    return max(0.0, 1.0 - difference / 2500)


def calculate_roles_score(first_roles, second_roles):
    """Сравнивает игровые роли по коэффициенту Жаккара."""

    first = normalize_roles(first_roles)
    second = normalize_roles(second_roles)

    if not first or not second:
        return None

    common_roles = first.intersection(second)
    all_roles = first.union(second)

    return len(common_roles) / len(all_roles)


def get_weekly_intervals(profile, week_start):
    """
    Переводит ежедневное расписание игрока в интервалы UTC.

    Учитывает часовой пояс и переход через полночь.
    """

    start_value = getattr(profile, "playtime_start", None)
    end_value = getattr(profile, "playtime_end", None)
    timezone_name = getattr(profile, "timezone", None)

    if not start_value or not end_value or not timezone_name:
        return None

    try:
        start_time = datetime.strptime(
            start_value, "%H:%M"
        ).time()

        end_time = datetime.strptime(
            end_value, "%H:%M"
        ).time()

        player_timezone = ZoneInfo(timezone_name)

    except (TypeError, ValueError, ZoneInfoNotFoundError):
        return None

    # Общий интервал сравнения: семь дней в UTC.
    window_start = datetime.combine(
        week_start,
        time.min,
        tzinfo=timezone.utc
    )

    window_end = window_start + timedelta(days=7)

    intervals = []

    # Проверяем дополнительные дни по краям недели,
    # чтобы учесть разницу часовых поясов и ночь.
    for offset in range(-2, 10):

        local_day = week_start + timedelta(days=offset)

        start_local = datetime.combine(
            local_day,
            start_time,
            tzinfo=player_timezone
        )

        # Одинаковое начало и окончание считаем
        # доступностью в течение полных суток.
        end_day = local_day + timedelta(
            days=1 if end_time <= start_time else 0
        )

        end_local = datetime.combine(
            end_day,
            end_time,
            tzinfo=player_timezone
        )

        start_utc = start_local.astimezone(timezone.utc)
        end_utc = end_local.astimezone(timezone.utc)

        # Обрезаем интервалы границами общей недели.
        clipped_start = max(start_utc, window_start)
        clipped_end = min(end_utc, window_end)

        if clipped_start < clipped_end:
            intervals.append((clipped_start, clipped_end))

    return intervals


def calculate_schedule_score(first, second, reference_date=None):
    """Определяет степень пересечения игрового расписания."""

    if reference_date is None:
        reference_date = date.today()

    # Начинаем сравнение с понедельника.
    week_start = reference_date - timedelta(
        days=reference_date.weekday()
    )

    first_intervals = get_weekly_intervals(
        first, week_start
    )

    second_intervals = get_weekly_intervals(
        second, week_start
    )

    if not first_intervals or not second_intervals:
        return None

    first_duration = sum(
        (end - start).total_seconds()
        for start, end in first_intervals
    )

    second_duration = sum(
        (end - start).total_seconds()
        for start, end in second_intervals
    )

    shortest_duration = min(
        first_duration,
        second_duration
    )

    if shortest_duration <= 0:
        return None

    overlap = 0

    for first_start, first_end in first_intervals:
        for second_start, second_end in second_intervals:

            overlap_start = max(
                first_start,
                second_start
            )

            overlap_end = min(
                first_end,
                second_end
            )

            if overlap_start < overlap_end:
                overlap += (
                    overlap_end - overlap_start
                ).total_seconds()

    return min(1.0, overlap / shortest_duration)


def calculate_voice_score(first, second):
    """Сравнивает наличие микрофона и голосовые платформы."""

    scores = []

    first_mic = getattr(first, "has_mic", None)
    second_mic = getattr(second, "has_mic", None)

    if isinstance(first_mic, bool) and isinstance(second_mic, bool):
        scores.append(
            1.0 if first_mic == second_mic else 0.5
        )

    first_platform = (
        getattr(first, "voice_platform", None) or ""
    ).strip().casefold()

    second_platform = (
        getattr(second, "voice_platform", None) or ""
    ).strip().casefold()

    if first_platform and second_platform:
        scores.append(
            1.0 if first_platform == second_platform else 0.5
        )

    if not scores:
        return None

    return min(scores)


def calculate_compatibility(
    current_user,
    candidate,
    reference_date=None
):
    """
    Рассчитывает общую совместимость двух игроков.

    Возвращает:
    - score: итоговая оценка от 0 до 100;
    - breakdown: оценки отдельных критериев;
    - reasons: критерии с хорошим совпадением;
    - available_weight: суммарный вес доступных критериев.

    Если данные критерия отсутствуют, его вес
    перераспределяется между остальными критериями.
    """

    scores = {}

    # 1. MMR.
    mmr_score = calculate_mmr_score(
        getattr(current_user, "mmr", None),
        getattr(candidate, "mmr", None)
    )

    if mmr_score is not None:
        scores["mmr"] = mmr_score

    # 2. Игровые роли.
    roles_score = calculate_roles_score(
        getattr(current_user, "roles", None),
        getattr(candidate, "roles", None)
    )

    if roles_score is not None:
        scores["roles"] = roles_score

    # 3. Игровое расписание.
    schedule_score = calculate_schedule_score(
        current_user,
        candidate,
        reference_date
    )

    if schedule_score is not None:
        scores["schedule"] = schedule_score

    # 4. Голосовое общение.
    voice_score = calculate_voice_score(
        current_user,
        candidate
    )

    if voice_score is not None:
        scores["voice"] = voice_score

    available_weight = sum(
        WEIGHTS[name] for name in scores
    )

    if available_weight == 0:
        return {
            "score": None,
            "breakdown": {},
            "reasons": [],
            "available_weight": 0,
        }

    # Перераспределяем вес отсутствующих критериев.
    total_score = sum(
        score * WEIGHTS[name]
        for name, score in scores.items()
    ) / available_weight

    breakdown = {
        name: {
            "score": round(score * 100),
            "weight": WEIGHTS[name],
            "label": LABELS[name],
        }
        for name, score in scores.items()
    }

    reasons = [
        LABELS[name]
        for name, score in scores.items()
        if score >= 0.7
    ]

    return {
        "score": round(total_score * 100),
        "breakdown": breakdown,
        "reasons": reasons,
        "available_weight": available_weight,
    }