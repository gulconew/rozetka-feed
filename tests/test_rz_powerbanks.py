import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from rz_params import Mapper  # noqa: E402
from rz_powerbanks import capacity, inner_cable, ports, powerbank_fields, watts  # noqa: E402


@pytest.mark.parametrize('text, value', [
    ('Power Bank Hoco J117A 10 000 mAh Black', '10000'), ('INTENSO USB 20000MAH QC3.0', '20000'),
    ('Sigma 30000 мА·ч PD 130 Вт', '30000'), ('Baseus FC31 20000 мАч 45W', '20000'), ('DB49 100 000 mAh', '100000'),
    ('Veger Pogo set 2*USB-C + 2*iP x 5000 mAh', None), ('Baseus PicoGo Qi2', None)])
def test_capacity(text, value):
    assert capacity(text) == value


@pytest.mark.parametrize('text, value', [
    ('Hoco J101B PD20W+22.5W 30000 mAh', '22.5'), ('Brevia 30000mAh 22,5W', '22.5'), ('MagSafe PD20W, Q15W LCD', '20'),
    ('5000mAh 18W PD,QC 3.0, QI 7.5 Вт', '18'), ('Survivor 461 Вт/ч, DC12-24В, 360W', '360'),
    ('PicoGo Qi2 5000 мАч 20W с беспроводной зарядкой 15W', '20'), ('20000mAh 65W, кабель 100W 0.5m', '65'),
    ('Power Bank 1200 mAh', None)])
def test_watts(text, value):
    assert watts(text) == value


@pytest.mark.parametrize('text, value', [
    ('УМБ 5000mAh |3USB/Type-C, PD/QC, 20W/5A|', (3, 1)), ('УМБ |1C/2A, 22.5W/3A|', (2, 1)),
    ('УМБ 22.5W PD, USB-C,2xUSB-A,Built-in USB-C+Lightning Cables', (2, 1)), ('УМБ 2xUSB-А 18W,USB-С 65W', (2, 1)),
    ('УМБ |1Type-C/1USB + Type-C cable, 165W|', (1, 1)), ('Аккумулятор USB 10000MAH GRAY', (None, None)),
    ('Повербанк 22.5W + кабель Type-C to IP white', (None, None))])
def test_ports(text, value):
    assert ports(text) == value


@pytest.mark.parametrize('text, value', [
    ('USB-A, USB-C In/Out with built-in USB-C cable', (True, ['USB Type C'])),
    ('Baseus CR11 с двумя встроенными кабелями Type-C', (True, ['USB Type C'])),
    ('Type-C+Lightning Cable, Li-Pol', (True, ['USB Type C', 'Lightning'])),
    ('Hoco J132 power bank with 3 cables', (True, [])),
    ('Baseus 22.5W + кабель Type-C to IP', (False, [])), ('FC21 with Detachable Cable 20000mAh', (False, []))])
def test_inner_cable(text, value):
    assert inner_cable(text) == value


def test_name_color_beats_param():
    f = powerbank_fields('Повербанк Proove Guardian 10000mAh Gray', '', [('Цвет', 'Черный')])
    assert f['Колір'] == ['Сірий']


def test_watch_charger_is_not_qi():
    f = powerbank_fields('УМБ HOCO Whale power bank with wireless charger for iWatch J145 1200mAh', '', [])
    assert 'Функції заряджання' not in f and f['Сумісність із Apple'] == ['Apple Watch']


def test_jump_starter_is_left_alone():
    params = [('Цвет', 'Черный')]
    assert Mapper(['387969']).apply('387969', 'Автомобильный Jump Starter 12000mAh', '', params) == ([], params)


def test_mapper_ids_and_leftovers():
    mapped, rest = Mapper(['387969']).apply('387969', 'УМБ Hoco 10000mAh 22.5W black', '', [
        ('Емкость', '10 000 mAh'), ('Выходной ток', '3000'), ('Категория', 'Техничка'), ('Вес', '195')])
    assert [m[0] for m in mapped] == ['Ємність батареї', 'Максимальна вихідна потужність', 'Колір', 'Вихідна сила струму']
    assert mapped[0][2] == 39970 and mapped[3][1] == '3'
    assert rest == [('Вес', '195')]
