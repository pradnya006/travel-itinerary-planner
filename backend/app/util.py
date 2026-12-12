def money(value: object) -> float:
    return round(float(value or 0), 2)


def norm_hhmm(value: object, fallback: str = "09:00") -> str:
    text = str(value or "").strip()
    if not text:
        return fallback
    parts = text.split(":")
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1][:2].isdigit():
        return fallback
    hour = int(parts[0])
    minute = int(parts[1][:2])
    if hour > 23 or minute > 59:
        return fallback
    return f"{hour:02d}:{minute:02d}"


def as_date_str(value: object) -> str:
    if hasattr(value, "isoformat") and not isinstance(value, str):
        return value.isoformat()[:10]
    return str(value)[:10]


def minutes_to_hhmm(total: int) -> str:
    total = max(0, min(int(total), 23 * 60 + 55))
    hour, minute = divmod(total, 60)
    return f"{hour:02d}:{minute:02d}"


def time_block_for(hhmm: str) -> str:
    hour = int(hhmm.split(":")[0])
    if hour < 12:
        return "morning"
    if hour < 17:
        return "afternoon"
    if hour < 21:
        return "evening"
    return "night"


def short_name(destination: str) -> str:
    return destination.split(",")[0].strip() or destination.strip()


def db_message(exc: Exception) -> str:
    text = str(exc).strip() or exc.__class__.__name__
    if len(text) > 300:
        text = text[:300] + "…"
    return text
