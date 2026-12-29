import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import donors  # noqa: E402


def m(i, price, stock=5, article='ko-1', available=True):
    return {'id': str(i), 'price': price, 'stock': stock, 'available': available, 'article': article}


def pick(*ms):
    d, dropped = donors.choose(ms)
    return d and d['id'], [x['id'] for x in dropped]


def test_cheapest_in_stock():
    assert pick(m(1, 100), m(2, 80), m(3, 50, available=False)) == ('2', [])
    assert pick(m(1, 100, available=False)) == (None, [])


def test_tie_own_stock_then_real_stock():
    assert pick(m(1, 80, 400, 'nc-1'), m(2, 80, 1, 'mb-2')) == ('2', [])
    assert pick(m(1, 80, 1, 'up-1'), m(2, 80, 30, 'ko-2')) == ('2', [])
    assert pick(m(1, 79, 1, 'up-1'), m(2, 80, 1, 'mb-2')) == ('1', [])


def test_price_three_times_lower_is_skipped():
    assert pick(m(1, 100), m(2, 300)) == ('2', ['1'])
    assert pick(m(1, 101), m(2, 300)) == ('1', [])


def offer(i, price, stock, available='true', article='ko-1', name='Кабель'):
    return (f'<offer id="{i}" available="{available}"><price>{price}</price><currencyId>UAH</currencyId><categoryId>10</categoryId>'
            f'<picture>https://e.com/{i}.jpg</picture><vendor>Hoco</vendor><article>{article}</article>'
            f'<stock_quantity>{stock}</stock_quantity><name>{name}</name><description>Опис {i}</description></offer>')


def build(tmp, *offers):
    (tmp / 'src.xml').write_text('<yml_catalog><shop><categories><category id="10">Кабелі</category></categories><offers>'
                                 + ''.join(offers) + '</offers></shop></yml_catalog>', encoding='utf-8')
    for n in ('config.json', 'name_rules.json'):
        (tmp / n).write_text(open(os.path.join(ROOT, n), encoding='utf-8').read(), encoding='utf-8')
    (tmp / 'g.json').write_text('{"1": ["2", "3"]}')
    (tmp / 'map.json').write_text('{"10": "999"}')
    subprocess.run([sys.executable, os.path.join(ROOT, 'build.py'), 'src.xml', 'out', '--groups', 'g.json', '--catmap', 'map.json',
                    '--state', 'state.json', '--anchors', 'anchors.json'], cwd=tmp, check=True, capture_output=True)
    xml = (tmp / 'out/full.xml').read_text(encoding='utf-8')
    res = {}
    for i, av, body in re.findall(r'<offer id="(\d+)" available="(\w+)">(.*?)</offer>', xml, re.S):
        g = lambda t: re.search(f'<{t}>(.*?)</{t}>', body, re.S)[1]
        res[i] = (av, g('price'), g('stock_quantity'), g('name'), 'Опис 1' in body)
    return res, json.loads((tmp / 'donors.json').read_text()), xml


def test_build_merges_and_survives_missing_anchor(tmp_path):
    r, d, _ = build(tmp_path, offer(1, 100, 5), offer(2, 80, 7, article='nc-2'), offer(3, 90, 1), offer(4, 10, 1, name='Інше'))
    assert r['1'] == ('true', '80', '7', 'Кабель', True)
    assert set(r) == {'1', '4'}
    assert d[0]['donor'] == 'nc-2' and d[0]['offer'] == '1'
    # основная карточка и самый дешёвый донор пропали из выгрузки
    r, d, xml = build(tmp_path, offer(3, 90, 1, article='mb-3'), offer(4, 10, 1, name='Інше'))
    assert r['1'] == ('true', '90', '1', 'Кабель', True) and set(r) == {'1', '4'} and d[0]['donor'] == 'mb-3'
    assert '<category id="10" rz_id="999">' in xml
    # пропали все: оффер остаётся с нулевым остатком
    r, d, _ = build(tmp_path, offer(4, 10, 1, name='Інше'))
    assert r['1'] == ('false', '90', '0', 'Кабель', True) and d[0]['donor'] == ''
    # донор вернулся
    r, _, _ = build(tmp_path, offer(2, 70, 3), offer(4, 10, 1, name='Інше'))
    assert r['1'][:3] == ('true', '70', '3')


def test_without_anchor_and_cache_donors_stay_separate(tmp_path):
    r, _, _ = build_no_donors(tmp_path)
    assert set(r) == {'2', '4'}


def build_no_donors(tmp):
    (tmp / 'donors.json').write_text('[]')
    return build(tmp, offer(2, 80, 7), offer(4, 10, 1, name='Інше'))


def test_groups_file_is_consistent():
    g = json.load(open(os.path.join(ROOT, 'offer_groups.json')))
    ids = [*g, *[x for d in g.values() for x in d]]
    assert len(ids) == len(set(ids)) and all(g.values())
