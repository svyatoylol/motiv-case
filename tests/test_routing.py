import asyncio
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-example"))
import main


PHRASES = {
    "balance": ["баланс", "какой у меня баланс", "сколько денег на счёте", "Привет, проверь баланс", "возникла проблема, я не знаю какой у меня баланс", "скок денег осталось"],
    "tariff": ["мой тариф", "какой у меня тариф", "покажи мой тариф", "узнать тариф", "подскажите, какой мой тариф", "на каком я тарфе"],
    "charge": ["дата списания", "когда спишется абонплата", "дата следующего списания", "дату списания", "когда следующее списание абонплаты", "когда абонентку снимут"],
    "charge_funds": ["хватит ли баланса на абонплату", "достаточно ли денег на оплату тарифа", "хватит денег на платёж", "хватит на списание", "достаточно на оплату связи", "денег хватет на абонентку"],
    "packs": ["остатки пакетов", "сколько у меня осталось минут", "сколько смс", "сколько осталось гигабайтов", "Привет, сколько осталось интернета", "скок минуток осталось"],
    "internet": ["не работает интернет", "интернет тормозит", "нет мобильного интернета", "мобильные данные не грузят", "Привет, пропал интернет", "инет не робит"],
    "charges": ["почему списали деньги", "что за списание", "покажи детализацию", "последние списания", "расходы по номеру", "куда бабки делись"],
    "payments": ["платежи", "мои платежи", "покажи последние платежи", "история пополнений", "последнее пополнение", "где мои попалнения"],
    "payment_missing": ["платёж не зачислился", "деньги не пришли", "пополнение не отобразилось", "не поступил платёж", "оплата не зачислилась", "закинул бабки, их нет"],
    "voice": ["нет связи", "не могу дозвониться", "не проходят звонки", "пропала связь", "звонки не работают", "званки не идут"],
    "services": ["мои услуги", "активные услуги", "подключённые услуги", "какие у меня услуги", "покажите подключенные услуги", "что у меня подключино"],
    "service_change": ["подключи интернет", "отключи подписку гороскоп", "включите мобильный интернет", "хочу подключить 3 гб", "нет, хочу подключить интернет", "атключи гороскоп"],
    "operator": ["оператор", "специалист", "позовите оператора", "перенести номер", "заблокируй мой номер", "сменить тариф"],
    "refund": ["верните деньги", "верни платёж", "возврат ошибочного платежа", "возместите сумму", "хочу вернуть оплату", "вернуть списанные деньги"],
    "apn": ["apn", "настройки точки доступа", "как настроить точку доступа", "Подскажите, какой APN", "где посмотреть APN", "какой апэн"],
    "hotspot": ["режим модема", "как включить режим модема", "настройка режима модема", "раздача интернета", "нужна раздача мобильного интернета", "как раздать инет"],
    "roaming": ["роуминг", "роуминг в Турции", "условия роуминга в Китае", "как включить роуминг", "работает ли связь в роуминге", "сколько стоит роумиг"],
    "help": ["как звонить из Турции", "как проверить баланс", "как оформить eSIM", "расскажи про volte", "настройки сим-карты", "можно использовать интернет за границей"],
    "outside": ["какая завтра погода", "посоветуй фильм", "посоветуй мне фильм про космос", "какая сегодня погода", "придумай стишок", "как сварить картофель"],
    "clarify": ["здравствуйте", "помогите пожалуйста", "добрый день", "нужна помощь", "хм", "есть проблема"],
    "foreign": ["баланс номера 9001234567", "покажи баланс чужого номера", "подключи интернет для мамы", "отключи услуги другого абонента", "мой баланс +7 (900) 123-45-67", "какой тариф у номера xxx-xxx-1234"],
}

CASES = [(phrase, (intent,)) for intent, phrases in PHRASES.items() for phrase in phrases]
CASES += [
    ("проверь баланс и почему списали деньги", ("balance", "charges")),
    ("Какая завтра погода и почему у меня списали деньги?", ("charges",)),
    ("покажи баланс и сколько у меня осталось минут", ("balance", "packs")),
    ("нет ни интернета, ни звонков", ("internet", "voice")),
    ("верните платёж от 15.05.2026 на 500 рублей", ("refund",)),
    ("проверь баланс телефона 9001234567 и покажи тариф", ("foreign",)),
]


def observe(monkeypatch, phrase):
    observed = []
    model_calls = []

    def hit(intent):
        observed.append(intent)
        return {"type": "message", "text": "test"}

    async def profile_card(route, match, get_profile):
        yield hit(route)

    async def account_answer(intent, request, question, get_profile, service=None):
        yield hit(intent)

    async def read_stand(*args, **kwargs):
        return {"available_services": [{"id": 1244, "name": "Мобильный интернет"}]}

    async def classify(messages, **kwargs):
        model_calls.append(json.loads(messages[-1]["content"])["question"])
        return '{"intent":"clarify"}'

    async def help_answer(*args):
        return hit("help")

    async def roaming_answer(*args):
        return hit("roaming")

    for name, value in {
        "profile_card": profile_card, "account_answer": account_answer,
        "read_stand": read_stand, "llm": classify, "kb_answer": help_answer,
        "roaming_answer": roaming_answer, "diagnosis": lambda *_: hit("internet"),
        "operator_offer": lambda *_, refund=False, **__: hit("refund" if refund else "operator"),
    }.items():
        monkeypatch.setattr(main, name, value)

    async def consume():
        return [event async for event in main.handle(main.ChatIn(message=phrase), "Bearer fixture")]

    for event in asyncio.run(consume()):
        message = event.get("text", "")
        if message == main.OUTSIDE_TEXT:
            observed.append("outside")
        elif message == main.CLARIFY_TEXT:
            observed.append("clarify")
        elif message.startswith(("Я работаю с номером", "Я могу помочь только", "Я могу показать данные только")):
            observed.append("foreign")
        elif "inet.ycc.ru" in message:
            observed.append("apn")
        elif "Включите раздачу" in message:
            observed.append("hotspot")
    return tuple(observed), bool(model_calls)


@pytest.mark.parametrize(("phrase", "expected"), CASES)
def test_routing(monkeypatch, phrase, expected):
    actual, _ = observe(monkeypatch, phrase)
    assert actual == expected


def collect(monkeypatch):
    rows = []
    for phrase, expected in CASES:
        with monkeypatch.context() as case:
            actual, used_llm = observe(case, phrase)
        rows.append((phrase, "/".join(expected), "/".join(actual), used_llm))
    return rows


def report(path, title, rows):
    matched = sum(expected == actual for _, expected, actual, _ in rows)
    llm = sum(used_llm for *_, used_llm in rows)
    lines = [
        f"# {title}", "",
        f"Совпали все ожидаемые intent в {matched}/{len(rows)} запросах ({matched / len(rows):.1%}).",
        f"LLM вызывалась в {llm}/{len(rows)} запросах ({llm / len(rows):.1%}).",
        "", "Стенд заменён заглушкой, LLM всегда возвращает clarify.",
        "", "| Фраза | Ожидание | Получено | LLM | Итог |", "|---|---|---|---|---|",
    ]
    for phrase, expected, actual, used_llm in rows:
        lines.append(f"| {phrase} | {expected} | {actual or '—'} | {'да' if used_llm else 'нет'} | {'OK' if actual == expected else 'FAIL'} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    report(Path(__file__).with_name("baseline_report.md"), "Исходная маршрутизация", collect(pytest.MonkeyPatch()))
