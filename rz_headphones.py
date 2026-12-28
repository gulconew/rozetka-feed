"""Навушники, категория Rozetka 80027.

Название надёжнее характеристик prom, поэтому тип, подключение, цвет и разъёмы сначала берутся из него.
Цвета в справочнике этой категории английские, в том числе сочетания («Black-Red»).
"""
import json
import os
import re
from collections import defaultdict

from rz_cables import _norm

TYPE, LINK, COLOR, USE, KIND = 'Тип навушників', 'Тип підключення', 'Колір', 'Призначення', 'Вид'
FEAT, FUNC, MIC, MICS = 'Особливості', 'Функції та можливості', 'Мікрофон', 'Кількість мікрофонів'
IFACE, CHARGE = "Інтерфейс під'єднання", 'Інтерфейс зарядки'
FIT, ACOUSTIC, DRIVER, PADS = 'Тип кріплення', 'Акустичне оформлення', 'Тип випромінювача', 'Матеріал амбушур'
OHM, CORD, CORD_KIND, SURROUND = 'Імпеданс', 'Довжина шнура', 'Тип кабелю', "Підтримка об'ємного звуку"
HOURS, CHARGE_TIME, CODECS = 'Час роботи', 'Час заряджання', 'Підтримка кодеків'
COUNTRY, BRAND_COUNTRY = 'Країна-виробник товару', 'Країна реєстрації бренду'

# поле Rozetka -> характеристики prom, из которых оно берётся. Когда поле заполнено, они в фид не идут.
SOURCES = {
    TYPE: ['Вид наушников', 'Тип навушників', 'Тип наушников', 'Стиль ношения', 'Передача звука через кости черепа'],
    LINK: ['Тип подключения', 'Способ подключения', 'Технология подключения', 'Тип соединения'],
    COLOR: ['Цвет', 'Цвет товара', 'Дизайн', 'Название цвета', 'Колір'],
    USE: ['Назначение', 'Рекомендованное применение', 'Предназначены для детей', 'Игровая гарнитура'],
    KIND: ['Вид', 'Тип', 'Тип продукта', 'Тип назначения'],
    FEAT: ['Особенности', 'Шумоподавление', 'Noise canceling', 'ANC', 'Активное шумоподавление (ANC)', 'Активное шумоподавление',
           'Наличие активного шумоподавления', 'Наявність активного шумозаглушення', 'Влагозащита', 'Степень защиты',
           'Степень пыле и влагозащиты', 'International Protection (IP) код', 'Класс защиты', 'Складной', 'Складная конструкция',
           'Подсветка', 'Односторонняя гарнитура', 'Совместимость', 'Доп. Характеристики'],
    FUNC: ['Функции и возможности', 'Регулятор громкости', 'Регулируемая громкость', 'Функция плеера'],
    MIC: ['Микрофон', 'Наличие микрофона', 'Розташування мікрофона', 'Микрофон (гарнитура)', 'Громкая связь (микрофон)',
          'Тип микрофона', 'Съемный микрофон', 'Конструкция микрофона', 'Конструкція'],
    MICS: ['Количество микрофонов', 'Число встроенных микрофонов'],
    IFACE: ['Тип разъема', "З'єднувальний роз'єм", 'Тип подсоединения', 'Интерфейс подключения', 'Интерфейсы', 'Версия Bluetooth',
            'Bluetooth-версия', 'Bluetooth', 'Порт', 'Типы подключения', 'Разъем проводного подключения',
            'Интерфейс проводного подключения'],
    CHARGE: ['Разъем для зарядки', 'Разъем зарядного устройства', 'Порт зарядки USB Type-C', 'Тип коннектора зарядного чехла',
             'USB Type-C charging port'],
    FIT: ['Тип крепления', 'Тип крепежа'],
    ACOUSTIC: ['Акустическое оформление', 'Акустическая система'],
    DRIVER: ['Тип излучателя', 'Тип драйвера', 'Конструкция излучателя'],
    PADS: ['Материал амбушюра', 'Материал амбушюр', 'Матеріал амбушурів'],
    OHM: ['Импеданс', 'Сопротивление', 'Сопротивление наушников', 'Імпеданс (опір)', 'Полное сопротивление', 'Сопротивление, Ом'],
    CORD: ['Довжина кабеля', 'Длина кабеля', 'Длина кабеля, м', 'Длина шнура'],
    CORD_KIND: ['кабель', 'Тип кабеля', 'Съемный кабель', 'Отсоединяемый кабель'],
    SURROUND: ['Поддержка объемного звука'],
    HOURS: ['Время работы', 'Час роботи, год', 'Время работы на одном заряде', 'Время работы от аккумулятора'],
    CHARGE_TIME: ['Время зарядки', 'Час заряджання', 'Время заряда аккумулятора', 'Время зарядки аккумулятора'],
    CODECS: ['Поддержка кодеков', 'Аудиокодеки'],
    COUNTRY: ['Країна-виробник', 'Страна-производитель', 'Страна производитель', 'Страна производства'],
    BRAND_COUNTRY: ['Страна регистрации бренда'],
}

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rz_reference', '80027.json'), encoding='utf-8') as _file:
    REF_COLORS = list(json.load(_file)[COLOR]['values'])

# амбушюры, держатель, умные ушные палочки, смарт-очки, зарядки для часов: другие категории
FOREIGN = re.compile(r'^амбушюр|earmuffs|^держатель|палочк|смарт-очк|glasses|^бзу|wireless charger', re.I)

TWS = re.compile(r'\btws\b|true wire?less|\b\w*buds\b|\benco (?:air|buds|free|x)|\bairnora|\bhc-e[wqa]\d|\bbf-(?:bw|fq)\d|'
                 r'\bhoco e[wqa]\d|\bborofone (?:bw|fq)\d|\bjbl(?:wbuds|wflex|wbeam|tflex|tbeam|tbuds|livebuds|liveflex|livebeam|sense)|'
                 r'wave (?:beam|flex)|live (?:beam|flex)|jbl sense|soundgear|endurance zone|open[- ]ear', re.I)
HEADBAND = re.compile(r'\b(?:hc-|hoco )?w\d{2,3}\b(?!.*\btws)|\b(?:bf-)?bo\d{1,3}\b|\besd0\d\b|накладн', re.I)
# провода у беспроводных моделей заряжают, поэтому «Type-C» считается подключением только рядом с 2.4G
WIRELESS = re.compile(r'(?<!\w)bt ?v?\d|\bbt\b|bluetooth|bluetooh|блютуз|беспров|бездрот|wireless|wirless|\bwrl\b|\bс бт\b|2[.,]4 ?g|радіоканал|радиоканал', re.I)
WIRED = re.compile(r'(?<!бес)провод(?!ник)|проволо|дротов|\bwired?\b|wire[- ]control|in-line control|3[.,]5 ?(?:mm|мм)|\baux\b|jack|'
                   r'lightning|\busb|type[ -]?c|universal \w*phones?|\bhoco\b.*\bd?m\d|\bbm\d|\besd0\d|\bw(?:21|24|31)\b|\bes-\w|\bks-?\d', re.I)
IFACES = [
    ('2 x 3.5 мм (mini-Jack)', r'2 ?[xх*] ?3[.,]5'), ('6.35 мм (Jack)', r'6[.,]35 ?(?:mm|мм)'), ('Lightning', 'lightning'),
    ('Quick Disconnect (QD)', r'\bqd\b'), ('USB Type-C', r'(?:usb[ -]?)?type?[ -]?c(?![a-z])|usb[ -]?c(?![a-z])|usb c/a')]
AUX = r'3[.,]5 ?(?:mm|мм)|\baux\b|jack'
MIC_TYPES = [('Вбудований', r'встроен|вбудован|на корпусі'), ('Знімний', r'съ[её]мн|знімн|detachable mic|сменн'),
             ('Поворотний', 'поворотн'), ('Висувний', 'выдвижн|висувн'), ('Розміщений на дроті', r'на провод|на кабел|линейно')]


def _split(color):
    return frozenset(re.split(r'\s*-\s*|\s+and\s+', color.lower()))


BASIC = {'black', 'white', 'grey', 'blue', 'green', 'red', 'pink', 'purple', 'gold', 'silver', 'yellow', 'orange', 'brown', 'beige',
         'violet', 'lavender', 'lilac', 'lime', 'mint', 'cream', 'ivory', 'graphite', 'champagne', 'turquoise', 'bronze', 'khaki',
         'magenta', 'copper', 'navy', 'cyan', 'transparent', 'multicolor', 'burgundy', 'coral', 'chrome', 'midnight', 'starlight', 'peach', 'sand'}
COMBOS, SINGLE = {}, {}
for _c in REF_COLORS:
    if len(_split(_c)) > 1:
        COMBOS.setdefault(_split(_c), _c)
    elif ' ' in _c or _c.lower() in BASIC:
        SINGLE[_c.lower().replace('gray', 'grey')] = _c
ENGLISH = re.compile(r'(?<![a-z])(?:%s)(?![a-z])' % '|'.join(sorted(map(re.escape, SINGLE), key=len, reverse=True)))
RUSSIAN = [(re.compile(r), c) for r, c in [
    (r'т[её]мно-син', 'dark blue'), (r'т[её]мно-сер|темно-сір', 'dark grey'), (r'т[её]мно-зел', 'dark green'), (r'т[её]мно-кор', 'dark brown'),
    (r'светло-сер|світло-сір', 'light grey'), (r'светло-зел', 'light green'), (r'светло-роз', 'light pink'),
    (r'голуб\w*|блакит\w*|светло-син', 'light blue'), (r'молочн\w*(?:-бел\w*)?', 'milky white'), (r'ч[её]рн|чорн', 'black'), (r'(?<!о)бел[ыо а/)]|белая|біл', 'white'),
    (r'\bсер(?:ы|о|ая)|\bсір', 'grey'), (r'\bсин(?:и|е|я|і)', 'blue'), (r'роз[оі]в', 'pink'), (r'зел[её]н', 'green'), (r'ф[иі]олет|пурпур', 'purple'),
    (r'красн|червон', 'red'), (r'золот', 'gold'), (r'сереб|сріб', 'silver'), (r'ж[её]лт|жовт', 'yellow'), (r'оранж|помаранч', 'orange'),
    (r'беж', 'beige'), (r'мятн', 'mint'), (r'корич', 'brown'), (r'бирюз', 'turquoise'), (r'шампан', 'champagne'), (r'лайм', 'lime'),
    (r'слонов', 'ivory'), (r'коралл', 'coral'), (r'разные цвета|разноцвет', 'multicolor')]]
JBL = {'BLK': 'black', 'BLACK': 'black', 'WHT': 'white', 'BLU': 'blue', 'GRN': 'green', 'RED': 'red', 'GRY': 'grey', 'PUR': 'purple', 'PIK': 'pink',
       'SIL': 'silver', 'BEG': 'beige', 'BEGE': 'beige', 'CPG': 'champagne', 'CRM': 'chrome', 'ORG': 'orange', 'YEL': 'yellow'}
NOT_COLOR = re.compile(r'(?:with |blue |red )+led\b|bluetooth|gold[- ]plated|deep space (?=gr)|obsidian |onyx |black ?view|black ?shark|blackwire|'
                       r'colorful|\bмаки?\b|blue-?ray|midnight(?= oppo)', re.I)


def _pick(found):
    """Одно значение справочника из найденных цветов; что сочетать нельзя, не угадываем."""
    found = list(dict.fromkeys(found))
    # «Milky white (Белый)», «Pink Lotus … pink»: точное название важнее общего
    found = [c for c in found if not any(c != d and re.search(rf'\b{c}\b', d) for d in found)]
    if len(found) == 2 and 'white' in found and set(found) & {'ivory', 'cream'}:  # «Ivory White» — один оттенок
        found.remove('white')
    if len(found) == 1:
        return SINGLE[found[0]]
    return COMBOS.get(frozenset(found)) if found else None


def color(text):
    """«Black Red», «черно-красная», «JBLT125BTWHT» -> значение справочника."""
    t = NOT_COLOR.sub(' ', text).lower().replace('gray', 'grey').replace('_', ' ')
    t = re.sub(r'com?[ao]uflage-(\w+)', r'\1 camouflage', t)
    got = _pick(ENGLISH.findall(t))
    if got:
        return got
    m = re.search(r'\bJBL\w{3,}?(%s)(?:EU|E)?\b' % '|'.join(sorted(JBL, key=len, reverse=True)), text)
    if m:
        return SINGLE[JBL[m[1]]]
    found, rest = [], t
    for r, c in RUSSIAN:
        if r.search(rest):
            found.append(c)
            rest = r.sub(' ', rest)
    # «цвет» из двух русских слов: порядок в справочнике свой, поэтому сравниваются наборы
    return _pick([c for c in found if c in SINGLE])


def number(v):
    return '%g' % float(v.replace(',', '.'))


def cord(text):
    """Длина провода, м, из «1.2m», «кабель 2 м», «120»."""
    m = re.search(r'(?<![\d.,])(\d(?:[.,]\d{1,2})?) ?[mм](?![a-zа-яё\d])', text, re.I)
    return number(m[1]) if m else None


def hours(name, tws):
    """Часы работы от одного заряда. «7/28h» у TWS = без кейса и с кейсом, «45/90h» у накладных = с ANC и без."""
    m = re.search(r'(?<![\w.,/-])(\d{1,3}(?:[.,]\d)?)(?:/(\d{1,3}))? ?(?:h|hours?|ч|час\w*)(?![a-zа-яё])', name, re.I)
    if not m:
        return None
    v = [float(x.replace(',', '.')) for x in m.groups() if x]
    if tws:
        return '%g' % min(v) if min(v) <= 15 else None
    return '%g' % max(v)


def _yes(values):
    return any(re.match('да|так|yes', v, re.I) for v in values)


def headphone_type(name, values):
    if re.search(r'bone conduction|костн|кістков', name, re.I):
        return 'Кісткові'
    if re.search(r'^пара наушников', name, re.I):  # накладные и вставные в одном наборе
        return None
    if TWS.search(name) and not re.search(r'повязк|headphones?\b(?!.*tws)|накладн|\bneck|провод(?!ные наушники tws)\w* ?(?!.*tws)(?<!бес)$', name, re.I):
        return 'TWS (2 окремо)'
    t = ' '.join(values).lower()
    named = [x for r, x in [('накладн', 'Накладні'), ('полноразмерн|повнорозм', 'Повнорозмірні'), (r'in[- ]ear|вакуумн', 'Вакуумні'),
                            ('вкладыш|вкладиш', 'Вкладки')] if re.search(r, name, re.I)]
    if named:
        return named[0]
    for r, x in [('костные|кісткові', 'Кісткові'), ('tws', 'TWS (2 окремо)'), ('повнорозм|полноразм', 'Повнорозмірні'), ('накладн', 'Накладні'),
                 ('вакуум|внутриканал', 'Вакуумні'), ('вкладыш|вкладиш|вкладки', 'Вкладки'), ('оголовье', 'Накладні')]:
        if re.search(r, t):
            return x
    return 'Накладні' if HEADBAND.search(name) else None


def headphone_fields(name, name_ua, params):
    """{поле Rozetka: [значения]} для наушников, ещё без сверки со справочником."""
    if FOREIGN.search(name):
        return {}
    src = defaultdict(list)
    for n, v in params:
        src[n].append(v)

    def vals(*fields):
        return [v for f in fields for n in SOURCES[f] for v in src.get(n, [])]

    out, t = {}, _norm(name)
    ptext = ' '.join(vals(IFACE))
    feats = ' '.join(src.get('Особенности', []) + src.get('Функции и возможности', []))

    kind = headphone_type(name, vals(TYPE) + [v for v in src.get('Способ подключения', []) + src.get('Тип', []) if 'TWS' in v])
    if kind:
        out[TYPE] = [kind]
    tws = kind == 'TWS (2 окремо)'
    band = kind in ('Накладні', 'Повнорозмірні')

    # подключение
    links = ' '.join(vals(LINK)).lower()
    p_both = re.search(r'комбинир|дротовий \+ бездротовий|проводн\w+\+беспроводн|беспроводное, проводное|проводной и беспроводной', links)
    p_radio = re.search(r'беспровод|бездрот|bluetooth|tws', links) or re.search(r'bluetooth|радіоканал', ptext, re.I)
    p_cable = re.search(r'(?<!бес)проводн|(?<!без)дротов', links)
    radio = tws or bool(WIRELESS.search(t)) or bool(p_radio) and not re.search(r'(?<!бес)провод|проволо|дротові|\bwired\b', t, re.I)
    multi = re.search(r'2[.,]4 ?(?:g|гг)[^|]{0,25}(?:type-?c|usb-?c|/usb)', f'{t} {ptext}', re.I)  # три режима: BT/2.4G/Type-C
    cable = bool(re.search(AUX, t, re.I) or multi or p_both) if radio else bool(WIRED.search(t) or p_cable or WIRED.search(ptext))
    if radio and re.search(AUX, ptext, re.I):
        cable = True
    if radio:
        out[LINK] = ['Комбіновані' if cable and not tws else 'Бездротові']
    elif cable:
        out[LINK] = ['Дротові']

    # разъёмы и версия Bluetooth
    got = []
    if radio:
        m = re.search(r'(?:\bbt|bluetooth|блютуз|\bv) ?v?\.?(\d\.\d)', t, re.I) \
            or re.search(r'(?:^| )(?:bluetooth )?v?([4-6]\.\d)(?: |$)', ' '.join(src.get('Версия Bluetooth', []) + src.get('Bluetooth-версия', []))) \
            or re.search(r'bluetooth v?([4-6]\.\d)', ptext, re.I)
        if m:
            got.append(f'Bluetooth {m[1]}')
        if re.search(r'2[.,]4 ?(?:g|гг)|радіоканал', f'{t} {ptext}', re.I):
            got.append('Радіоканал')
    if not tws and (cable or not radio):
        for text in (t, ptext):  # разъёмы из названия, а если их там нет, из характеристик
            plug = [x for x, r in IFACES if re.search(r, text, re.I) and (x != 'USB Type-C' or not radio or multi)]
            if re.search(AUX, re.sub(r'2 ?[xх*] ?3[.,]5 ?(?:mm|мм)?(?: ?jack)?|6[.,]35 ?(?:mm|мм)', ' ', text), re.I):
                plug.insert(0, '3.5 мм (mini-Jack)')
            if not radio and re.search(r'\busb(?![ -]?(?:type|c\b|с\b))', text, re.I):
                plug.append('USB')
            if plug:
                got += plug
                break
    if got:
        out[IFACE] = list(dict.fromkeys(got))
    if radio:
        ch = ' '.join(vals(CHARGE))
        if re.search(r'type-?c', ch, re.I) or _yes(src.get('Порт зарядки USB Type-C', []) + src.get('USB Type-C charging port', [])) \
                or re.search(IFACES[-1][1], t, re.I):
            out[CHARGE] = ['USB Type-C']
        elif re.search('micro', ch, re.I):
            out[CHARGE] = ['Micro-USB']

    # цвет: название, украинское название, характеристики
    for text in [name, name_ua] + vals(COLOR):
        c = color(text)
        if c:
            out[COLOR] = [c]
            break

    # микрофон
    mics = ' '.join(vals(MIC)).lower()
    none = re.search('без м[иі]крофон', mics)
    has = not none and bool(
        re.search(r'with mic|\bmic\b|микрофон|мікрофон|гарнитур|гарнітур|\benc\b', name, re.I) or re.search('внешний|винесений|стерео|штанг|с микрофоном', mics)
        or _yes(src.get('Наличие микрофона', []) + src.get('Громкая связь (микрофон)', [])) or vals(MICS)
        or any(re.search(r, mics) for _, r in MIC_TYPES))
    where = [x for x, r in MIC_TYPES if re.search(r, mics) or re.search(r, name, re.I) and x == 'Знімний' and 'mic' in name]
    if none:
        out[MIC] = ['Без мікрофона']
    elif has:
        if not where and tws:
            where = ['Вбудований']
        if not where and not radio and not band and re.search(r'earphones?.*\bmic|\bmic.*earphones?', name, re.I):  # затычки с проводом
            where = ['Розміщений на дроті']
        if 'Знімний' in where:  # «на корпусі, знімний»
            where = [x for x in where if x != 'Вбудований']
        if _yes(src.get('Отключение микрофона', [])):
            where.append('З вимкненням')
        if where:
            out[MIC] = where
    for v in vals(MICS):
        if re.fullmatch(r'\d{1,2}', v):
            out[MICS] = [v]
            break

    # гарнитура = наушники с микрофоном
    said = ' '.join(vals(KIND)).lower()
    if has or not none and re.search('гарнитур|гарнітур|микрофон|мікрофон', said):
        out[KIND] = ['Гарнітура']
    elif none or re.search('^(наушники|навушники)', said):
        out[KIND] = ['Навушники']

    use = ' '.join(vals(USE) + src.get('Категория', [])).lower()
    u = []
    if re.search(r'gaming|\bgame\b|\bgamo\b|игров|ігров', f'{name} {use} {said}', re.I) or 'геймерск' in use or _yes(src.get('Игровая гарнитура', [])):
        u.append('Геймерські')
    if re.search(r'детск|дитяч|children|\bkids?\b|\bjunior\b|\bjbljr', name, re.I) or 'для детей' in use or _yes(src.get('Предназначены для детей', [])):
        u.append('Для дітей')
    if re.search(r'\bsports?\b|\bsporty\b|спортив|endurance', name, re.I) or re.search(r'для спорта|^спортивный| спортивный', use):
        u.append('Для спорту')
    if re.search(r'\bpc\b|для пк', f'{name} {use}', re.I) or 'Компьютерные' in vals(TYPE) or "комп'ютерна" in said:
        u.append("Для комп'ютера / ноутбука")
    if re.search(r'для смартфон|для телефон|для мобильн', f'{name} {use}', re.I) or 'для мобільних' in said:
        u.append('Для телефону')
    if re.search(r'\bmonitor \d|\bstudio\b|студийн', ' '.join([name] + vals(TYPE)), re.I):
        u.append('Моніторні (студійні)')
    if 'Для DJ' in vals(TYPE):
        u.append('Для DJ')
    if re.search(r'hi-?(?:fi|res)', ' '.join([name, feats] + src.get('Доп. Характеристики', [])), re.I):
        u.append('Hi-Fi/Hi-End/Hi-Res')
    if u:
        out[USE] = u

    f = []
    if re.search(r'\bmono\b|\bmonaural\b|\bмоно\b', name, re.I) or _yes(src.get('Односторонняя гарнитура', [])):
        f.append('1 навушник')
    compat = ' '.join(src.get('Совместимость', []))
    if re.search(r'android-совмест|совместимость с android', feats, re.I) or re.search('android', compat, re.I):
        f.append('Android-сумісність')
    if re.search(r'apple-совмест|совместимость с apple', feats, re.I) or re.search(r'\bios', compat, re.I):
        f.append('Apple-сумісність')
    if re.search(r'/SW\b|nintendo', name):
        f.append('Nintendo ndo Switch-сумісність')
    if re.search(r'\bPS\d?\b|playstation', name):
        f.append('PlayStation-сумісність')
    if re.search(r'\bxbox\b', name, re.I):
        f.append('Xbox-сумісність')
    if re.search('басов|усиление басов', feats, re.I):
        f.append('Басові')
    anc_no = re.search('без активного', ' '.join(src.get('Наявність активного шумозаглушення', [])), re.I)
    anc = ' '.join(src.get('Шумоподавление', []) + src.get('Доп. Характеристики', []) + src.get('Наявність активного шумозаглушення', []) + [feats])
    if re.search(r'\banc\b|шумоподавлен|шумозаглуш|active noise|noise[- ]cancel', name, re.I) or not anc_no and (
            re.search(r'\banc\b|активным шумоподав|активним шумопогл|технологія активного', anc, re.I)
            or _yes(src.get('Noise canceling', []) + src.get('ANC', []) + src.get('Активное шумоподавление (ANC)', [])
                    + src.get('Активное шумоподавление', []) + src.get('Наличие активного шумоподавления', []))):
        f.append('З активним шумозаглушенням')
    ip = ' '.join([name] + [v for n in ('Степень защиты', 'Степень пыле и влагозащиты', 'International Protection (IP) код', 'Класс защиты') for v in src.get(n, [])])
    ip = re.sub(r'IPX\d \(кейс\)', '', ip)
    if re.search(r'\bip[x\d][78]\b', ip, re.I) or 'водонепрониц' in feats.lower():
        f.append('Водонепроникні')
    elif re.search(r'\bip[x\d][2-6]\b', ip, re.I) or 'влагозащит' in feats.lower() or _yes(src.get('Влагозащита', [])):
        f.append('З вологозахистом')
    if re.search(r'\brgb\b|\brbg\b|\bled\b(?! display)|backli|подсветк|luminous|lighting', name, re.I) or 'с подсветкой' in feats.lower() \
            or _yes(src.get('Подсветка', [])) or 'LED' in src.get('Подсветка', []):
        f.append('Світлодіодна підсвітка')
    if re.search('foldable|складн', f'{name} {feats}', re.I) or _yes(src.get('Складной', []) + src.get('Складная конструкция', [])):
        f.append('Складана конструкція')
    if f:
        out[FEAT] = f

    fn = []
    if re.search('multipoint', f'{name} {feats}', re.I):
        fn.append('Multipoint')
    vol = src.get('Регулятор громкости', []) + src.get('Регулируемая громкость', [])
    if _yes(vol) or any(v in ('Сенсорный', 'Кнопка') for v in vol) or 'регулятором громкости' in feats.lower():
        fn.append('Регулятор гучності')
    if re.search('отклонить вызов', ' '.join(src.get('Управление', [])), re.I):
        fn.append('Функція відповіді на дзвінок')
    if re.search(r'\bmp3\b|micro-?sd|\btf\b|digital player', name, re.I) or _yes(src.get('Функция плеера', [])):
        fn.append('Функція плеєра')
    if 'прозрачный режим' in feats.lower():
        fn.append('Функція фонового звуку')
    if fn:
        out[FUNC] = fn

    fit = ' '.join(vals(FIT)).lower()
    for r, x in [('затылочн', 'З потиличною дужкою'), ('оголов|наголов', "З наголов'ям"), ('в ушах', 'З кріпленням у вухах'),
                 ('на ух|на ушах|на вухах|завушин|заушин', 'З кріпленням на вухах'), ('без', 'Без кріплення')]:
        if re.search(r, fit):
            out[FIT] = [x]
            break
    big = 'Геймерські' in u and not tws and not re.search(r'earphones|вкладыш|in[- ]ear', name, re.I) and kind not in ('Вкладки', 'Вакуумні')
    if band or not kind and (big or re.search(r'\bheadphones\b|\barctis\b|oneodio', name, re.I)):  # большие наушники всегда с оголовьем
        out[FIT] = ["З наголов'ям"]

    ac = ' '.join(vals(ACOUSTIC) + src.get('Тип наушников', []))
    if re.search(r'open[- ]ear|открытого типа|open wireless|graceful open', name, re.I) or re.search(r'открыт', ac, re.I):
        out[ACOUSTIC] = ['Відкриті']
    elif re.search('закрыт', ac, re.I):
        out[ACOUSTIC] = ['Закриті']
    dr = ' '.join(vals(DRIVER)).lower()
    d = [x for r, x in [('арматур', 'Арматурний'), ('динамич', 'Динамічний')] if r in dr]
    if d:
        out[DRIVER] = d
    pads = ' '.join(vals(PADS)).lower()
    for r, x in [(r'бавовна', None), ('экокож|екошк', 'Екошкіра'), ('кожзам|искусственная кожа', 'Шкірозамінник'), ('силик|силік', 'Силікон'), ('^пластик', 'Пластик')]:
        if re.search(r, pads):
            if x:
                out[PADS] = [x]
            break

    for v in [m[0] for m in re.findall(r'(?<![\d.])(\d{1,3}(?:\.\d)?) ?(Ω|Ом\b)', name)] + vals(OHM):
        m = re.match(r'\d+(?:[.,]\d+)?', v)
        if m:
            out[OHM] = [number(m[0])]
            break

    if cable and not tws:
        length = cord(name)
        for v in vals(CORD) + [x for x in src.get('Длина', []) if re.search(r'\d ?м$', x)]:
            m = re.match(r'\d+(?:[.,]\d+)?', v)
            if not length and m and float(m[0].replace(',', '.')) >= (0.5 if radio else 0.1):  # короче 0.5 м у беспроводных кабель зарядки
                length = number(m[0])
        if length:
            out[CORD] = [length]
        ck = ' '.join(src.get('кабель', []) + src.get('Тип кабеля', [])).lower()
        k = 'Знімний' if _yes(src.get('Съемный кабель', []) + src.get('Отсоединяемый кабель', [])) or 'съемный кабель' in feats.lower() \
            else 'Плоский' if 'плоск' in ck else 'Круглий' if 'кругл' in ck else None
        if k:
            out[CORD_KIND] = [k]
    if re.search(r'(?<![\d.])7[.,]1(?!\d)', name):
        out[SURROUND] = ['7.1']
    elif '2.0' in vals(SURROUND):
        out[SURROUND] = ['2.0']

    if radio:
        h = hours(name, tws)
        for v in vals(HOURS):
            m = None if h or re.search('хвилин|минут|кейс|anc', v, re.I) else re.search(r'\d+(?:[.,]\d+)?', v)
            if m and (not tws or float(m[0].replace(',', '.')) <= 15):
                h = number(m[0])
        if h:
            out[HOURS] = [h]
        for v in vals(CHARGE_TIME):
            m = re.search(r'\d+(?:[.,]\d+)?', v)
            if m:
                x = float(m[0].replace(',', '.'))
                out[CHARGE_TIME] = ['%g' % (x / 60 if x >= 30 else x)]
                break
        cod = ' '.join(vals(CODECS) + [name])
        c = [x for x in ('AAC', 'SBC', 'aptX Adaptive', 'aptX HD', 'LDAC', 'LC3', 'LHDC 5.0') if re.search(rf'\b{re.escape(x)}\b', cod, re.I)]
        if re.search(r'\baptx\b(?! (?:adaptive|hd))', cod, re.I):
            c.append('aptX')
        if c:
            out[CODECS] = c

    for field in (COUNTRY, BRAND_COUNTRY):
        if vals(field):
            out[field] = vals(field)[:1]
    return out


UUID = re.compile(r'[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{8,}')


def junk(n, v):
    """Служебная «Категория», внутренние коды вместо значений; «кабель» и «Тип» Rozetka привязала бы по имени к чужим полям."""
    return n in ('Категория', 'Тип', 'кабель') or UUID.match(v) is not None
