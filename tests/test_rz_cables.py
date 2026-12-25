import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from rz_cables import cable_fields, connectors, gender, length  # noqa: E402
from rz_params import Mapper  # noqa: E402

A, C, L, M = 'USB Type A', 'USB Type-C', 'Apple Lightning', 'Micro-USB'


@pytest.mark.parametrize('name, pair', [
    ('Кабель Proove USB to Type-C 3A (2m) black', ([A], [C])),
    ('Кабель BOROFONE BX42 USB to iP 2.4A, 1m', ([A], [L])),
    ('Кабель HOCO X14 USB to iP+Micro+Type-C', ([A], [L, M, C])),
    ('Кабель Wibrand Mamba 60W silicone 1m C to C White', ([C], [C])),
    ('Кабель AXAGON USB C < > USB C 3.2 Gen 2, 1m', ([C], [C])),
    ('Переходник USB 3.1 Type С > SATA III F', ([C], ['SATA'])),
    ('Кабель HDMI M - Micro M, 2.0 м', None),
    ('Переходник HDMI M > VGA F белый', (['HDMI'], ['VGA'])),
    ('Кабель Lightning REMAX Light RC-06i |1M| black', None),
])
def test_connectors(name, pair):
    assert connectors(name) == pair


@pytest.mark.parametrize('name, value', [
    ('Кабель |1.2m, 60W|', '1.2'), ('Кабель USB, 20см, белый', '0.2'), ('Кабель HDMI M M,20.0 м, V2.0', '20'),
    ('Кабель 2,5 мм2 1.5м', '1.5'), ('Кабель 100W/5A', None),
    ('Переходник HDMI F > DVI 25M', None), ('Кабель VGA 15M-15M, 10.0 м', '10'), ('Кабель USB 2.0 M/F 20.0м', '20'),
    ('Переходник USB 3.0 M > RJ45 F', None), ('Кабель USB, 25 м', '25'),
])
def test_length(name, value):
    assert length(name) == value


def test_gender():
    assert gender('Кабель HDMI M - M, 1.5 м') == 'M/M (вилка/вилка)'
    assert gender('Переходник HDMI M > VGA F') == 'M/F (вилка/розетка)'
    assert gender('Кабель Proove USB to Type-C') is None


def test_single_connector_is_not_paired():
    f = cable_fields('Кабель HOCO Lightning X25 |1m| white', '', [])
    assert f['Тип конектора 2'] == [L] and 'Тип конектора 1' not in f


def test_adapter_length_param_ignored():
    assert 'Довжина' not in cable_fields('Переходник USB Type C > HDMI F', '', [('Длина', '4.5')])


def test_current_is_not_usb_version():
    assert 'Версія USB' not in cable_fields('Кабель Micro USB 2.4A 1m', '', [])


def test_foreign_goods_untouched():
    params = [('Тип', 'Адаптер'), ('Категория', 'Техничка')]
    assert Mapper(['80073']).apply('80073', 'Беспроводной адаптер CarPlay Proove', '', params) == ([], params)


def test_mapper_ids_and_leftovers():
    mapped, rest = Mapper(['80073']).apply('80073', 'Кабель Proove USB to Type-C 3A (2m) black', '', [
        ('Длина', '2м'), ('Цвет', 'Черный'), ('Тип', 'Кабель'), ('Вес', '30 г')])
    got = {m[0]: m[1] for m in mapped}
    assert got == {'Довжина': '2', 'Колір': 'Чорний', 'Тип конектора 1': A, 'Тип конектора 2': C}
    assert all(m[2] and m[3] for m in mapped)
    assert rest == [('Вес', '30 г')]


@pytest.mark.parametrize('name', [
    'Кабель REMAX Combo Lightning/Micro USB/Type-c 3-in-1 |1.2m, 2A| black',
    'Кабель Proove Triple Connection 3 in 1 Type C + Micro USB + Lightning 1.3m black'])
def test_combo_is_one_end(name):
    f = cable_fields(name, '', [('Разъем 1', 'USB Type-A'), ('Разъем 2', 'Micro; Type-C')])
    assert set(f['Тип конектора 2']) == {L, M, C} and f.get('Тип конектора 1', [A]) == [A]


def test_brand_is_not_color():
    assert cable_fields('Кабель DisplayPort M M 2.0 м черный UGREEN 60843', '', [])['Колір'] == ['Чорний']
