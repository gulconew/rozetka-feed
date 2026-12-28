"""Характеристики prom -> поля Rozetka (paramid/valueid) по справочнику категории.

Значение попадает в фид, только если оно есть в справочнике rz_reference/<rz_id>.json.
Чего нет ни в характеристиках prom, ни в названии, остаётся пустым.
Категории: 146341 «Зарядні пристрої» (правила здесь), 80073 «Кабелі та адаптери» (rz_cables.py),
387969 «Універсальні мобільні батареї» (rz_powerbanks.py), 80027 «Навушники» (rz_headphones.py).
"""
import json
import os
import re
from collections import defaultdict

import rz_cables
import rz_headphones
import rz_powerbanks

HERE = os.path.dirname(os.path.abspath(__file__))

KIND, POWER_SRC, WATT = 'Вид', 'Живлення', 'Максимальна потужність'
PORTS, CONN, FAST = 'Кількість USB-портів', "Вихідний роз'єм", 'Швидке заряджання'
AMP, FEAT, COMPAT = 'Вихідний струм', 'Особливості', 'Сумісність'
COUNTRY, DEVICES, COLOR = 'Країна-виробник товару', 'Кількість заряджуваних пристроїв', 'Колір'

# поле Rozetka -> характеристики prom, из которых оно берётся. Когда поле заполнено, они в фид не идут.
SOURCES = {
    KIND: ['Вид'],
    POWER_SRC: ['Тип', 'Питание ЗУ', 'Тип зарядного устройства'],
    WATT: ['Мощность (W)', 'Мощность, Вт', 'Выходная мощность', 'Мощность', 'Максимальная мощность, Вт',
           'Максимальная выходная мощность', 'Загальна потужність'],
    PORTS: ['Количество USB-портов', 'Количество портов', 'USB для зарядки', 'Количество разъемов'],
    CONN: ["Вихідний роз'єм", 'Выходной разъем', 'Тип разъема', 'Выходные интерфейсы'],
    FAST: ['Быстрая зарядка', 'Протоколи заряджання', 'Протоколы быстрой зарядки', 'Технологии быстрой зарядки',
           'Быстрая зарядка 1', 'Быстрая зарядка 2'],
    AMP: ['Максимальный выходной ток, А', 'Сила тока (А)', 'Номинальная сила тока', 'Вихід', 'Выходной ток'],
    FEAT: [],
    COMPAT: ['Назначение'],
    COUNTRY: ['Країна-виробник', 'Страна-производитель', 'Страна производитель'],
    DEVICES: ['Количество интерфейсов для зарядки устройств'],
    COLOR: ['Цвет', 'Колір'],
}

COLORS = [(re.compile(r, re.I), c) for r, c in [
    ('чорн|черн|black', 'Black'), ('біл|бел|white', 'White'), ('сір|сер(?:ый|ая|ое)|gr[ae]y', 'Grey'),
    ('синій|синий|blue', 'Blue'), ('рожев|розов|pink', 'Pink'), ('зелен|green', 'Green'),
    ('фіолет|фиолет|purple', 'Purple'), (r'червон|красн|\bred\b', 'Red'), ('золот|gold', 'Gold'),
    ('сріб|сереб|silver', 'Silver'), ('жовт|желт|yellow', 'Yellow'), ('помаранч|оранж|orange', 'Orange'),
    ('беж|beige', 'Beige')]]

CAR = re.compile(r'автомоб|авто[ -]?зар|\bазу\b|прикур|car charger|в авто|в машин', re.I)
NET = re.compile(r'сетев|мереж|\bсзу\b|\bсзп\b|\bмзп\b|wall charger|travel charger', re.I)
WIRELESS = re.compile(r'беспровод|бездрот|wireless|бзу|\bqi2?\b', re.I)
CABLE = re.compile(r'\+\s*[^+|()]{0,20}?(?:кабель|cable)|with cable|с кабелем|з кабелем|\bto\b', re.I)
WATTS = re.compile(r'(?<![\d.,])(\d{1,3}(?:[.,]\d)?)\s?(?:W|Вт)(?![a-zа-я])', re.I)
# в названии порты расписаны явно: 1A1C, 2C+1A, (1USB-A/2C), 2xUSB-C, 1USB C+1USB A
EXPLICIT = re.compile(r'\(\d[^()]*(?:usb|type)|\b\d[ac]\s?\+?\s?\d[ac]\b|\d\s?usb[ -]?[ac]\s?\+\s?\d|'
                      r'\dxusb-[ac]|\b\dc\+u|\d\s?(?:usb|type-?c)/\d\s?(?:usb|type-?c)', re.I)


def _num(s):
    return '%g' % float(s.replace(',', '.'))


def split_name(name):
    """(название без хвоста про кабель, вставка вида «|1USB/2Type-C, 140W/5A|» или '').

    Мощность и разъёмы кабеля не относятся к зарядке, а вставка описывает её даже после слов про кабель.
    """
    m = re.search(r'\|[^|]*(?:\d\s?usb|\d\s?type|\d\s?w)[^|]*\|', name, re.I)
    spec = m[0] if m else ''
    return CABLE.split(name.replace(spec, ' ') if spec else name)[0], spec


def ports(text):
    """(USB-A, USB-C) из записей вида 1A1C, 1USB-A/2C, 1 x USB + 2 x Type-C; иначе None."""
    # сила тока («3A/20W», «1USB/3A», «|2USB, 2.4A|») похожа на порты A, убираем
    t = re.sub(r'\d(?:[.,]\d+)?\s?a/|(?<!\dc)/\s?\d(?:[.,]\d+)?\s?a\b|[|,]\s?\d(?:[.,]\d+)?\s?[aа]\b', '|', text.lower())
    t = t.replace('×', 'x').replace('х', 'x').replace('*', 'x').replace('с', 'c').replace('а', 'a')
    m = re.search(r'\b(\d)a[+/]?(\d)c\b', t)
    if m:
        return int(m[1]), int(m[2])
    m = re.search(r'\b(\d)c[+/]?(\d)a\b', t)
    if m:
        return int(m[2]), int(m[1])
    m = re.search(r'\(([^()]*\d\s*x?\s*(?:usb|type|[ac]\b)[^()]*)\)', t)
    if m:
        t = m[1]
    m = re.search(r'\b(\d)c\+u\b', t)
    if m:
        return 1, int(m[1])
    # разъём без числа в перечислении («Type-C + USB», «2 Type-C + USB») = один порт
    t = re.sub(r'([+,;/]\s?)(usb|type)', r'\g<1>1 \2', t)
    t = re.sub(r'(?<![\dx] )(?<![\w-])((?:usb[ -]?)?(?:type[ -]?)[ac]|usb(?:[ -][ac])?)(?=\s?[+,;/]\s?\d)', r'1 \1', t)
    # «6xUSB 200W 4xUSB C+2xUSB A»: первое число — итог, а не ещё шесть портов
    t = re.sub(r'\dxusb (?=\d+w\b.*\dx?\s?usb)', '', t)
    a = c = 0
    for m in re.finditer(r'(?<![\d.,a-z-])(\d)\s*x?\s*(usb[ -]?(?:type[ -]?)?c\b|type[ -]?c\b|c\b|'
                         r'usb[ -]?(?:type[ -]?)?a\b|usb\b)', t):
        if re.search(r'(?:type[ -]?|usb[ -]?|^)c$', m[2]):
            c += int(m[1])
        else:
            a += int(m[1])
    return (a, c) if a + c else None


def _connectors(p):
    return ({'USB-A'} if p[0] else set()) | ({'USB Type-C'} if p[1] else set())


def _connectors_text(t):
    t = re.sub('кабель.*', '', t.lower().replace('×', 'x'))
    p = ports(t)
    if p:
        return _connectors(p)
    out = set()
    if re.search(r'(?:type|тип)[ -]*[cс]\b|usb[ -]c\b', t):
        out.add('USB Type-C')
    if re.search(r'usb[ -]?(?:type[ -]?)?a\b|^\s*usb\s*$|^usb\s*[,+]|[,+] ?usb$', t):
        out.add('USB-A')
    return out


def _protocols(t):
    out = set()
    if re.search(r'power delivery 3\.0|\bpd ?3\.0(?!\d)', t, re.I):
        out.add('Power Delivery 3.0')
    elif re.search(r'power delivery 3\.1|\bpd ?3\.1', t, re.I):
        out.add('Power Delivery 3.1')
    elif re.search(r'power delivery|\bpd(?=[\d\s+/|,)]|$)', t, re.I):
        out.add('Power Delivery')
    for m in re.finditer(r'(?:quick charge|\bqc)\s?([2345])(?:\.0)?(?![\d.])', t, re.I):
        out.add(f'Quick Charge {m[1]}.0')
    if re.search(r'\bpps\b', t, re.I):
        out.add('Programmable PowerSupply (PPS)')
    return out


def _colors(t):
    return [c for r, c in COLORS if r.search(t)]


def charger_fields(name, name_ua, params):
    """{поле Rozetka: [значения]} для зарядок, ещё без сверки со справочником."""
    if re.match('(?:дата[ -]?)?кабел', name, re.I):  # кабель, попавший в рубрику зарядок
        return {}
    src = defaultdict(list)
    for n, v in params:
        src[n].append(v)

    def vals(field):
        v = [v for n in SOURCES[field] for v in src.get(n, [])]
        # «Выход USB: 5 В / 3 А; 9 В / 2 А»: это режимы питания, а не список портов
        return [x for x in v if not re.search(r'\d\s?[ВVB]\b', x)] if field in (PORTS, CONN) else v

    if re.search('type', ' '.join(src.get('Доп. разъёмы', [])), re.I):  # там посчитаны только порты USB-A
        src.pop('USB для зарядки', None)

    out = {}
    both = f'{name} {name_ua}'
    head, spec = split_name(name)
    main = f'{head} {spec}'
    typ = ' '.join(vals(POWER_SRC))
    wireless = bool(WIRELESS.search(both) or re.search('бездрот|беспровод', typ, re.I))

    t_car = bool(re.search('автомоб|прикур', typ, re.I))
    t_net = bool(re.search('сетев|мереж|сеть|wall|помещ', typ, re.I))
    n_car, n_net = bool(CAR.search(both)), bool(NET.search(both))
    if t_car != t_net:
        out[POWER_SRC] = ['Прикурювач' if t_car else 'Мережа']
    elif n_car != n_net:
        out[POWER_SRC] = ['Прикурювач' if n_car else 'Мережа']
    if out.get(POWER_SRC) == ['Прикурювач']:
        out[KIND] = ['Автомобільні зарядні пристрої']
    elif POWER_SRC in out or wireless:
        out[KIND] = ['Зарядні пристрої']
    if wireless:
        out[FEAT] = ['Бездротове заряджання']

    watts = [m[1] for v in vals(WATT) for m in [re.fullmatch(r'"?(\d+(?:[.,]\d+)?)\s*(?:W|Вт)?"?', v, re.I)] if m]
    watts = watts[:1] or sorted(WATTS.findall(main), key=lambda x: float(x.replace(',', '.')))[-1:]
    if watts:
        out[WATT] = [_num(watts[0])]

    named = ports(spec) or ports(head)
    if named and (all(named) or EXPLICIT.search(spec if ports(spec) else head)):  # явная запись в названии надёжнее prom
        out[PORTS], out[CONN] = [str(sum(named))], sorted(_connectors(named))
    else:
        for v in vals(PORTS) + vals(CONN):
            p = ports(v)
            if p or re.fullmatch(r'\d', v):
                out[PORTS] = [str(sum(p)) if p else v]
                break
        conn = set()
        for v in vals(CONN):
            conn |= _connectors_text(v)
        for v in vals(PORTS):
            p = ports(v)
            if p and p[1]:
                conn |= _connectors(p)
        if named:
            out.setdefault(PORTS, [str(sum(named))])
            conn = conn or _connectors(named)
        if conn:
            out[CONN] = sorted(conn)

    fast = set()
    for v in vals(FAST) + src.get('Выходной ток', []):
        fast |= _protocols(v)
    fast = fast or _protocols(main)
    if fast:
        out[FAST] = sorted(fast)

    for v in vals(AMP):
        m = re.fullmatch(r'"?(\d+(?:[.,]\d+)?)\s*[AА]?"?', v)
        if m and float(m[1].replace(',', '.')) <= 10:
            out[AMP] = [_num(m[1])]
            break
    else:
        amps = re.findall(r'(?<![\d.,])(\d(?:[.,]\d+)?)\s?[AА](?![\w-])',
                          re.sub(r'\d[AА]\+?\d?[CС]|\d[CС]\+?\d[AА]', '', main))
        if amps:
            out[AMP] = [_num(max(amps, key=lambda x: float(x.replace(',', '.'))))]

    if 'Универсальное' in vals(COMPAT):
        out[COMPAT] = ['Універсальні']
    elif re.search('iphone|apple|magsafe', name, re.I):
        out[COMPAT] = ['Apple']
    if vals(COUNTRY):
        out[COUNTRY] = vals(COUNTRY)[:1]
    if vals(DEVICES):
        out[DEVICES] = vals(DEVICES)[:1]

    for t in vals(COLOR) + [main, name]:  # два цвета сразу = не угадываем
        c = _colors(t)
        if len(c) == 1:
            out[COLOR] = c
            break
    return out


def _junk(n, v):
    """Мусор из prom: служебная «Категория», протокол вместо силы тока («Выходной ток: QC 3.0 + PD»).
    Второе Rozetka привязывает по имени к полю «Вихідний струм»."""
    return n == 'Категория' or (n in SOURCES[AMP] and re.search(r'\b(QC|PD)|не заявлено', v, re.I) is not None)


# категория Rozetka -> (правила, источники полей, что из остатка prom выбросить)
EXTRACTORS = {
    '146341': (charger_fields, SOURCES, _junk),
    '80073': (rz_cables.cable_fields, rz_cables.SOURCES, rz_cables.junk),
    '387969': (rz_powerbanks.powerbank_fields, rz_powerbanks.SOURCES, rz_powerbanks.junk),
    '80027': (rz_headphones.headphone_fields, rz_headphones.SOURCES, rz_headphones.junk),
}


class Mapper:
    def __init__(self, rz_ids):
        self.ref = {}
        for rz in map(str, rz_ids):
            if rz not in EXTRACTORS:
                raise ValueError(f'нет правил сопоставления для категории Rozetka {rz}')
            with open(os.path.join(HERE, 'rz_reference', f'{rz}.json'), encoding='utf-8') as f:
                self.ref[rz] = json.load(f)

    def __contains__(self, rz):
        return rz in self.ref

    def apply(self, rz, name, name_ua, params):
        """-> (поля Rozetka [(имя, значение, paramid, valueid)], оставшиеся характеристики prom)."""
        ref, mapped, used = self.ref[rz], [], set()
        extract, sources, junk = EXTRACTORS[rz]
        for field, values in extract(name, name_ua, params).items():
            ids = ref[field]['values']
            values = [v for v in values if v in ids]
            if values:
                mapped.append((field, ', '.join(values), ref[field]['id'], ', '.join(str(ids[v]) for v in values)))
                used.update(sources[field], [field])
        if not mapped:  # товар не из этой категории, характеристики не трогаем
            return mapped, params
        return mapped, [(n, v) for n, v in params if n not in used and not junk(n, v)]
