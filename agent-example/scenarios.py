"""Ответы по детализации, платежам и каталогу услуг текущего абонента."""

import re
from datetime import date, datetime, timedelta, timezone

from rapidfuzz import fuzz

from internet import money, number, service_button


AMOUNT = re.compile(r"\b(\d{1,7}(?:[.,]\d{1,2})?)\s*(?:₽|руб\w*|р\.?)(?!\w)")
BILLING_TIMEZONE = timezone(timedelta(hours=5))
SERVICE_MATCH_THRESHOLD = 84
SERVICE_AMBIGUITY_MARGIN = 5
EXPLICIT_DATE = re.compile(r"(?<!\d)(\d{1,2})[./](\d{1,2})(?:[./](\d{4}|\d{2}))?(?!\d)")
MONTHS = {name: index for index, name in enumerate(
    "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split(), 1
)}
NAMED_DATE = re.compile(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\b(?:\s+(\d{4})\b)?")
SERVICE_REQUEST = re.compile(
    r"(?:(?:как|хочу) )?(?P<verb>подключи(?:те|ть)?|отключи(?:те|ть)?|включи(?:те|ть)?|выключи(?:те|ть)?)"
    r"(?: мне)?(?: услугу| подписку)?(?: (?P<name>.+))?"
)


def operator_offer(question, *, refund=False, text=None, checked=None):
    if text is None:
        text = "Возврат может рассмотреть оператор." if refund else "С этим вопросом поможет оператор."
    return {"type": "message", "text": text, "buttons": [
        {"kind": "handoff", "label": "Передать оператору", "question": question,
         "summary": f"{question}\n{text}" if checked else question, "checked": checked,
         "intent": "refund" if refund else "operator"}]}


def date_from_billing(value):
    raw = str(value).strip("() ")
    for pattern in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(raw.split("T", 1)[0].split(" ", 1)[0], pattern).date()
        except ValueError:
            continue
    return None


def date_filter(question):
    today = datetime.now(BILLING_TIMEZONE).date()
    match = EXPLICIT_DATE.search(question)
    if match:
        day, month, year = match.groups()
        parsed = date_from_billing(f"{day}.{month}.{year or today.year}")
        if parsed is None:
            raise ValueError("invalid calendar date")
        return parsed
    match = NAMED_DATE.search(question)
    if match:
        day, month, year = match.groups()
        return date(int(year or today.year), MONTHS[month], int(day))
    if re.search(r"\bпозавчера\b", question):
        return today - timedelta(days=2)
    if re.search(r"\bвчера\b", question):
        return today - timedelta(days=1)
    if re.search(r"\bсегодня\b", question):
        return today
    return None


def payment_filter(question):
    # Убираем суммы перед разбором даты, чтобы «15.05 ₽» не стало 15 мая.
    amount = AMOUNT.search(question)
    day = date_filter(AMOUNT.sub("", question))
    return (number(amount[1].replace(",", ".")) if amount else None), day


def matching_entries(entries, field, requested_amount, requested_day):
    rows = []
    for item in entries:
        amount = number(item.get(field))
        day = date_from_billing(item.get("date"))
        if amount is None or amount <= 0 or day is None:
            continue
        if requested_amount is not None and requested_amount != amount:
            continue
        if requested_day is not None and requested_day != day:
            continue
        rows.append((day, amount, item))
    return sorted(rows, key=lambda row: row[0], reverse=True)


def charges_answer(profile, request, question):
    try:
        amount, day = payment_filter(request)
    except ValueError:
        return {"type": "message", "text": "Такой даты в календаре нет. Уточните дату в формате ДД.ММ.ГГГГ."}
    detail = profile.get("detalization") or {}
    rows = matching_entries(detail.get("operations") or [], "price", amount, day)
    if not rows:
        label = f" за {day:%d.%m.%Y}" if day else ""
        amount_label = f" на {money(amount)}" if amount is not None else ""
        offer = operator_offer(question, text=f"В доступной детализации нет списаний{label}{amount_label}.",
                               checked=["Детализация расходов"])
        offer["buttons"].insert(0, {"kind": "reply", "label": "Последние списания", "text": "Последние списания"})
        return offer
    shown = rows[:5]
    operations = [
        {"label": f"{operation_day:%d.%m.%Y} · {item.get('name') or 'Списание'}", "value": money(price)}
        for operation_day, price, item in shown
    ]
    buttons = []
    for service_id in dict.fromkeys(str(item.get("service_id", "")) for _, _, item in shown):
        if not service_id.isdecimal():
            continue
        service = next((entry for entry in profile.get("available_services") or []
                        if str(entry.get("id")) == service_id), {})
        button = service_button(profile, int(service_id), "deactivate", f"Отключить «{service.get('name', 'услугу')}»")
        if button:
            buttons.append(button)
    handoff = operator_offer(question, text=f"Показано операций из детализации: {len(shown)}.",
                             checked=["Детализация расходов", "Доступность отключения услуг"])["buttons"]
    title = f"Списания за {day:%d.%m.%Y}" if day else "Последние списания"
    return {"type": "card", "title": title,
            "rows": operations, "buttons": buttons[:3] + handoff}


def payments_answer(profile, request, question, *, missing=False, previous_requests=()):
    try:
        amount, day = payment_filter(request)
        for previous_request in previous_requests:
            if amount is not None and day is not None:
                break
            previous_amount, previous_day = payment_filter(previous_request)
            amount = previous_amount if amount is None else amount
            day = previous_day if day is None else day
    except ValueError:
        yield {"type": "message", "text": "Такой даты в календаре нет. Уточните дату в формате ДД.ММ.ГГГГ."}
        return
    rows = matching_entries((profile.get("billing") or {}).get("payment") or [], "sum", amount, day)
    if not rows:
        yield operator_offer(
            question,
            text="В последних платежах подходящей записи нет. Уточните дату и сумму или передайте вопрос оператору.",
            checked=["Последние платежи по текущему номеру"],
        )
        return
    if missing and amount is None and day is None:
        yield {"type": "message", "text": "Вот последние платежи на этом номере. Укажите дату и сумму платежа, который ищете."}
    elif missing and day is not None and amount is not None:
        yield {"type": "message", "text": "В биллинге есть запись по указанным параметрам. Сверьте её с чеком."}
    elif missing:
        needed = "дату" if day is None else "сумму"
        yield {"type": "message", "text": f"Вот платежи по указанным данным. Уточните {needed} платежа, чтобы проверить совпадение."}
    buttons = operator_offer(question, checked=["Последние платежи по текущему номеру"])["buttons"] if missing else []
    yield {"type": "card", "title": "Платежи по номеру", "rows": [
        {"label": f"{payment_day:%d.%m.%Y} · {item.get('type') or 'Пополнение'}", "value": money(value)}
        for payment_day, value, item in rows[:4]
    ], "buttons": buttons}


def words(text):
    return " ".join(re.findall(r"[\w]+", text.casefold().replace("ё", "е")))


def find_services(services, name):
    """Вернуть точные совпадения или близкие варианты из каталога текущего номера."""
    target = words(name or "")
    if len(target) < 2:
        return []
    named = [(item, words(str(item.get("name") or ""))) for item in services]
    exact = [item for item, label in named if label == target]
    if exact:
        return exact
    quantities = set(re.findall(r"\b\d+\b", target))
    scored = [
        (item, fuzz.WRatio(target, label)) for item, label in named
        if label and quantities <= set(re.findall(r"\b\d+\b", label))
    ]
    best = max((score for _, score in scored), default=0)
    return [item for item, score in scored
            if score >= SERVICE_MATCH_THRESHOLD and best - score <= SERVICE_AMBIGUITY_MARGIN]


def services_answer(profile, action, name, question):
    services = profile.get("available_services") or []
    if action is None:
        active = [item for item in services if item.get("is_active") is True]
        if not active:
            return {"type": "message", "text": "В каталоге самообслуживания нет активных услуг на этом номере."}
        return {"type": "card", "title": "Активные услуги в каталоге", "rows": [
            {"label": str(item.get("name") or "Услуга"), "value": money(price) if price is not None else "Активна"}
            for item in active
            for price in [number(item.get("price_rub"))]
        ]}
    if action == "deactivate" and words(name) in {"подписки", "платные подписки", "все подписки", "все платные подписки"}:
        return subscription_choices(profile, services, question)
    choices = find_services(services, name)
    verb = "Подключить" if action == "activate" else "Отключить"
    if not choices:
        if name:
            return operator_offer(
                question, text="Не удалось однозначно определить услугу по названию. Уточните название или обратитесь к оператору.",
                checked=["Каталог услуг текущего номера"],
            )
        return {"type": "message", "text": f"Какую услугу нужно {verb.lower()}? Напишите её название.",
                "buttons": [{"kind": "reply", "label": "Мои услуги", "text": "Мои услуги"}]}
    if len(choices) > 1:
        return {"type": "message", "text": "Уточните полное название услуги."}
    service = choices[0]
    service_name = service["name"]
    active = service.get("is_active")
    if (action == "activate" and active is True) or (action == "deactivate" and active is False):
        return {"type": "message", "text": f"Услуга «{service_name}» уже " + ("подключена." if active else "отключена.")}
    service_id = str(service.get("id", ""))
    button = service_button(profile, int(service_id), action, verb) if service_id.isdecimal() else None
    if not button:
        return operator_offer(question, text=f"Услугу «{service_name}» нельзя изменить в самообслуживании.",
                              checked=["Каталог услуг текущего номера"])
    price = number(service.get("price_rub"))
    rows = [{"label": "Действие", "value": verb}]
    if action == "activate" and price is not None:
        rows.append({"label": "Стоимость", "value": money(price)})
    if action == "activate" and service.get("period"):
        rows.append({"label": "Период", "value": str(service["period"])})
    if service.get("conditions"):
        rows.append({"label": "Условия", "value": str(service["conditions"])})
    return {"type": "card", "title": service_name, "rows": rows, "buttons": [button]}


def subscription_choices(profile, services, question):
    rows = []
    buttons = []
    for service in services:
        name = str(service.get("name") or "")
        normalized = words(name)
        price = number(service.get("price_rub"))
        if not service.get("is_active") or price is None or price <= 0:
            continue
        if "подписка" not in normalized.split() and normalized != "мелодия вместо гудка":
            continue
        rows.append({"label": name, "value": money(price)})
        service_id = str(service.get("id", ""))
        if service_id.isdecimal():
            button = service_button(profile, int(service_id), "deactivate", f"Отключить: {name}")
            if button:
                buttons.append(button)

    if not rows:
        return operator_offer(question, text="В каталоге этого номера не найдено активных платных подписок.")
    handoff = operator_offer(question, checked=["Каталог услуг текущего номера"])["buttons"]
    return {"type": "card", "title": "Активные платные подписки", "rows": rows, "buttons": buttons + handoff}
