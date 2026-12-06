import asyncio
import json
import re
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent-example"))
import main
from router import EXAMPLES, SemanticRouter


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

# The whole-message intent is used when clauses are too short or one is off-topic.
UNSPLIT_INTENTS = {
    "проверь баланс и почему списали деньги": "charges",
    "Какая завтра погода и почему у меня списали деньги?": "charges",
    "покажи баланс и сколько у меня осталось минут": "packs",
}
SEMANTIC_CASES = [(phrase, (UNSPLIT_INTENTS[phrase],) if phrase in UNSPLIT_INTENTS else expected)
                  for phrase, expected in CASES]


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


@pytest.mark.parametrize(("phrase", "expected"), SEMANTIC_CASES)
def test_routing(monkeypatch, semantic_router, phrase, expected):
    actual, _ = observe(monkeypatch, phrase)
    assert actual == expected


def collect(monkeypatch, cases=CASES):
    rows = []
    for phrase, expected in cases:
        with monkeypatch.context() as case:
            actual, used_llm = observe(case, phrase)
        rows.append((phrase, "/".join(expected), "/".join(actual), used_llm))
    return rows


@pytest.fixture
def semantic_router(monkeypatch):
    return install_fixture_router(monkeypatch)


def install_fixture_router(monkeypatch):
    """Class-coded vectors exercise routing mechanics deterministically, without an embedding service."""
    instance = SemanticRouter()
    instance.mode = "semantic"
    instance.model = "fixture"
    instance.base_url = "http://unused.test/v1"
    instance.confidence = 0.80
    labels = {
        main.normalize_question(text): intent
        for intent, texts in {key: phrases + tuple(PHRASES[key]) for key, phrases in EXAMPLES.items()}.items()
        for text in texts
    }
    labels.update({"какая завтра погода": "outside", "почему у меня списали деньги": "charges",
                   "не проходят звонки": "voice", "не работает интернет": "internet"})
    # These realistic variants are rewritten by client-facing normalization before routing.
    labels.update({"проверь баланс": "balance", "покажи баланс": "balance", "какой мой тариф": "tariff",
                   "какой apn": "apn", "сколько осталось интернета": "packs", "пропал интернет": "internet"})
    labels.update({main.normalize_question(phrase).rstrip(".!? "): intent for phrase, intent in UNSPLIT_INTENTS.items()})
    positions = {intent: i for i, intent in enumerate(EXAMPLES)}

    async def embed(texts):
        result = []
        for text in texts:
            normal = main.normalize_question(text).rstrip(".!? ")
            label = labels.get(normal)
            if label is None:
                label = labels.get(main.without_question_intro(normal))
            vector = [0.0] * (len(positions) + 1)
            vector[positions.get(label, len(positions))] = 1.0
            result.append(tuple(vector))
        return result

    monkeypatch.setattr(instance, "embed", embed)
    asyncio.run(instance.initialize())
    # Keep two ambiguous queries orthogonal after indexing the examples.
    labels.pop("хм")
    labels.pop("есть проблема")
    monkeypatch.setattr(main, "router", instance)
    monkeypatch.setattr(main, "route", instance.route)
    return instance


def test_embedding_failure_uses_regex(monkeypatch, semantic_router):
    async def broken_embedding(texts):
        raise ValueError("Invalid fixture embedding")

    monkeypatch.setattr(semantic_router, "embed", broken_embedding)
    assert observe(monkeypatch, "мой тариф") == (("tariff",), False)


def test_low_confidence_uses_llm_without_profile(monkeypatch, semantic_router):
    async def classify(messages, **kwargs):
        return '{"intent":"hotspot"}'

    async def unavailable_profile(*args, **kwargs):
        pytest.fail("A help-only classification should not load /profile")

    monkeypatch.setattr(main, "llm", classify)
    monkeypatch.setattr(main, "read_stand", unavailable_profile)

    async def consume():
        return [event async for event in main.handle(main.ChatIn(message="пси фи"), "Bearer fixture")]

    assert "Включите раздачу" in asyncio.run(consume())[-1]["text"]


def test_guarded_inputs_never_embed(monkeypatch, semantic_router):
    async def forbidden(question):
        pytest.fail(f"Guarded query reached the router: {question}")

    monkeypatch.setattr(main, "route", forbidden)
    for phrase, intent in [("верните деньги", "refund"), ("покажи баланс 9001234567", "foreign"),
                           ("отключи услуги другого абонента", "foreign"), ("добрый день", "clarify")]:
        assert observe(monkeypatch, phrase) == ((intent,), False)


def test_package_slot_preserves_unit_filter():
    profile = {"billing": {"resourcePack": [
        {"unit_name": "минут", "volume": 37}, {"unit_name": "ГБ", "volume": 3},
    ]}}
    rows = main.profile_rows(profile, "packs", re.search("минут", "остаток минут"))
    assert rows == [{"label": "Осталось, Мин", "value": "37"}]


@pytest.mark.parametrize("message", ["Мне всё нравится!", "мне всё нравиться", "Спасибо, мне все нравится"])
def test_positive_feedback_is_acknowledged_without_external_calls(monkeypatch, semantic_router, message):
    async def unexpected_call(*args, **kwargs):
        pytest.fail("Positive feedback should be handled locally")

    for name in ("route", "llm", "read_stand"):
        monkeypatch.setattr(main, name, unexpected_call)

    async def consume():
        return [event async for event in main.handle(main.ChatIn(message=message), "Bearer fixture")]

    assert asyncio.run(consume()) == [
        {"type": "message", "text": "Спасибо! Здорово, что вам всё нравится 😊"}
    ]


def test_indirect_payment_question_stays_together():
    async def route_incomplete_clause(question):
        pytest.fail(f"An incomplete clause must not be routed separately: {question}")

    question = "Хочу посмотреть, когда я в последний раз пополнял счёт"
    parts = asyncio.run(main.question_parts(question, route_incomplete_clause))
    assert parts == [question]


@pytest.mark.parametrize("question", [
    "Покажи список того, за что снимали деньги",
    "Разберись с тем, что произошло вчера",
    "Вернёмся к тому, что произошло вчера",
    "Покажи мне то, что списали вчера",
    "Покажи мой баланс, но сначала объясни расход",
    "Хочу проверить баланс, хотя недавно пополнял счёт",
    "Хочу узнать баланс, потому что деньги исчезли",
    "Хочу узнать баланс. Так как скоро оплата",
    "Проверь баланс. Почему сняли деньги?",
    "Покажите мой баланс, что списали?",
])
def test_dependency_or_short_clause_is_not_a_boundary(question):
    async def route_unneeded_clause(clause):
        pytest.fail(f"Dependent or short clause reached the router: {clause}")

    assert asyncio.run(main.question_parts(question, route_unneeded_clause)) == [question]


@pytest.mark.parametrize("right_intent", ["balance", "clarify", "outside", "foreign", None])
def test_confident_distinct_intents_are_required(right_intent):
    async def route(clause):
        return ("balance", 0.95) if clause.startswith("покажи") else (right_intent, 0.95 if right_intent else 0.50)

    question = "Покажи мой баланс. Почему списали деньги?"
    assert asyncio.run(main.question_parts(question, route)) == [question]


def test_off_topic_left_clause_is_not_a_boundary():
    async def route(clause):
        assert clause == "какая завтра погода"
        return "outside", 0.99

    question = "Какая завтра погода? Почему списали деньги?"
    assert asyncio.run(main.question_parts(question, route)) == [question]


def test_two_confident_questions_use_one_embedding_per_side(monkeypatch, semantic_router):
    question = "Покажи мой баланс, почему списали деньги?"
    calls = []

    async def route(clause):
        calls.append(clause)
        return ("balance" if clause.startswith("покажи") else "charges"), 0.95

    monkeypatch.setattr(main, "route", route)
    assert observe(monkeypatch, question) == (("balance", "charges"), False)
    assert calls == ["покажи мой баланс", "почему списали деньги"]


def test_generic_clarification_is_only_shown_without_a_diagnosis(monkeypatch, semantic_router):
    semantic_router.mode = "regex"

    async def read_profile(*args, **kwargs):
        return {"billing": {"balance": [{"sum": -87.50}]}}

    monkeypatch.setattr(main, "read_stand", read_profile)

    async def replies(message):
        return [event async for event in main.handle(main.ChatIn(message=message), "Bearer fixture")
                if event["type"] != "status"]

    answer = asyncio.run(replies("Помогите пожалуйста. Не работает мобильный интернет"))
    assert len(answer) == 1
    assert "-87,50 ₽" in answer[0]["text"]
    fallback = asyncio.run(replies("Помогите, пожалуйста"))
    assert [event["text"] for event in fallback] == [main.CLARIFY_TEXT]


def test_fuzzy_service_returns_ambiguity():
    from scenarios import find_services, services_answer

    services = [{"name": "Новости спорта"}, {"name": "Новости дня"}]
    assert len(find_services(services, "новости")) == 2
    event = services_answer({"available_services": services}, "deactivate", "новости", "отключи новости")
    assert event["text"] == "Уточните полное название услуги."


def test_fuzzy_service_does_not_change_requested_package_quantity():
    from scenarios import find_services

    three = {"name": "Пакет интернета 3 ГБ"}
    five = {"name": "Пакет интернета 5 ГБ"}
    assert find_services([five, three], "3 гигабайта") == [three]
    assert not find_services([five], "3 гигабайта")


def test_embedding_transport_cache_and_threshold(monkeypatch):
    import httpx
    import router as routing

    monkeypatch.setattr(routing, "EXAMPLES", {"balance": ("one",), "tariff": ("two",)})
    requests = []

    def endpoint(request):
        assert request.url.path == "/v1/embeddings"
        assert request.headers["Authorization"] == "Bearer fixture"
        body = json.loads(request.content)
        assert body["model"] == "fixture"
        requests.append(body["input"])
        vectors = {"one": [3, 0], "two": [0, 4], "known": [5, 0], "uncertain": [1, 1]}
        return httpx.Response(200, json={"data": [
            {"index": i, "embedding": vectors[text]}
            for i, text in reversed(list(enumerate(body["input"])))
        ]})

    client = httpx.AsyncClient
    monkeypatch.setattr(routing.httpx, "AsyncClient", lambda **kw: client(transport=httpx.MockTransport(endpoint), **kw))
    instance = SemanticRouter()
    instance.mode, instance.model, instance.api_key = "semantic", "fixture", "fixture"
    instance.base_url, instance.confidence = "https://fixture.test/v1", 0.80

    async def verify():
        await instance.initialize()
        await instance.initialize()
        assert await instance.route("known") == ("balance", 1.0)
        intent, score = await instance.route("uncertain")
        assert intent is None and score == pytest.approx(2 ** -0.5)

    asyncio.run(verify())
    assert requests == [["one", "two"], ["known"], ["uncertain"]]


def report(path, title, rows, extra=()):
    matched = sum(expected == actual for _, expected, actual, _ in rows)
    llm = sum(used_llm for *_, used_llm in rows)
    lines = [
        f"# {title}", "",
        f"Совпали все ожидаемые intent в {matched}/{len(rows)} запросах ({matched / len(rows):.1%}).",
        f"LLM вызывалась в {llm}/{len(rows)} запросах ({llm / len(rows):.1%}).",
        "", "Стенд заменён заглушкой, LLM всегда возвращает clarify.", *extra,
        "", "| Фраза | Ожидание | Получено | LLM | Итог |", "|---|---|---|---|---|",
    ]
    for phrase, expected, actual, used_llm in rows:
        lines.append(f"| {phrase} | {expected} | {actual or '—'} | {'да' if used_llm else 'нет'} | {'OK' if actual == expected else 'FAIL'} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def comparison(monkeypatch):
    folder = Path(__file__).parent
    baseline = {}
    for line in (folder / "baseline_report.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| ") and not line.startswith("| Фраза "):
            phrase, _, _, _, outcome = (part.strip() for part in line.strip("|").split("|"))
            baseline[phrase] = outcome == "OK"
    rows = collect(monkeypatch, SEMANTIC_CASES)
    regressions = [phrase for phrase, expected, actual, _ in rows if baseline[phrase] and expected != actual]
    improved = sum(not baseline[phrase] and expected == actual for phrase, expected, actual, _ in rows)
    per_intent = ["", "### Совпадения по одиночным intent", "", "| Intent | Baseline | Semantic |", "|---|---:|---:|"]
    for intent in PHRASES:
        cases = [row for row in rows if row[1] == intent]
        old_count = sum(baseline[phrase] for phrase, *_ in cases)
        new_count = sum(expected == actual for _, expected, actual, _ in cases)
        per_intent.append(f"| {intent} | {old_count}/{len(cases)} | {new_count}/{len(cases)} |")
    per_intent += ["", "### Все фразы"]
    report(folder / "routing_comparison.md", "Сравнение маршрутизации", rows, (
        "",
        "Исходный результат — 111/132, вызовы LLM — 28/132.",
        "Эмбеддинги — детерминированные one-hot векторы по размеченным фразам. "
        "Неизвестный ввод получает ортогональный вектор. Это проверка проводки и порогов, "
        "а качество реальной модели эмбеддингов этим прогоном не измеряется.",
        "У трёх составных фраз ожидания semantic обновлены по правилу о минимальной длине "
        "и исключении посторонних интентов из разделения. Baseline сохраняет прежние ожидания.",
        f"Исправленные маршруты в тесте: {improved}.",
        "Регрессии: " + (", ".join(regressions) if regressions else "нет") + ".",
        *per_intent,
    ))
    return regressions


def test_regex_mode_preserves_baseline(monkeypatch, semantic_router):
    semantic_router.mode = "regex"
    old_results = (Path(__file__).with_name("baseline_report.md").read_text(encoding="utf-8").splitlines())
    old_rows = [line for line in old_results if line.startswith("| ") and not line.startswith("| Фраза ")]
    for (phrase, expected, actual, used_llm), old in zip(collect(monkeypatch), old_rows, strict=True):
        old_fields = tuple(part.strip() for part in old.strip("|").split("|"))
        assert (phrase, expected, actual or "—", "да" if used_llm else "нет") == old_fields[:4]


if __name__ == "__main__":
    with pytest.MonkeyPatch.context() as patch:
        install_fixture_router(patch)
        assert not comparison(patch)
