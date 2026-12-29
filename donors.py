"""Склейка повторов: один постоянный оффер (offer id не меняется), цена и остаток от донора.

offer_groups.json: {"id оффера": ["id донора", ...]}. Оффер сам тоже может быть донором.
Донор выбирается при каждой сборке: самый дешёвый из тех, что в наличии.
"""
import re


def numbers(o):
    """(price, price_old, stock, available) из <offer> выгрузки prom."""
    def num(t):
        try:
            return float((t or '').strip().replace(',', '.'))
        except ValueError:
            return None
    price = num(o.findtext('price'))
    old = num(o.findtext('price_old') or o.findtext('oldprice') or o.findtext('old_price'))
    stock = max(int(num(o.findtext('stock_quantity')) or 0), 0)
    return price, old, stock, (o.get('available') or '').strip().lower() == 'true' and stock > 0


def choose(members, own_prefix='mb-', max_ratio=3):
    """members: [{'id', 'price', 'stock', 'available', 'article'}] -> (донор или None, отброшенные по цене).

    Цена в max_ratio раз ниже самой высокой в группе считается ошибкой: такой донор пропускается.
    При равной цене: свой склад, затем поставщик с настоящим остатком (больше 1), затем меньший id.
    """
    live = sorted((m for m in members if m['available'] and m['price'] and m['price'] > 0),
                  key=lambda m: (m['price'], not m['article'].startswith(own_prefix), m['stock'] <= 1, int(m['id'])))
    dropped = []
    while len(live) > 1 and live[0]['price'] * max_ratio <= live[-1]['price']:
        dropped.append(live.pop(0))
    return (live[0] if live else None), dropped


def patch(xml, price, old, stock, available):
    """Готовый <offer> из кэша с новой ценой, остатком и наличием."""
    fmt = lambda x: f'{x:.2f}'.rstrip('0').rstrip('.')
    xml = re.sub(r'(<offer id="[^"]*" available=")\w+', lambda m: m[1] + ('true' if available else 'false'), xml, count=1)
    xml = re.sub(r'\n<price_old>[^<]*</price_old>', '', xml, count=1)
    tail = f'\n<price_old>{fmt(old)}</price_old>' if old and old > price else ''
    xml = re.sub(r'<price>[^<]*</price>', lambda m: f'<price>{fmt(price)}</price>{tail}', xml, count=1)
    return re.sub(r'<stock_quantity>\d+</stock_quantity>', f'<stock_quantity>{stock}</stock_quantity>', xml, count=1)
