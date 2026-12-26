"""Правила для категории Rozetka 80073 «Кабелі та адаптери»: характеристики prom и название -> поля справочника.

Разъёмы, длина и версии берутся из явной записи в названии, иначе из характеристик prom.
Если разъём назван только один («Lightning 2.4A»), второй не додумывается.
"""
import re
from collections import defaultdict

LENGTH, TYPE, COUNTRY, COLOR = 'Довжина', 'Тип', 'Країна-виробник товару', 'Колір'
USB_VER, HDMI_VER, DP_VER = 'Версія USB', 'Версія HDMI', 'Версія DisplayPort'
FEAT, CONN1, CONN2, GENDER, PURPOSE = 'Особливості', 'Тип конектора 1', 'Тип конектора 2', "Вид роз'єму", 'Призначення'

PAIR_PARAMS = ['Разъемы кабеля/переходника', 'Выходы', 'Вид', 'Вид кабелю', 'Тип кабеля']
IN_PARAMS = ['Разъем 1', 'Входной разъем', 'Вхід']
OUT_PARAMS = ['Разъем 2', 'Выходной разъем', 'Вихід']

# поле Rozetka -> характеристики prom, из которых оно берётся. Когда поле заполнено, они в фид не идут.
SOURCES = {
    LENGTH: ['Довжина', 'Длина', 'Длина кабеля', 'Довжина кабелю живлення, м', 'Кабель живлення, м'],
    TYPE: ['Тип', 'Тип кабеля/переходника', 'Тип продукта'],
    COUNTRY: ['Країна-виробник', 'Страна-производитель', 'Страна производитель', 'Страна производства'],
    COLOR: ['Цвет', 'Колір', 'Цвет товара', 'Дизайн'],
    USB_VER: ['Версія'],
    HDMI_VER: [], DP_VER: [], FEAT: [],
    CONN1: ['Разъем 1', 'Входной разъем', 'Вхід'],
    CONN2: PAIR_PARAMS + ['Разъем 2', 'Выходной разъем', 'Вихід', 'Для разъемов', 'Комбинация'],
    GENDER: ['Вид разъема кабеля/переходника', 'Тип підключення перехідника'],
    PURPOSE: ['Назначение'],
}

# в рубрике кабелей на prom лежат и другие товары, их не сопоставляем
FOREIGN = re.compile(r'\bхаб|\bhub\b(?!-h\d)|usb-хаб|car ?play|android auto|беспроводн|бездрот|wireless|wi-?fi|bluetooth|\bbt\s?\d|'
                     r'сетевой универсальн|универсальный адаптер|держатель|bungee|переключатель|набор аксессуаров|'
                     r'автомобильный (?:адаптер|заряд)|адаптер сетевой|адаптер автомобильный|\bбзу\b|\bсзу\b|\bазу\b|в 1 multi|'
                     r'multi-function converter|converter\(', re.I)

# порядок важен: частные случаи раньше общих
_C = [(n, r) for n, r in [
    ('Mini-DisplayPort', r'mini[ -]?(?:display ?port|dp)\b'),
    ('DisplayPort', r'display ?port|\bdp\b'),
    ('Micro-HDMI', r'micro[ -]?hdmi'), ('Mini-HDMI', r'mini[ -]?hdmi'), ('HDMI', r'(?:4k)?hdmi|\bhdtv\b'),
    ('DVI', r'\bdvi(?:-[di])?\b'), ('VGA', r'\bvga\b'),
    ('Композитний (RCA-jack)', r'(?:\d\s?x?\s?)?rcax?\d?\b'),
    ('Оптичний S/PDIF (Toslink)', r'toslink|s/?pdif|оптич|optical audio'),
    ('2.5 мм (micro-Jack)', r'\b2[.,]5\s?(?:мм|mm)(?!\s?[x*])'),
    ('3.5 мм (mini-Jack)', r'\b3[.,]5(?:\s?(?:мм|mm|jack|dc|female|male))|jack 3[.,]5|\b3[.,]5(?=\s?(?:audio|$))|aux 3[.,]5(?:\s?(?:mm|мм))?'),
    ('6.3 мм (Jack)', r'\b6[.,]3?5?\s?(?:мм|mm)\b'),
    ('Apple 30-pin', r'\b30[ -]?pin\b'),
    ('Apple Lightning', r'lightning|lighting|(?<=to )ip(?:hone)?\b|\bip(?= (?:male|to)\b)|\biph\b'),
    ('Apple MagSafe 3', r'mag(?:safe)?\s?3\b'),
    ('Micro-USB', r'micro[ -]?usb(?: bm)?|usb micro\b|micro bm|(?<=to )micro\b|\bmicro(?=\s?[;+/,])|(?<=[+/;])micro\b|(?<=[+/;] )micro\b'),
    ('Mini-USB', r'mini[ -]?usb|mini 5p'),
    ('USB Type-C', r'(?:usb[ -]?)?(?:\d\.\d )?type[ -]?c\b|\busb[ -]c\b|(?<=to )c\b|\bc(?= to\b)'),
    ('USB Type B', r'usb[ -]?(?:type[ -]?)?b\b|\bbm\b'),
    ('USB Type A', r'(?:usb[ -]?)?type[ -]?a\b|usb[ -]?a\b|usb(?: ?[1-4][.,]\d)?(?: (?:gen ?\d|am|af|a))?(?![a-z0-9-])|\bam\b|\baf\b'),
    ('RJ-45', r'\brj-?45\b'), ('SATA Power', r'sata power|serial ata power'), ('SATA', r'\bsata\b'), ('Molex', r'\bmolex\b'),
    ('IEC-C13', r'(?:iec[ -]?)?\bc13\b'), ('IEC-C14', r'(?:iec[ -]?)?\bc14\b'), ('IEC-C5', r'iec[ -]?c5\b'), ('IEC-C7', r'iec[ -]?c7\b'),
    ('DC connector', r'\bdc\s?(?:connector|\d+[.,]?\d*)|\bdc\b(?= \d|$)'),
]]
_CONN = re.compile('|'.join(f'(?P<c{i}>{r})' for i, (_, r) in enumerate(_C)), re.I)
_LINK = re.compile(r'\s*(?:\((?:24\+\d|male|female|f|m)\)|m/m|m/f|male|female|\bm\b|\bf\b|\d\+\d|gen ?\d|\d+k)*\s*'
                   r'(?:\bto\b|->|<\s*>|>|–|—|(?<=\s)-(?=\s)|/|-)\s*(?:\d\s?x?\s?)?', re.I)

COLORS = [(re.compile(r, re.I), c) for r, c in [
    ('темно-сір|темно-сер', 'Темно-сірий'), ('темно-син', 'Темно-синій'), ('темно-зел', 'Темно-зелений'),
    ('чорн|ч[её]рн|black', 'Чорний'), (r'біл|бел(?:ый|ая|ое)|white', 'Білий'),
    (r'(?<!-)(?:сір|сер(?:ый|ая|ое))|gr[ae]y|tarnish', 'Сірий'), (r'(?<!-)(?:синій|синий)|\bblue', 'Синій'),
    ('блакит|голуб', 'Блакитний'), ('рожев|розов|pink', 'Рожевий'), (r'(?<!-)зел[её]н|\bgreen', 'Зелений'),
    ('фіолет|фиолет|purple', 'Фіолетовий'), (r'червон|красн|\bred\b', 'Червоний'), (r'золот|\bgold(?!-)', 'Золотистий'),
    ('сріб|сереб|silver', 'Сріблястий'), ('жовт|желт|yellow', 'Жовтий'), ('помаранч|оранж|orange', 'Жовтогарячий'),
    ('беж|beige', 'Бежевий'), (r"мятн|м'ятн|\bmint", "М'ятний"), ('корич|brown', 'Коричневий'), ('прозрач|прозор', 'Прозорий'),
    ('разноцвет|різнобарв|різнокол', 'Різнобарвний')]]
COMBO = re.compile(r'(?:usb|micro|lightning|type[ -]?c)\s*[+/,]\s*(?:lightning|type[ -]?c|micro)', re.I)
DEVICE = {'Apple Lightning', 'Micro-USB', 'Mini-USB', 'USB Type-C', 'Apple 30-pin'}
SERIES = re.compile(r'tungsten gold|gold standard|gold[- ]plated|\w*gold-pl\w+|ofc silver|white box|черный box', re.I)


def _norm(t):
    """кириллические «С», «А», «М», «х» в обозначениях разъёмов -> латиница."""
    t = re.sub(r'(?i)(type?[ -]?|usb[ -])с(?![а-яё])', r'\1C', t)
    t = re.sub(r'(?i)тип[ -]?[cс]\b', 'Type-C', t)
    t = re.sub(r'(?i)\bс(?=\d{1,2}\b)', 'C', t)
    return re.sub(r'(?<![а-яёА-ЯЁ\d])М(?![а-яёА-ЯЁ])', 'M', t).replace('×', 'x')


def _name_of(m):
    return next(n for i, (n, _) in enumerate(_C) if m[f'c{i}'])


def connectors(text):
    """(разъёмы первого конца, разъёмы второго) из «USB to Type-C», «HDMI M - DVI», «3.5mm - RCAx2»."""
    t = _norm(text)
    ms = list(_CONN.finditer(t))
    for i, m in enumerate(ms[:-1]):
        if _LINK.fullmatch(t[m.end():ms[i + 1].start()]):
            second, k = [_name_of(ms[i + 1])], i + 1
            # «USB to Type-C + Lightning + Micro»: на втором конце несколько разъёмов
            while k + 1 < len(ms) and re.fullmatch(r'\s*[+,/;&]\s*', t[ms[k].end():ms[k + 1].start()]):
                k += 1
                second.append(_name_of(ms[k]))
            first, k = [_name_of(m)], i
            while k and re.fullmatch(r'\s*[+/&]\s*', t[ms[k - 1].end():ms[k].start()]):
                k -= 1
                first.insert(0, _name_of(ms[k]))
            return list(dict.fromkeys(first)), list(dict.fromkeys(second))
    return None


def _one(text):
    return list(dict.fromkeys(_name_of(m) for m in _CONN.finditer(_norm(text))))


SAME = re.compile(r'(hdmi|hdtv|display ?port|dp|vga|dvi)\b[^,|]{0,12}?\s(?:m\s?[-/ ]\s?m\b|male[ -]to[ -]male|m-m\b)', re.I)


def gender(text):
    t = _norm(text)
    m = re.search(r'\b(?:a|u|b)?([mf])\s?(?:[/>-]|\s-\s|\s|->|<>)\s?(?:hdmi|vga|dvi|dp|usb)?\s?[abu]?([mf])\b', t, re.I) \
        or re.search(r'\b(m|f)(?:em)?ale to (?:\d?\s?[\w.]*\s)?(m|f)(?:em)?ale\b', t, re.I)
    if not m:
        return None
    return {'mm': 'M/M (вилка/вилка)', 'mf': 'M/F (вилка/розетка)', 'fm': 'F/М (розетка/вилка)',
            'ff': 'F/F (розетка/розетка)'}[(m[1] + m[2]).lower()]


LEN = re.compile(r'(?<![\w.*/-])(?<!\d,)(\d+(?:[.,]\d+)?)\s?(метр\w*|meters?|meter|см|cm|м|m)(?![\w²])', re.I)


PINS = re.compile(r'\b(?:15|24|25)[MFМ]\b')  # контакты: «VGA 15M», «DVI 25M»; длина там пишется строчной «м»
NOT_LEN = re.compile(r'(?:usb|hdmi|sata|type[ -]?c)\s?\d[.,]\d|(?:до|up to)\s\d+\s?[мm]\b', re.I)  # «USB 2.0 M», «до 15 м»


def length(text):
    text = NOT_LEN.sub(' ', PINS.sub(' ', text))
    out = {'%g' % (float(a.replace(',', '.')) / (100 if u.lower() in ('см', 'cm') else 1)) for a, u in LEN.findall(text)}
    return out.pop() if len(out) == 1 else None


def _version(text, word, allowed=r'\d\.\d(?:b|a(?=\b))?'):
    vs = set(re.findall(rf'(?:{word})\s?(?:v(?:er)?\.?\s?)?({allowed})(?!\d|\s?[aа]\b)', text, re.I))
    return vs.pop() if len(vs) == 1 else None


def cable_fields(name, name_ua, params):
    """{поле Rozetka: [значения]} для кабелей и переходников, ещё без сверки со справочником."""
    if FOREIGN.search(name):
        return {}
    src = defaultdict(list)
    for n, v in params:
        src[n].append(v)
    out, both = {}, f'{name} {name_ua}'
    low = _norm(both).lower()

    # разъёмы: пара в названии, пара в характеристике, два отдельных поля, одинаковые концы («HDMI M - M»)
    pair = connectors(name) or connectors(name_ua)
    if not pair:
        pair = next((p for n in PAIR_PARAMS for v in src.get(n, []) for p in [connectors(v)] if p), None)
    if not pair:
        a = next((c for n in IN_PARAMS for v in src.get(n, []) for c in [_one(v)] if c), [])
        b = next((c for n in OUT_PARAMS for v in src.get(n, []) for c in [_one(v)] if c), [])
        if a and b:
            pair = a[:1], b
    if not pair:
        m = SAME.search(_norm(name))
        if m:
            pair = _one(m[1]), _one(m[1])
        elif re.search(r'\baux\b.*\b[mf]/[mf]\b', _norm(name), re.I) and not _one(name):
            pair = ['3.5 мм (mini-Jack)'], ['3.5 мм (mini-Jack)']
        elif re.search(r'type-?c lightning', _norm(name), re.I):
            pair = ['USB Type-C'], ['Apple Lightning']
    # «combo Lightning/Micro USB/Type-C»: это три разъёма на одном конце, а не пара
    listed = _one(name) if COMBO.search(_norm(name)) and not re.search(r'\bto\b', name, re.I) else []
    if len(listed) > 1 and set(listed) <= DEVICE:
        out[CONN2] = listed
        if pair and pair[0] == ['USB Type A']:
            out[CONN1] = pair[0]
    elif pair:
        out[CONN1], out[CONN2] = pair[0], [c.replace('(Jack)', '(jack)') for c in pair[1]]
    else:  # «Lightning 2.4A»: известен только конец к устройству
        one = _one(name)
        if len(one) == 1 and set(one) <= DEVICE and re.search('кабель|cable', name, re.I):
            out[CONN2] = one
    conns = {c for p in pair or () for c in p} or set(_one(name))

    ln = length(name) or length(name_ua)
    if not ln and re.search('кабель|cable|шнур', name, re.I):  # у переходников «Длина» на prom часто габарит в сантиметрах
        for n in SOURCES[LENGTH]:
            for v in src.get(n, []):
                m = re.fullmatch(r'(\d+(?:[.,]\d+)?)', v.strip())
                x = length(v) or (m and float(m[1].replace(',', '.')) <= 10 and '%g' % float(m[1].replace(',', '.')))
                ln = ln or (x if x and x != '0' else None)
    if ln:
        out[LENGTH] = [ln]

    typ = ' '.join(v for n in SOURCES[TYPE] for v in src.get(n, [])).lower()
    if re.search(r'удлин|подовж|продлит|extension', low):
        out[TYPE] = ['Подовжувачі']
    elif re.search(r'сплит|спліт|splitter|разветв|розгалуж', low):
        out[TYPE] = ['Сплітери']
    elif re.search(r'переходник|перехід?ник|перехидник|адаптер|adapter|converter|конвертер', low) \
            and not re.match(r'(?:дата[ -]?)?кабель(?!-)', name, re.I) or re.search('^переходник', typ):
        out[TYPE] = ['Перехідники']
    elif re.search(r'\bdata\b|\bдата\b|sync|синхрон', low) or re.search('синхрон|дата|передач|только данные', typ):
        out[TYPE] = ['Дата-кабелі']
    elif re.search(r'charging|заряд', low) or 'только зарядка' in typ:
        out[TYPE] = ['Кабелі зарядки']

    text = ' '.join([name] + src.get('Версія', []))
    v = _version(text, r'usb(?:[ -]?(?:type[ -]?)?[ac])?', r'[1-4]\.\d')
    if v and any('USB' in c for c in conns):
        out[USB_VER] = [v]
    video = conns & {'HDMI', 'Mini-HDMI', 'Micro-HDMI', 'DisplayPort', 'Mini-DisplayPort'}
    iface = ' '.join(x.replace('Ver.', 'V') for x in src.get('Версія інтерфейсу', []))
    if video and all('HDMI' in c for c in video):
        v = _version(name, 'hdmi') or _version(name, r'\bv') or _version(iface, r'\bv')
        if v:
            out[HDMI_VER] = [v]
    elif video and all('Display' in c for c in video):
        v = _version(name, r'display ?port|\bdp') or _version(name, r'\bv') or _version(iface, r'\bv')
        if v:
            out[DP_VER] = [v]

    mat = ' '.join(src.get('Материал', []) + src.get('Материал кабеля', []) + src.get('Оплетка кабеля', [])).lower()
    extra = ' '.join(src.get('Особенности кабеля/переходника', []) + src.get('Особенности', [])).lower()
    if re.search(r'silicone|силикон|\bpvc\b|\btpe\b', name, re.I):  # материал в названии надёжнее характеристики
        mat = ''
    f = []
    if re.search(r'\b3[ -]?(?:in|в)[ -]?1\b|one-for-three', low) or '3 в 1' in extra:
        f.append('3 в 1')
    if re.search(r'углов|кутов|г-образ|г-под|(?:угол|кут) (?:90|270)|90°|right angle|to angle|elbow', low):
        f.append('Г-подібний')
    if re.search(r'магнит|магніт|magnetic', low):
        f.append("З магнітним роз'ємом")
    if re.search(r'светящ|подсвет|підсвіч|\bled\b|streamer', f'{low} {extra}'):
        f.append('З підсвічуванням')
    if re.search(r'fast|quick|быстр|швидк|\bpd\b|\bpd\d|\bqc\b|power delivery', f'{low} {extra}'):
        f.append('З швидкою зарядкою')
    if re.search(r'\botg\b', f'{low} {extra}'):
        f.append('Підтримка OTG')
    if re.search(r'нейлон|nylon|плет[её]н|braid|ткан|текстил', re.sub('tpe braid', '', f'{low} {mat}')):
        f.append('Тканинне обплетення')
    if f:
        out[FEAT] = f

    g = gender(name)
    if not g:
        t = ' '.join(v for n in SOURCES[GENDER] for v in src.get(n, [])).lower()
        g = {'папа-папа': 'M/M (вилка/вилка)', 'тато-тато': 'M/M (вилка/вилка)', 'тато-мама': 'M/F (вилка/розетка)',
             'мама-папа': 'F/М (розетка/вилка)', 'мама-тато': 'F/М (розетка/вилка)',
             'мама-мама': 'F/F (розетка/розетка)'}.get(t)
    if g:
        out[GENDER] = [g]

    c = [x for v in src.get('Цвет', []) + src.get('Колір', []) for r, x in COLORS if r.search(v)] \
        or [x for r, x in COLORS if r.search(SERIES.sub(' ', name))]
    if c and len(set(c)) <= 2:
        out[COLOR] = list(dict.fromkeys(c))

    p = [x for r, x in [(r'iphone|айфон', 'Для iPhone'), (r'\bipad', 'Для iPad'), ('macbook', 'Для MacBook'),
                        (r'для роутер', 'Для роутерів'), (r'ноутбук', 'Ноутбук'), (r'для принтер', 'Для принтерів, сканерів, БФП'),
                        (r'power ?bank|повербанк', 'УМБ (Power Bank)')] if re.search(r, low)]
    if p:
        out[PURPOSE] = p
    for n in SOURCES[COUNTRY]:
        if src.get(n):
            out[COUNTRY] = src[n][:1]
            break
    return out


def junk(n, v):
    """«Тип» Rozetka привязывает по имени к своему полю, «Кабель» там недопустим; «Категория» служебная."""
    return n in ('Категория', 'Тип')
