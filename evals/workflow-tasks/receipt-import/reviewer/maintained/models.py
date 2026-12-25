from datetime import date
import re


def result(status, **extra):
    return {"status": status, **extra}


def parse(fields):
    if not isinstance(fields, dict) or set(fields) != {"shop", "cents", "day"}:
        return None
    shop, cents, day = fields["shop"], fields["cents"], fields["day"]
    if (not isinstance(shop, str) or not shop.strip()
            or type(cents) is not int or cents <= 0
            or not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day)):
        return None
    try:
        date.fromisoformat(day)
    except ValueError:
        return None
    return {"shop": shop.strip(), "cents": cents, "day": day}
