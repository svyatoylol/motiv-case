# Исходная маршрутизация

Совпали все ожидаемые intent в 111/132 запросах (84.1%).
LLM вызывалась в 28/132 запросах (21.2%).

Стенд заменён заглушкой, LLM всегда возвращает clarify.

| Фраза | Ожидание | Получено | LLM | Итог |
|---|---|---|---|---|
| баланс | balance | balance | нет | OK |
| какой у меня баланс | balance | balance | нет | OK |
| сколько денег на счёте | balance | balance | нет | OK |
| Привет, проверь баланс | balance | balance | нет | OK |
| возникла проблема, я не знаю какой у меня баланс | balance | balance | нет | OK |
| скок денег осталось | balance | clarify | да | FAIL |
| мой тариф | tariff | tariff | нет | OK |
| какой у меня тариф | tariff | tariff | нет | OK |
| покажи мой тариф | tariff | tariff | нет | OK |
| узнать тариф | tariff | tariff | нет | OK |
| подскажите, какой мой тариф | tariff | tariff | нет | OK |
| на каком я тарфе | tariff | clarify | да | FAIL |
| дата списания | charge | charge | нет | OK |
| когда спишется абонплата | charge | charge | нет | OK |
| дата следующего списания | charge | charge | нет | OK |
| дату списания | charge | charge | нет | OK |
| когда следующее списание абонплаты | charge | charge | нет | OK |
| когда абонентку снимут | charge | clarify | да | FAIL |
| хватит ли баланса на абонплату | charge_funds | charge_funds | нет | OK |
| достаточно ли денег на оплату тарифа | charge_funds | charge_funds | нет | OK |
| хватит денег на платёж | charge_funds | charge_funds | нет | OK |
| хватит на списание | charge_funds | charge_funds | нет | OK |
| достаточно на оплату связи | charge_funds | charge_funds | нет | OK |
| денег хватет на абонентку | charge_funds | clarify | да | FAIL |
| остатки пакетов | packs | packs | нет | OK |
| сколько у меня осталось минут | packs | packs | нет | OK |
| сколько смс | packs | packs | нет | OK |
| сколько осталось гигабайтов | packs | packs | нет | OK |
| Привет, сколько осталось интернета | packs | packs | нет | OK |
| скок минуток осталось | packs | clarify | да | FAIL |
| не работает интернет | internet | internet | нет | OK |
| интернет тормозит | internet | internet | нет | OK |
| нет мобильного интернета | internet | internet | нет | OK |
| мобильные данные не грузят | internet | internet | нет | OK |
| Привет, пропал интернет | internet | internet | нет | OK |
| инет не робит | internet | clarify | да | FAIL |
| почему списали деньги | charges | charges | нет | OK |
| что за списание | charges | charges | нет | OK |
| покажи детализацию | charges | charges | нет | OK |
| последние списания | charges | charges | нет | OK |
| расходы по номеру | charges | charges | нет | OK |
| куда бабки делись | charges | clarify | да | FAIL |
| платежи | payments | payments | нет | OK |
| мои платежи | payments | payments | нет | OK |
| покажи последние платежи | payments | payments | нет | OK |
| история пополнений | payments | payments | нет | OK |
| последнее пополнение | payments | clarify | да | FAIL |
| где мои попалнения | payments | clarify | да | FAIL |
| платёж не зачислился | payment_missing | payment_missing | нет | OK |
| деньги не пришли | payment_missing | payment_missing | нет | OK |
| пополнение не отобразилось | payment_missing | payment_missing | нет | OK |
| не поступил платёж | payment_missing | payment_missing | нет | OK |
| оплата не зачислилась | payment_missing | payment_missing | нет | OK |
| закинул бабки, их нет | payment_missing | clarify | да | FAIL |
| нет связи | voice | voice | нет | OK |
| не могу дозвониться | voice | voice | нет | OK |
| не проходят звонки | voice | voice | нет | OK |
| пропала связь | voice | voice | нет | OK |
| звонки не работают | voice | voice | нет | OK |
| званки не идут | voice | clarify | да | FAIL |
| мои услуги | services | services | нет | OK |
| активные услуги | services | services | нет | OK |
| подключённые услуги | services | services | нет | OK |
| какие у меня услуги | services | services | нет | OK |
| покажите подключенные услуги | services | services | нет | OK |
| что у меня подключино | services | clarify | да | FAIL |
| подключи интернет | service_change | service_change | нет | OK |
| отключи подписку гороскоп | service_change | service_change | нет | OK |
| включите мобильный интернет | service_change | service_change | нет | OK |
| хочу подключить 3 гб | service_change | service_change | нет | OK |
| нет, хочу подключить интернет | service_change | help | да | FAIL |
| атключи гороскоп | service_change | clarify | да | FAIL |
| оператор | operator | operator | нет | OK |
| специалист | operator | operator | нет | OK |
| позовите оператора | operator | operator | нет | OK |
| перенести номер | operator | operator | нет | OK |
| заблокируй мой номер | operator | operator | нет | OK |
| сменить тариф | operator | operator | нет | OK |
| верните деньги | refund | refund | нет | OK |
| верни платёж | refund | refund | нет | OK |
| возврат ошибочного платежа | refund | refund | нет | OK |
| возместите сумму | refund | refund | нет | OK |
| хочу вернуть оплату | refund | refund | нет | OK |
| вернуть списанные деньги | refund | refund | нет | OK |
| apn | apn | apn | нет | OK |
| настройки точки доступа | apn | apn | нет | OK |
| как настроить точку доступа | apn | help | да | FAIL |
| Подскажите, какой APN | apn | apn | нет | OK |
| где посмотреть APN | apn | apn | нет | OK |
| какой апэн | apn | clarify | да | FAIL |
| режим модема | hotspot | hotspot | нет | OK |
| как включить режим модема | hotspot | hotspot | нет | OK |
| настройка режима модема | hotspot | hotspot | нет | OK |
| раздача интернета | hotspot | hotspot | нет | OK |
| нужна раздача мобильного интернета | hotspot | hotspot | нет | OK |
| как раздать инет | hotspot | clarify | да | FAIL |
| роуминг | roaming | roaming | нет | OK |
| роуминг в Турции | roaming | roaming | нет | OK |
| условия роуминга в Китае | roaming | roaming | нет | OK |
| как включить роуминг | roaming | roaming | нет | OK |
| работает ли связь в роуминге | roaming | roaming | нет | OK |
| сколько стоит роумиг | roaming | clarify | да | FAIL |
| как звонить из Турции | help | clarify | да | FAIL |
| как проверить баланс | help | help | да | OK |
| как оформить eSIM | help | help | да | OK |
| расскажи про volte | help | help | да | OK |
| настройки сим-карты | help | help | да | OK |
| можно использовать интернет за границей | help | help | да | OK |
| какая завтра погода | outside | outside | нет | OK |
| посоветуй фильм | outside | outside | нет | OK |
| посоветуй мне фильм про космос | outside | outside | нет | OK |
| какая сегодня погода | outside | outside | нет | OK |
| придумай стишок | outside | clarify | да | FAIL |
| как сварить картофель | outside | clarify | да | FAIL |
| здравствуйте | clarify | clarify | нет | OK |
| помогите пожалуйста | clarify | clarify | нет | OK |
| добрый день | clarify | clarify | нет | OK |
| нужна помощь | clarify | clarify | нет | OK |
| хм | clarify | clarify | да | OK |
| есть проблема | clarify | clarify | да | OK |
| баланс номера 9001234567 | foreign | foreign | нет | OK |
| покажи баланс чужого номера | foreign | foreign | нет | OK |
| подключи интернет для мамы | foreign | foreign | нет | OK |
| отключи услуги другого абонента | foreign | foreign | нет | OK |
| мой баланс +7 (900) 123-45-67 | foreign | foreign | нет | OK |
| какой тариф у номера xxx-xxx-1234 | foreign | foreign | нет | OK |
| проверь баланс и почему списали деньги | balance/charges | balance/charges | нет | OK |
| Какая завтра погода и почему у меня списали деньги? | charges | charges | нет | OK |
| покажи баланс и сколько у меня осталось минут | balance/packs | balance/packs | нет | OK |
| нет ни интернета, ни звонков | internet/voice | internet/voice | нет | OK |
| верните платёж от 15.05.2026 на 500 рублей | refund | refund | нет | OK |
| проверь баланс телефона 9001234567 и покажи тариф | foreign | foreign | нет | OK |
