"""Повербанки, категория Rozetka 387969 «Універсальні мобільні батареї».

Название надёжнее характеристик prom (там бывают лишние нули и пустые заготовки), поэтому оно проверяется первым.
"""
import re
from collections import defaultdict

from rz_cables import COLORS as BASE_COLORS, _norm

CAPACITY, WATT, CELL, COLOR = 'Ємність батареї', 'Максимальна вихідна потужність', 'Тип акумуляторів', 'Колір'
FEAT, FUNC, BUILTIN = 'Особливості', 'Функції заряджання', 'Тип вбудованого кабелю'
AMP, INDICATOR, SLOTS = 'Вихідна сила струму', 'Індикація', 'Кількість слотів для заряджання'
PORTS_A, PORTS_C = 'Кількість портів USB Type A', 'Кількість портів USB Type C'
OUTPUTS, INPUTS = 'Вихідні інтерфейси', 'Вхідні інтерфейси'
COMPAT, APPLE = 'Сумісність', 'Сумісність із Apple'
COUNTRY, BRAND_COUNTRY = 'Країна-виробник товару', 'Країна реєстрації бренду'

# поле Rozetka -> характеристики prom, из которых оно берётся. Когда поле заполнено, они в фид не идут.
SOURCES = {
    CAPACITY: ['Емкость аккумулятора', 'Ёмкость', 'Емкость', 'Емкость батареи', 'Ємність акумулятора', 'Ємність, mAh',
               'Емкость повербанка', 'Ємність, Ah'],
    WATT: ['Максимальная мощность W', 'Максимальная мощность, Вт', 'Выходная мощность', 'Мощность (W)', 'Мощность, Вт',
           'Загальна потужність', 'Мощность', 'Максимальная мощность', 'Общая выходная мощность'],
    CELL: ['Тип аккумулятора', 'Аккумулятор', 'Тип батареи'],
    COLOR: ['Цвет', 'Цвет корпуса', 'Цвет товара', 'Колір'],
    FEAT: ['Особенности', 'Дополнительные функции', 'Фонарь', 'Фонарик'],
    FUNC: ['Функции зарядки', 'Функції зарядки', 'Быстрая зарядка', 'Быстрая зарядка 1', 'Быстрая зарядка 2',
           'Протоколы быстрой зарядки', 'Протоколи заряджання', 'Технология быстрой зарядки', 'Зарядка по технологии QI',
           'Беспроводная зарядка', 'Тип беспроводной зарядки', 'Тип зарядки (выходной ток)', 'Сквозная зарядка',
           'Стандарт беспроводной зарядки', 'Функция беспроводной зарядки', 'Быстрая зарядка QC|PD'],
    BUILTIN: ['Встроенный кабель', 'Встроенные кабели'],
    AMP: ['Выходной ток', 'Сила тока (А)', 'Выходная сила тока'],
    INDICATOR: ['Индикация', 'Показатель заряда', 'Дисплей', 'Индикация заряда', 'Індикатор'],
    SLOTS: ['Количество интерфейсов для зарядки устройств', 'Количество заряжаемых устройств',
            'Кількість пристроїв для одночасної зарядки', 'Количество устройств для одновременной зарядки'],
    PORTS_A: ['USB для зарядки', 'Количество выходов USB A'],
    PORTS_C: ['Количество USB портов С-типа', 'Количество портов USB Type-C'],
    OUTPUTS: ['Выходные интерфейсы', 'Разъёмы Выход', 'Выходной разъем', 'Выходы', "Тип роз'єму виходу"],
    INPUTS: ['Вхідні інтерфейси', 'Входные интерфейсы', 'Входной разъем', 'Входы', "Тип роз'єму входу", 'Входной интерфейс'],
    COMPAT: ['Назначение', 'Совместимость'],
    APPLE: [],
    COUNTRY: ['Країна-виробник', 'Страна-производитель', 'Страна производитель', 'Страна производства'],
    BRAND_COUNTRY: ['Страна регистрации бренда'],
}

FOREIGN = re.compile(r'jump ?starter|пусков|пускоза', re.I)  # пусковые устройства для авто: другая категория
COLORS = [(re.compile(r, re.I), c) for r, c in [
    ('антрацит|anthracite', 'Антрацит'), ('слив', 'Сливовий'), ('пурпур', 'Пурпуровий'), ('титан', 'Титановий')]] + BASE_COLORS

A, C, L, MICRO, DC = 'USB Type A', 'USB Type C', 'Lightning', 'Micro-USB', "DC-роз'єм"
R_C = r'(?:usb[ -]?)?type?[ -]?c(?![a-z])|usb[ -]?c(?![a-z])'
R_A = r'usb[ -]?(?:type[ -]?)?a(?![a-z])'
KINDS = [(C, R_C), (A, R_A), (L, r'lightning|(?<!\w)ip(?!\w)'), (MICRO, r'micro[ -]?usb|usb[ -]?micro|\bmicro\b')]
CABLE = r'(?:cables?|кабел\w*)'
INNER = re.compile(r'(?:buil[td][- ]?in|\bbuild\b|integrated|\bint/|встроен\w*|вбудован\w*|telescopic|retractable|выдвижн\w*|'
                   r'\bwith\b(?! (?:stand|holder|digital))|\bcabled\b)', re.I)
# кабель лежит в комплекте или снимается, а не встроен
LOOSE = re.compile(r'detachable|includes|зн[іи]мн|съ[её]мн|in/out, with cable', re.I)
OUT_OF_BOX = re.compile(r'\+ ?кабель.*|,? ?кабель \d+w.*', re.I)


def _f(s):
    return float(s.replace(',', '.'))


def capacity(text):
    """мА·ч из «10 000 mAh», «20000MAH», «30000 мА·ч»."""
    if re.search(r'(?:[x×]|\d \*)\s*\d+ ?(?:mah|ма)', text, re.I):  # «4 x 5000 mAh»: набор, а не ёмкость
        return None
    m = re.search(r'(?<![\d.])(\d{1,3} 000|\d{3,6}) ?(?:mah?\b|м[аa][·.*\s]?[чг]|мач)', text, re.I)
    return m[1].replace(' ', '') if m else None


def watts(text):
    """Наибольшая мощность, Вт. Беспроводная (Qi), мощность кабеля, входа и Вт·ч не считаются."""
    t = re.sub(r'(?:\bqi?-?2?(?:\.\d)?[- ]?|беспроводн\w+ зарядк\w+ |кабель |dc-in )\d+(?:[.,]\d+)? ?(?:w|вт)\b', ' ', text, flags=re.I)
    v = re.findall(r'(?<![\d.,])(\d{1,3}(?:[.,]\d{1,2})?) ?(?:w|вт)(?![a-zа-яё]|[/·]ч)', t, re.I)
    return '%g' % max(map(_f, v)) if v else None


def inner_cable(name):
    """(есть встроенный кабель, [его разъёмы])."""
    t = _norm(name)
    if LOOSE.search(t):
        return False, []
    t = OUT_OF_BOX.sub('', t)
    seg = None
    for m in INNER.finditer(t):
        k = re.search(CABLE, t[m.end():], re.I)
        if k and k.start() < 45:
            seg = t[m.end():m.end() + k.start()], t[m.end() + k.end():][:40]
    if not seg:
        one = '(?:usb-a|' + '|'.join(r for _, r in KINDS[:1] + KINDS[2:]) + ')'
        m = re.search(rf'((?:{one}[ /+,&]*)+){CABLE}', t, re.I)
        return (True, _kinds(m[1])) if m else (False, [])
    return True, _kinds(seg[0]) or (_kinds(seg[1]) if re.match(r' ?(?:usb|type|micro|light)', seg[1], re.I) else [])


def _kinds(t):
    return [k for k, r in KINDS if re.search(r, t, re.I)]


def _without_cable(t):
    """Название без слов про кабель: его разъёмы не порты."""
    t = OUT_OF_BOX.sub('', _norm(t))
    t = re.sub(rf',? ?(?:(?:with|со?|з) )?(?:\w+ )?(?:buil[td][- ]?in|\bbuild\b|integrated|встроен\w*|вбудован\w*|with)\b[^|()]{{0,45}}?{CABLE}', ' ', t, flags=re.I)
    return re.sub(rf'(?:(?:usb-a|{R_C}|lightning|micro[ -]?(?:usb)?)[ /+,]*)+(?:to \S+ )?(?:input )?{CABLE}', ' ', t, flags=re.I)


def ports(text):
    """(USB-A, USB-C) из «2xUSB-A, USB-C», «3USB/Type-C», «1Type-C/2USB», «1C/2A»; None = не указано."""
    t = re.sub(r'usb-?а', 'usb-a', _without_cable(text).lower().replace('х', 'x'))
    m = re.search(r'\b(\d)c/(\d)a\b', t)
    if m:
        return int(m[2]), int(m[1])
    c = re.search(rf'(?:(\d) ?[x*]? ?|(?<![a-z0-9]))(?:{R_C})', t)
    rest = re.sub(R_C, ' ', t)
    a = re.search(rf'(?:(\d) ?[x*]? ?|(?<![a-z0-9]))(?:{R_A})', rest) or re.search(r'(?<![\d.,])(\d) ?[x*]? ?usb(?![a-z -]?micro)', rest) \
        or re.search(r'(?<![a-z0-9 ])()usb ?[/+]', rest)
    return tuple(int(m[1] or 1) if m else None for m in (a, c))


def powerbank_fields(name, name_ua, params):
    """{поле Rozetka: [значения]} для повербанков, ещё без сверки со справочником."""
    if FOREIGN.search(name):
        return {}
    src = defaultdict(list)
    for n, v in params:
        src[n].append(v)

    def vals(*fields):
        return [v for f in fields for n in SOURCES[f] for v in src.get(n, [])]

    out, both = {}, f'{name} {name_ua}'
    feats = ' '.join(vals(FEAT)).lower()

    cap = capacity(name) or capacity(name_ua)
    if not cap and not re.search(r'[x×] ?\d+ ?mah', name, re.I):
        for v in vals(CAPACITY):
            cap = cap or capacity(v) or (v if re.fullmatch(r'\d{4,6}', v) else None)
    if cap:
        out[CAPACITY] = [cap]

    w = watts(name) or watts(name_ua)
    for v in vals(WATT):
        w = w or watts(v) or ('%g' % _f(v) if re.fullmatch(r'\d{1,3}(?:[.,]\d+)?', v) else None)
    if w:
        out[WATT] = [w]

    for t in [name] + vals(CELL) + src.get('Тип', []):
        c = [x for r, x in [('lifepo|железо|залізо', 'Літій-залізо-фосфатні (LiFePO4)'), (r'li[- ]?pol|пол[иі]мер', 'Літій-полімерні (Li-pol)'),
                            (r'li[- ]?ion|[иі]онн', 'Літій-іонні (Li-ion)')] if re.search(r, t, re.I)]
        if c:
            out[CELL] = c[:1]
            break

    for t in [name] + vals(COLOR):  # два цвета сразу = не угадываем
        c = {x for r, x in COLORS if r.search(re.sub('sky blue', 'голубой', t, flags=re.I))}
        if len(c) == 1:
            out[COLOR] = list(c)
            break

    inner, kinds = inner_cable(name)
    if not kinds:
        kinds = _kinds(' '.join(_norm(v) for v in vals(BUILTIN)))
    for v in vals(OUTPUTS):
        if not kinds:
            kinds = _kinds(' '.join(re.findall(r'(?:вбудован|встроен)\w* кабел\w* [^;+]*', _norm(v), re.I)))
    if not LOOSE.search(name) and (inner or kinds or re.search('встроенный кабель|вбудованим кабелем', feats)):
        inner = True
        if kinds:
            out[BUILTIN] = kinds

    f = []
    if re.search(r'\bip[x6][4-8]\b|водонепрон|водозащ', f'{name} {feats}', re.I):
        f.append('Водонепроникний')
    if inner:
        f.append('З вбудованим кабелем')
    if re.search(r'фонар|ліхтар|светильник|torch|flashlight|lighting|\blamp\b|campled|\bled \d+w|(?<!color )\blight\b(?! indic)',
                 f'{name} {feats}', re.I) or src.get('Фонарь') or src.get('Фонарик'):
        f.append('З ліхтариком')
    if re.search('solar|солнечн', ' '.join([name] + src.get('Тип', []) + src.get('Зарядка батареи', [])), re.I):
        f.append('З сонячною батареєю в комплекті')
    if re.search('ударопроч|противоудар|протиудар', feats):
        f.append('Протиударний')
    if re.search('быстрая зарядка|швидке заряджання', feats):
        f.append('Швидке заряджання батареї')
    if f:
        out[FEAT] = f

    text = ' '.join([name] + [v for v in vals(FUNC, FEAT) + src.get('Выходной ток', [])])
    fn = []
    if re.search('magsafe', text, re.I):
        fn.append('MagSafe')
    if re.search(r'\bpd(?![a-z])|power delivery', text, re.I):
        fn.append('Power Delivery')
    for v, x in (('2', 'QC швидка зарядка 2.0'), ('3', 'QC швидка зарядка 3.0'), ('[45]', 'QC швидка зарядка 4.0+')):
        if re.search(rf'(?:\bqc|quick charge) ?{v}(?:\.0)?(?![\d.]*\d*w)', text, re.I) or v == '2' and 'QC быстрая зарядка 2.0' in text:
            fn.append(x)
    qi = 'Да' in src.get('Зарядка по технологии QI', []) + src.get('Функция беспроводной зарядки', [])
    watch = re.search('watch', name, re.I) and not re.search(r'бзу|\bqi', name, re.I)  # зарядка часов — это не Qi
    if re.search(r'\bqi[- ]?2(?!\d)', text, re.I):
        fn.append('Qi2 стандарт')
    elif qi or re.search(r'\bqi\b|\bq15w|\bбзу\b', re.sub('технологии qi', '', text), re.I) \
            or not watch and re.search(r'wireless|беспроводн(?!ая зарядка: нет)|бездрот', text, re.I):
        fn.append('Qi стандарт')
    if re.search(r'powerthru|сквозная зарядка|pass-through', text, re.I) or any('Да' in v for v in src.get('Сквозная зарядка', [])):
        fn.append('Наскрізна зарядка')
    if not fn and re.search('стандартн', ' '.join(vals(FUNC)), re.I):
        fn.append('Стандартна')
    if fn:
        out[FUNC] = fn

    amps = re.findall(r'(?<![\d.,])(\d(?:[.,]\d+)?) ?[AА](?![\wа-я])', re.sub(r'\d[cс]/\d[aа]', '', name, flags=re.I))
    amps = [max(amps, key=_f)] if amps else []
    for v in vals(AMP):
        if not amps:
            m = re.fullmatch(r'(\d+(?:[.,]\d+)?) ?[AА]?', v.strip())
            amps = re.findall(r'(\d+(?:[.,]\d+)?) ?[AА]\b', v) or ([m[1]] if m else [])
            amps = [str(_f(x) / 1000) if _f(x) >= 500 else x for x in amps]
    if amps:
        out[AMP] = list(dict.fromkeys('%g' % _f(x) for x in amps))

    ind = ' '.join(v for v in vals(INDICATOR) if not re.search('без диспле', v, re.I))
    if re.search(r'display|диспле|\blcd\b|\btft\b|screen|цифров', f'{name} {feats} {ind}', re.I):
        out[INDICATOR] = ['З дисплеєм']
    elif re.search(r'indicator|индикатор|індикатор|\bled\b', f'{re.sub(r"led", "", name, flags=re.I)} {feats} {ind}', re.I):
        out[INDICATOR] = ['З індикатором рівня заряду']

    # порты: из названия, иначе из характеристики, где указано количество
    a, c = ports(name)
    if a is None and c is None:
        for v in vals(OUTPUTS):
            if re.search(r'\d ?[xх×*]? ?(?:usb|type)', v, re.I) and not re.search(r'\d ?[вv]\b', v, re.I) and (a, c) == (None, None):
                a, c = ports(v)
    for v in src.get('USB для зарядки', []) + src.get('Количество выходов USB A', []):
        a = a if a is not None else int(v[0]) if re.match(r'\d(?:usb)?$', v, re.I) else None
    for v in vals(PORTS_C):
        c = c if c is not None else int(v) if re.fullmatch(r'\d', v) else None
    if a:
        out[PORTS_A] = [str(a)]
    if c:
        out[PORTS_C] = [str(c)]
    for v in vals(SLOTS):
        if re.fullmatch('[1-9]', v):
            out[SLOTS] = [v]
            break
    else:
        if a and c and not inner:
            out[SLOTS] = [str(a + c)]

    outs = ({A} if a else set()) | ({C} if c else set())
    ins = set()
    for v in vals(OUTPUTS):
        v = re.sub(r'(?:вбудован|встроен)\w* кабел\w* [^;+]*', '', _norm(v), flags=re.I)
        outs |= set(_kinds(v)) - {MICRO}
        if re.search(r'usb(?! ?-?(?:type|c\b))', v, re.I):
            outs.add(A)
        if re.search(r'\bdc\b', v, re.I):
            outs.add(DC)
    plugs = ' '.join(src.get('Разъемы', []))
    if 'USB Type-A' in plugs:
        outs.add(A)
    if 'USB Type-C' in plugs and 'Power Delivery' in fn:  # PD бывает только через Type-C
        outs.add(C)
    if re.search(r'\bdc ?\d|\d ?x ?dc\b', name, re.I) and not re.search(r'\bdc\d+w', name, re.I):
        outs.add(DC)
    if re.search('lightning (?:in/)?out', name, re.I):
        outs.add(L)
    if outs:
        out[OUTPUTS] = [x for x in (A, C, L, DC) if x in outs]

    for v in vals(INPUTS):
        ins |= set(_kinds(_norm(v))) - {A}
        if re.search(r'\bdc\b', v, re.I):
            ins.add(DC)
    t = _norm(name)
    for k, r in ((C, rf'(?:{R_C}) in(?:/|\b)'), (L, r'lightning in(?:/|\b)'), (MICRO, r'(?:micro usb|usb-micro) in(?:/|\b)'), (DC, r'dc-in\b')):
        if re.search(r, t, re.I):
            ins.add(k)
    if ins:
        out[INPUTS] = [x for x in (C, L, MICRO, DC) if x in ins]

    use = ' '.join(vals(COMPAT) + [name]).lower()
    p = [x for r, x in [('ноутбук|laptop', 'Для ноутбуків'), ('планшет', 'Для планшетів'), ('роутер', 'Для роутерів'),
                        ('смарт-час|watch', 'Для смарт-годинників та браслетів'), ('смартфон|телефон', 'Для телефонів')]
         if re.search(r, use)]
    if p:
        out[COMPAT] = p
    ap = [x for r, x in [('airpods', 'AirPods'), (r'apple watch|iwatch', 'Apple Watch')] if re.search(r, name, re.I)]
    if ap:
        out[APPLE] = ap
    for field in (COUNTRY, BRAND_COUNTRY):
        if vals(field):
            out[field] = vals(field)[:1]
    return out


def junk(n, v):
    """Служебная «Категория» и протокол вместо силы тока («Выходной ток: QC 3.0 + PD»)."""
    return n == 'Категория' or n == 'Выходной ток' and not re.match(r'\d', v)
