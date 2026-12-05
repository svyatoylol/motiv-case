"""Диагностика мобильного интернета по профилю текущего абонента."""

import re
from decimal import Decimal, InvalidOperation


_TOPIC = r"(?:интернет\w*|мобильн\w* (?:данн\w*|сет\w*))"
_FAIL = (r"(?:не (?:работа\w*|груз\w*|ловит\w*|подключа\w*|открыва\w*)|пропал\w*|медленн\w*|тормоз\w*"
         r"|отвал\w*|плохо работа\w*|перестал\w* работать)")
# Симптом можно сказать в любом порядке: «интернет тормозит» и «тормозит интернет».
# «нет» считаем только рядом с темой («нет интернета»), иначе «нет, хочу подключить интернет» тоже симптом.
INTERNET_SYMPTOM = re.compile(
    rf"\b{_TOPIC}\b[^.!?\n]{{0,40}}\b{_FAIL}\b"
    rf"|\b{_FAIL}\b[^.!?\n]{{0,30}}\b{_TOPIC}\b"
    r"|\bнет\s+(?:мобильн\w*\s+(?:интернет\w*|данн\w*|сет\w*)|интернет\w*)\b"
)


def as_list(value):
    """Стенд может вернуть одну услугу объектом, а не списком из одного элемента."""
    if isinstance(value, list):
        return value
    return [value] if isinstance(value, dict) else []


def number(value):
    try:
        parsed = Decimal(str(value))
    except InvalidOperation:
        return None
    return parsed if parsed.is_finite() else None


def total(values):
    parsed = [number(value) for value in values]
    return sum(parsed, Decimal(0)) if parsed and None not in parsed else None


def money(amount):
    return f"{amount:.2f}".replace(".", ",") + " ₽"


def service_button(profile, service_id, action, label):
    service = next(
        (item for item in profile.get("available_services") or [] if str(item.get("id")) == str(service_id)),
        None,
    )
    if not service or service.get(f"can_{action}") is not True:
        return None
    price = number(service.get("price_rub"))
    if action == "activate" and price is not None:
        label += f" за {money(price)}"
    return {"kind": "service", "label": label, "service_id": service_id, "action": action}


def diagnosis(profile, question):
    billing = profile.get("billing") or {}
    services = billing.get("services") or {}
    entries = as_list(services.get("service")) + as_list(services.get("ownTariffService")) + as_list(billing.get("ownTariffService"))
    active = {str(item.get("id")) for item in entries if not item.get("is_blocked")}
    balance = total(item.get("sum") for item in billing.get("balance") or [])
    data_left = total(pack.get("volume") for pack in billing.get("resourcePack") or []
                      if str(pack.get("unit_name", "")).casefold() == "гб")
    roaming = profile.get("roaming") or {}
    fee = number(((roaming.get("tariff") or {}).get("constructor") or {}).get("abon"))
    unpaid = data_left == 0 and str(roaming.get("status_id")) == "3"
    # Порядок регламента определяет основной диагноз и доступные кнопки.
    findings = {
        "regional": "В регионе временно ограничен мобильный интернет." if profile.get("regional_restriction") is True else None,
        "cooling": "На SIM-карте действует период охлаждения." if active & {"2207", "2208"} else None,
        "unpaid": "Абонплата не списалась, в пакете осталось 0 ГБ." if unpaid else None,
        "empty": "В пакете осталось 0 ГБ. Скорость может быть снижена и после снятия основного ограничения."
        if data_left == 0 and not unpaid else None,
        "negative": f"На счёте отрицательный баланс {money(balance)}." if balance is not None and balance < 0 else None,
        "missing": "Услуга «Мобильный интернет» не подключена."
        if isinstance(services.get("service"), (list, dict)) and "1244" not in active else None,
        "limited": "Подключён «Доступный интернет». С ним доступны только Госуслуги и ВКонтакте."
        if "2027" in active else None,
    }
    detected = [(key, text) for key, text in findings.items() if text]
    primary = detected[0][0] if detected else None
    additional = [
        text for key, text in detected[1:]
        if not (key == "negative" and primary == "unpaid" and fee is not None)
    ]

    def answer(text, *buttons):
        actions = [button for button in buttons if button]
        if additional:
            notes = "\n".join(f"• {finding}" for finding in additional)
            text += "\n\nТакже по профилю\n" + notes
            text += "\n\nКогда основное ограничение будет снято, проверьте интернет ещё раз."
            for button in actions:
                if button["kind"] == "handoff":
                    button["summary"] += "\n" + notes
        return {"type": "message", "text": text, "buttons": actions}

    def operator(summary, checked=None):
        return {"kind": "handoff", "label": "Передать оператору", "question": question,
                "summary": summary, "checked": checked, "intent": "internet"}

    if primary == "regional":
        return answer(
            "В вашем регионе мобильный интернет временно ограничен. Доступны сервисы из белого списка. "
            "Точного срока снятия ограничений пока нет.",
            {"kind": "link", "label": "Список доступных сервисов", "url": "https://whitelist.motivtelecom.ru/"},
        )

    if primary == "cooling":
        return answer(
            "На SIM-карте действует период охлаждения. Чтобы восстановить интернет, пройдите проверку "
            "по ссылке из SMS от Мотива. Если ссылки нет, вопрос поможет решить оператор.",
            operator("На номере активен период охлаждения SIM. Нужна помощь с проверкой."),
        )

    if primary == "unpaid":
        if fee is None or balance is None:
            return answer("Абонплата не списалась. Для расчёта пополнения в профиле недостаточно данных.",
                          operator("Абонплата не списалась. Сумма пополнения по профилю не рассчитана."))
        amount = max(Decimal(0), fee - balance + Decimal("0.01"))
        topup = {"kind": "topup", "label": "Пополнить баланс",
                 "amount": float(max(Decimal(1), amount))} if amount else None
        step = f"Пополните счёт минимум на {money(amount)}. " if amount else "Проверьте списание абонплаты. "
        return answer(
            f"Абонплата {money(fee)} не списалась. На счёте {money(balance)}, остаток интернета 0 ГБ. "
            + step + "После списания абонплаты включите и выключите авиарежим.",
            topup,
        )
    if primary == "empty":
        date = ((billing.get("tariff") or {}).get("tariffPlan") or {}).get("nextChargeDate") or roaming.get("charge_date")
        until = f" до следующего списания {date}" if date else " до следующего списания"
        return answer(
            f"В пакете осталось 0 ГБ. Скорость снижена{until}. Можно перезагрузить тариф или подключить дополнительный пакет.",
            service_button(profile, 1249, "activate", "Перезагрузить тариф"),
            service_button(profile, 1740, "activate", "Подключить 3 ГБ"),
        )
    if primary == "negative":
        amount = -balance + Decimal(10)
        return answer(f"На счёте {money(balance)}. Пополните баланс минимум на {money(amount)}.",
                      {"kind": "topup", "label": "Пополнить баланс", "amount": float(amount)})
    if primary == "missing":
        button = service_button(profile, 1244, "activate", "Подключить мобильный интернет")
        return answer("На номере не подключена услуга «Мобильный интернет».",
                      button or operator("На номере отсутствует услуга «Мобильный интернет»."))
    if primary == "limited":
        button = service_button(profile, 2027, "deactivate", "Отключить «Доступный интернет»")
        return answer("Подключён «Доступный интернет». С этой услугой открываются только Госуслуги и ВКонтакте.",
                      button or operator("На номере активна услуга «Доступный интернет»."))

    checked = ["Ограничения в регионе", "Услуги на номере", "Баланс", "Остаток пакета"]
    return answer(
        "По профилю явной причины не видно. Проверьте, включены ли мобильные данные и правильно ли настроена точка доступа APN. "
        "Если это не поможет, можно передать результаты проверки оператору.",
        {"kind": "reply", "label": "Настройки APN", "text": "APN"},
        operator("Мобильный интернет не работает. По профилю явная причина не найдена.", checked),
    )
