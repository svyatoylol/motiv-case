"""Диагностика мобильного интернета по профилю текущего абонента."""

import re
from decimal import Decimal, InvalidOperation


INTERNET_SYMPTOM = re.compile(
    r"\b(?:интернет\w*|мобильн\w* (?:данн\w*|сеть))\b"
    r"[^.!?\n]{0,40}\b(?:не (?:работает|грузит\w*|ловит|подключается)|пропал\w*|медленн\w*|тормозит|отвалил\w*)\b"
    r"|\b(?:нет|пропал\w*|не работает|не грузит\w*|медленн\w*)\b"
    r"[^.!?\n]{0,30}\b(?:интернет\w*|мобильн\w* (?:данн\w*|сет\w*))\b"
)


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
    def answer(text, *buttons):
        return {"type": "message", "text": text, "buttons": [button for button in buttons if button]}

    def operator(summary, checked=None):
        return {"kind": "handoff", "label": "Передать оператору", "question": question,
                "summary": summary, "checked": checked, "intent": "internet"}

    if profile.get("regional_restriction") is True:
        return answer(
            "В вашем регионе мобильный интернет временно ограничен. Доступны сервисы из белого списка. "
            "Точного срока снятия ограничений пока нет.",
            {"kind": "link", "label": "Список доступных сервисов", "url": "https://whitelist.motivtelecom.ru/"},
        )

    billing = profile.get("billing") or {}
    services = billing.get("services") or {}
    entries = (services.get("service") or []) + (services.get("ownTariffService") or []) + (billing.get("ownTariffService") or [])
    active = {str(item.get("id")) for item in entries if not item.get("is_blocked")}
    if active.intersection({"2207", "2208"}):
        return answer(
            "На SIM-карте действует период охлаждения. Чтобы восстановить интернет, пройдите проверку "
            "по ссылке из SMS от Мотива. Если ссылки нет, вопрос поможет решить оператор.",
            operator("На номере активен период охлаждения SIM. Нужна помощь с проверкой."),
        )

    balance = total(item.get("sum") for item in billing.get("balance") or [])
    data_left = total(pack.get("volume") for pack in billing.get("resourcePack") or []
                      if str(pack.get("unit_name", "")).casefold() == "гб")
    roaming = profile.get("roaming") or {}
    if data_left == 0 and str(roaming.get("status_id")) == "3":
        fee = number(((roaming.get("tariff") or {}).get("constructor") or {}).get("abon"))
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
    if data_left == 0:
        date = ((billing.get("tariff") or {}).get("tariffPlan") or {}).get("nextChargeDate") or roaming.get("charge_date")
        until = f" до следующего списания {date}" if date else " до следующего списания"
        return answer(
            f"В пакете осталось 0 ГБ. Скорость снижена{until}. Можно перезагрузить тариф или подключить дополнительный пакет.",
            service_button(profile, 1249, "activate", "Перезагрузить тариф"),
            service_button(profile, 1740, "activate", "Подключить 3 ГБ"),
        )
    if balance is not None and balance < 0:
        amount = -balance + Decimal(10)
        return answer(f"На счёте {money(balance)}. Пополните баланс минимум на {money(amount)}.",
                      {"kind": "topup", "label": "Пополнить баланс", "amount": float(amount)})
    if isinstance(services.get("service"), list) and "1244" not in active:
        button = service_button(profile, 1244, "activate", "Подключить мобильный интернет")
        return answer("На номере не подключена услуга «Мобильный интернет».",
                      button or operator("На номере отсутствует услуга «Мобильный интернет»."))
    if "2027" in active:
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
