import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rz_params import Mapper, ports  # noqa: E402

M = Mapper(['146341'])


def fields(name, params=()):
    mapped, rest = M.apply('146341', name, '', list(params))
    return {f: v for f, v, _, _ in mapped}, rest


@pytest.mark.parametrize('text,want', [
    ('Hoco C72Q (1USB-A)', (1, 0)),
    ('PD100W+QC3.0 (1USB-A/3C)', (1, 3)),
    ('PD65W 2C1A', (1, 2)),
    ('75W PD+QC 1C+1A Fast', (1, 1)),
    ('PD30W 1USB A+1USB C', (1, 1)),
    ('4xUSB 100W GaN (3хUSB-C+USB-A)', (1, 3)),
    ('Fast Charger 2C+U 100W', (1, 2)),
    ('charger |1Type-C/1USB, 3A/20W, PD/QC|', (1, 1)),
    ('PD 20W + QC3.0 (1USB/3A)', (1, 0)),
    ('ACC-13C QC3.0 20W (1USB-A)', (1, 0)),
    ('Fast Charger Type-C+USB 20W', (1, 1)),
    ('GaN Max 100W (2Type-C + USB)', (1, 2)),
    ('USB Type-A; USB Type-C', (1, 1)),
    ('6xUSB 200W 4хUSB C+2xUSB A Gan', (2, 4)),
    ('3xUSB 65W 2xUSB C+USB A Gan', (1, 2)),
    ('Magic Series 6A 45W PPS 1xUSB | 1xType-C', (1, 1)),
    ('Quick Charger 3A QC+PD Type-C+2USB', (2, 1)),
    ('GaN 65W', None),
])
def test_ports(text, want):
    assert ports(text) == want


def test_name_beats_wrong_prom_ports_and_cable_is_ignored():
    f, _ = fields('СЗУ X 45W (2USB-C) + кабель Type-C to Type-C 100W Black', [('Количество USB-портов', '1')])
    assert f['Кількість USB-портів'] == '2'
    assert f['Максимальна потужність'] == '45'
    assert f['Живлення'] == 'Мережа'


def test_ids_come_from_reference_and_sources_are_replaced():
    mapped, rest = M.apply('146341', 'СЗУ X', '', [('Мощность, Вт', '20'), ('Вес', '64 г')])
    row = {f: (v, pid, vid) for f, v, pid, vid in mapped}['Максимальна потужність']
    ref = M.ref['146341']['Максимальна потужність']
    assert row == ('20', ref['id'], str(ref['values']['20']))
    assert rest == [('Вес', '64 г')]


def test_unknown_value_is_not_invented_and_source_stays():
    f, rest = fields('Зарядка X', [('Мощность, Вт', '999')])
    assert 'Максимальна потужність' not in f
    assert ('Мощность, Вт', '999') in rest


def test_ambiguous_colour_left_empty():
    assert 'Колір' not in fields('СЗУ X', [('Цвет', 'черный/белый')])[0]


def test_brand_country_is_not_manufacturer_country():
    assert 'Країна-виробник товару' not in fields('СЗУ X', [('Страна регистрации бренда', 'Китай')])[0]


def test_usb_a_only_prom_field_does_not_hide_type_c():
    f, _ = fields('Адаптер HOCO CS95A |1USB/1Type C, PD/QC, 30W/3A| black', [('USB для зарядки', '1USB')])
    assert f['Кількість USB-портів'] == '2'
    assert f["Вихідний роз'єм"] == 'USB Type-C, USB-A'


def test_cable_in_charger_rubric_is_not_mapped():
    assert fields('Кабель Baseus USB to Type-C |100W/6A, 1m| black')[0] == {}


def test_voltage_modes_are_not_ports():
    f, _ = fields('Зарядка X', [('Выходной разъем', 'Выход USB: 4.5 В / 5 А; 5 В / 3 А')])
    assert 'Кількість USB-портів' not in f


@pytest.mark.parametrize('name,want', [
    ('Сетевое ЗУ L139 1USB A 45W+2USB C 65W + Type c кабель белый', '3'),
    ('Адаптер сетевой Type-C To Type-C Cable 240W |1USB/2Type-C, 140W/5A, PD/QC| black', '3'),
    ('Адаптер N79 with cable |2Type-C/1USB, PD65W/QC, C to C 1m 60W| black', '3'),
    ('Адаптер GAN3 Fast Charger 1C |1Type-C, 30W/3A, PD/QC| black', '1'),
    ('Адаптер Z67A with cable |1C/1A, 60W/3A, PD/QC| grey', '2'),
])
def test_cable_part_and_pipe_spec(name, want):
    assert fields(name)[0]['Кількість USB-портів'] == want


def test_usb_a_count_skipped_when_type_c_is_listed_separately():
    f, _ = fields('Адаптер NZ9 95W', [('USB для зарядки', '1USB'), ('Доп. разъёмы', 'Type-c')])
    assert 'Кількість USB-портів' not in f


def test_junk_params_dropped():
    _, rest = Mapper(['146341']).apply('146341', 'СЗУ Hoco C72Q 18W (1USB-A)', '', [
        ('Категория', 'Техничка'), ('Выходной ток', 'QC 3.0 + PD'), ('Выходной ток', 'от 3А'), ('Вес', '33 г')])
    assert rest == [('Выходной ток', 'от 3А'), ('Вес', '33 г')]
