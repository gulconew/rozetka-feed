import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from rz_headphones import color, headphone_fields, hours  # noqa: E402
from rz_params import Mapper  # noqa: E402


@pytest.mark.parametrize('text, value', [
    ('Игровая гарнитура Defender Warhead G 185 красно черная', 'Black-Red'), ('Defender Basic 604 Black Red 63605', 'Black-Red'),
    ('Acefast T6 pink lotus 6974316281566 (розовый)', 'Pink Lotus'), ('Наушники с БТ JBL JBLT680NCBLU', 'Blue'),
    ('ONIKUMA Gaming with Blue LED X9 black', 'Black'), ('HOCO EQ6 (6942007604727) Milky white', 'Milky white'),
    ('Наушники Bluetooth Redmi Buds', None), ('Hoco EW45 Magic Cat', None), ('Blackview AirBuds 300 Ivory White', 'Ivory')])
def test_color(text, value):
    assert color(text) == value


@pytest.mark.parametrize('text, tws, value', [
    ('EQ25 |BT5.4, 40/320mAh, 7/28h| white', True, '7'), ('W53 Plus |BT5.4, 45/90H, USB-C|', False, '90'),
    ('W35 Max Joy | 90 часов, BT5.3', False, '90'), ('QCY Heroad GT2 H5GM White', False, None), ('JBL Buds 48h', True, None)])
def test_hours(text, tws, value):
    assert hours(text, tws) == value


def fields(name, *params):
    return headphone_fields(name, '', list(params))


def test_tws_name_beats_param():
    f = fields('Наушники TWS JBL Wave Flex (JBLWFLEXBLK) Black', ('Вид наушников', 'Вкладыши'), ('Версия Bluetooth', '5.2'))
    assert f['Тип навушників'] == ['TWS (2 окремо)'] and f['Тип підключення'] == ['Бездротові']
    assert f["Інтерфейс під'єднання"] == ['Bluetooth 5.2']


def test_type_c_of_wireless_is_charging():
    f = fields('Наушники HOCO Young BT headphones W54 |BT5.4, ANC, AUX, USB-C, 30h| black')
    assert f["Інтерфейс під'єднання"] == ['Bluetooth 5.4', '3.5 мм (mini-Jack)'] and f['Інтерфейс зарядки'] == ['USB Type-C']
    assert f['Тип підключення'] == ['Комбіновані'] and f['Особливості'] == ['З активним шумозаглушенням']


def test_type_c_of_wired_is_plug():
    f = fields('Наушники HOCO Type-C Delight wired digital earphone with microphone M90 |1.2M| black')
    assert f['Тип підключення'] == ['Дротові'] and f["Інтерфейс під'єднання"] == ['USB Type-C'] and f['Довжина шнура'] == ['1.2']
    assert f['Мікрофон'] == ['Розміщений на дроті'] and f['Вид'] == ['Гарнітура']


def test_three_modes():
    f = fields('Наушники Onikuma Tri Mode headphones GT887 |BT5.4/2.4G/Type-C, 20/60H| black')
    assert f["Інтерфейс під'єднання"] == ['Bluetooth 5.4', 'Радіоканал', 'USB Type-C'] and f['Тип підключення'] == ['Комбіновані']


def test_enc_is_not_anc():
    assert 'Особливості' not in fields('Наушники Amaya H650M ENC Black')


@pytest.mark.parametrize('name', ['Амбушюры магнитные для наушников HOCO W65 magnetic earmuffs Blue', 'Держатель наушников Onikuma ST-2 pink',
                                  'Умная ушная палочка Xiaomi Bebird M9 S Blue', 'БЗУ Hoco CW56 Wireless charger for Samsung Watch Black'])
def test_foreign_is_left_alone(name):
    params = [('Цвет', 'Черный')]
    assert Mapper(['80027']).apply('80027', name, '', params) == ([], params)


def test_junk_and_used_params_are_dropped():
    mapped, rest = Mapper(['80027']).apply('80027', 'Гарнитура Defender Aura 104, 2х3,5мм, Black', '', [
        ('Цвет', '094ec993-a8d4-11f0-ada9-00155d053c02'), ('Категория', 'Техничка'), ('Гарантія', '12 місяців')])
    assert ('Колір', 'Black') in [m[:2] for m in mapped] and rest == [('Гарантія', '12 місяців')]
