#!/usr/bin/env python3
"""prom.ua YML -> Rozetka: full.xml (new goods) + lite.xml (price/stock).

Usage: build.py <prom_feed.xml> <out_dir> [--config config.json] [--state state.json]
"""
import argparse, json, re, sys, html
from collections import Counter
from datetime import datetime, timezone, timedelta
from urllib.parse import quote, urlsplit, urlunsplit
from lxml import etree

import donors
from rz_params import Mapper

CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')
URL_RE = re.compile(r'(https?://\S+|www\.\S+|t\.me/\S+)', re.I)
A_TAG = re.compile(r'<a\b[^>]*>(.*?)</a>', re.I | re.S)
STYLE_TAG = re.compile(r'<(style|script)\b[^>]*>.*?</\1\s*>', re.I | re.S)
ID_RE = re.compile(r'^[A-Za-z0-9]+$')


def clean(s):
    return CTRL.sub('', s or '').strip()


def esc(s):
    return html.escape(clean(s), quote=True)


def cdata(s):
    s = clean(s).replace(']]>', ']]]]><![CDATA[>')
    return f'<![CDATA[{s}]]>'


def clean_desc(s):
    s = STYLE_TAG.sub('', s or '')
    s = A_TAG.sub(r'\1', s)
    s = URL_RE.sub('', s)
    return s


def fix_pic(u):
    u = clean(u)
    if u.startswith('http://'):
        u = 'https://' + u[7:]
    if not u.startswith('https://'):
        return None
    p = urlsplit(u)
    u = urlunsplit((p.scheme, p.netloc, quote(p.path, safe='/%'), quote(p.query, safe='=&%'), ''))
    return u if len(u) < 2000 else None


def load_categories(path):
    cats = {}
    for _, el in etree.iterparse(path, events=('end',), tag='category', huge_tree=True, resolve_entities=False):
        cats[el.get('id')] = (clean(el.text), el.get('parentId'))
        el.clear()
    return cats


def chain(cats, cid):
    out, x, g = [], cid, 0
    while x in cats and g < 15:
        out.insert(0, x)
        x = cats[x][1]
        g += 1
    return out


def iter_offers(path):
    for _, el in etree.iterparse(path, events=('end',), tag='offer', huge_tree=True, resolve_entities=False):
        yield el
        el.clear()
        while el.getprevious() is not None:
            del el.getparent()[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--state', default=None, help='state.json: offers published earlier (for lite feed)')
    ap.add_argument('--orig', default=None, help='full prom YML (shop groups, all offers): used to decide exclusion by shop group')
    ap.add_argument('--overrides', default='group_overrides.json', help='{"site_group|prom_rubric": prom_rubric}')
    ap.add_argument('--extra-cats', dest='extra_cats', default='extra_categories.json', help='{prom_rubric: name} for override targets absent in src')
    ap.add_argument('--catmap', default='category_map.json', help='{src category id: rozetka rz_id}')
    ap.add_argument('--groups', default='offer_groups.json', help='{offer id: [donor offer ids]}: duplicates merged into one offer')
    ap.add_argument('--anchors', default=None, help='anchors.json: last published XML of merged offers (used when prom drops them)')
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding='utf-8'))
    excl_roots = set(cfg['exclude_root_categories'])
    no_brand = {v.lower() for v in cfg['vendor_to_no_brand']}
    china_brand = {v.lower() for v in cfg['vendor_means_china']}
    drop_params = {p.lower() for p in cfg['drop_params']}
    max_pics = cfg.get('max_pictures', 15)
    mapper = Mapper(cfg.get('map_params_rz_ids', []))

    cats = load_categories(a.src)
    try:
        catmap = {str(k): str(v) for k, v in json.load(open(a.catmap, encoding='utf-8')).items() if v}
    except FileNotFoundError:
        catmap = {}
    # shop groups: from --orig if given (src may carry prom catalog rubrics instead of shop groups)
    group_of, group_by_code, gcats = {}, {}, cats
    article_of = {}
    if a.orig:
        gcats = load_categories(a.orig)
        for o in iter_offers(a.orig):
            g = o.findtext('categoryId')
            group_of[clean(o.get('id'))] = g
            code = clean(o.findtext('vendorCode'))
            if code:
                group_by_code[code] = g
        for o in iter_offers(a.src):
            article_of[clean(o.get('id'))] = clean(o.findtext('article') or o.findtext('vendorCode'))
    try:  # site group + prom rubric -> corrected prom rubric (reviewed by owner)
        overrides = json.load(open(a.overrides, encoding='utf-8'))
    except FileNotFoundError:
        overrides = {}
    try:
        for k, v in json.load(open(a.extra_cats, encoding='utf-8')).items():
            cats.setdefault(str(k), (v, None))
    except FileNotFoundError:
        pass

    name_excl = {str(k): re.compile(v, re.I) for k, v in cfg.get('exclude_name_in_rubric', {}).items()}
    gx = re.compile(cfg['exclude_name_global'], re.I) if cfg.get('exclude_name_global') else None
    gxg = re.compile(cfg['exclude_name_global_guard'], re.I) if cfg.get('exclude_name_global_guard') else None
    meas = cfg.get('measured_goods', {})
    meas_re = re.compile(meas['regex'], re.I) if meas.get('regex') else None
    rescue = [(re.compile(k, re.I), re.compile(g, re.I) if g else None) for k, g in cfg.get('rescue_name_in_excluded', [])]
    try: name_rules = {str(k): [(re.compile(r, re.I), str(rz), lbl) for r, rz, lbl in v]
                       for k, v in json.load(open('name_rules.json', encoding='utf-8')).items()}
    except FileNotFoundError: name_rules = {}

    def gid_of(oid):
        g = group_of.get(oid)
        if g is None:
            g = group_of.get(article_of.get(oid)) or group_by_code.get(article_of.get(oid))
        return g

    def excluded_group(gid):
        ch = chain(gcats, gid)
        return bool(ch) and gcats[ch[0]][0] in excl_roots

    def excluded(cid, oid=None):
        if not chain(cats, cid):
            return True  # categoryId missing from the category list
        if a.orig:
            gid = group_of.get(oid)
            if gid is None:  # fallback: orig file where offer id was replaced by vendorCode
                gid = group_of.get(article_of.get(oid)) or group_by_code.get(article_of.get(oid))
                if gid is not None:
                    rep['orig_matched_by_article'] += 1
            if gid is None:
                rep['not_in_orig->by_src_category'] += 1
                return excluded_group(cid) if cid in gcats else False
            return excluded_group(gid)
        return excluded_group(cid)

    # duplicates: one permanent offer per group, price/stock from the cheapest donor in stock
    try:
        groups = json.load(open(a.groups, encoding='utf-8'))
    except FileNotFoundError:
        groups = {}
    anchors_old = {}
    if a.anchors:
        try:
            anchors_old = json.load(open(a.anchors, encoding='utf-8'))
        except FileNotFoundError:
            pass
    stop_vendors = {b.lower() for b in cfg.get('stop_brands', [])}
    wanted = set(groups) | {d for ds in groups.values() for d in ds}
    found = {}
    for o in iter_offers(a.src) if wanted else ():
        oid = clean(o.get('id'))
        if oid in wanted and clean(o.findtext('vendor')).lower() not in stop_vendors:
            price, old, stock, live = donors.numbers(o)
            found[oid] = {'id': oid, 'price': price, 'old': old, 'stock': stock, 'available': live,
                          'article': clean(o.findtext('article') or o.findtext('vendorCode')), 'name': clean(o.findtext('name'))}
    donor_of, hidden, price_alerts = {}, set(), []
    for gid, ds in groups.items():
        if gid not in found and gid not in anchors_old:
            continue  # nothing to publish the offer from: leave the donors as separate offers
        best, dropped = donors.choose([found[x] for x in [gid, *ds] if x in found],
                                      cfg.get('own_stock_prefix', 'mb-'), cfg.get('donor_max_price_ratio', 3))
        donor_of[gid] = best
        hidden.update(ds)
        price_alerts += [(gid, m['id'], m['price']) for m in dropped]

    # pass 1: name counts among kept offers
    rep = Counter()
    names = Counter()
    for o in iter_offers(a.src):
        c0 = o.findtext('categoryId')
        n0 = clean(o.findtext('name'))
        if clean(o.get('id')) in hidden:
            continue
        if (not excluded(c0, clean(o.get('id'))) or any(k.search(n0) and not (g and g.search(n0)) for k, g in rescue)) and not (c0 in name_excl and name_excl[c0].search(n0)) and not (gx and gx.search(n0) and not (gxg and gxg.search(n0))):
            names[clean(o.findtext('name'))] += 1

    rep = Counter()  # reset: pass 1 counted too
    used_cats = set()
    tz = timezone(timedelta(hours=2))
    stamp = datetime.now(tz).strftime('%Y-%m-%d %H:%M')
    state_old = {}
    if a.state:
        try:
            state_old = json.load(open(a.state, encoding='utf-8'))
        except FileNotFoundError:
            pass
    state_new = {}
    test_max = cfg.get('test_offers', 60)
    test_per_root = cfg.get('test_per_root', 2)
    test_rz_ids = set(map(str, cfg.get('test_rz_ids', [])))  # whole Rozetka categories in test.xml
    test_lines, test_cats, test_by_root, test_flags = [], set(), Counter(), Counter()
    try:  # pinned test set: the same offers stay in test.xml even if categories change
        test_ids = set(json.load(open(cfg.get('test_ids_file', 'test_ids.json'), encoding='utf-8')))
    except FileNotFoundError:
        test_ids = None
    try:  # second pinned test set -> test2.xml
        test2_ids = set(json.load(open('test2_ids.json', encoding='utf-8')))
    except FileNotFoundError:
        test2_ids = set()
    test2_lines, test2_cats = [], set()

    import os
    os.makedirs(a.out, exist_ok=True)
    full_body = open(os.path.join(a.out, '.full_offers.tmp'), 'w', encoding='utf-8')
    lite_body = open(os.path.join(a.out, '.lite_offers.tmp'), 'w', encoding='utf-8')
    issues = open(os.path.join(a.out, 'issues.tsv'), 'w', encoding='utf-8')
    issues.write('offer_id\tissue\tdetail\n')
    # review of exclusion by name: what was cut / kept in those rubrics + possible leaks elsewhere
    review = open(os.path.join(a.out, 'exclusion_review.tsv'), 'w', encoding='utf-8')
    review.write('offer_id\tdecision\tprom_rubric\tname\n')
    leak_re = re.compile(cfg.get('leak_check_regex', r'чохол|чехол|захисне скло|защитное стекло|бампер|накладка|book.?case|плівка захисна'), re.I)
    susp_re = re.compile(cfg.get('suspicious_excluded_regex', r'навушник|наушник|airpods|buds|годинник|часы|watch|ноутбук|macbook|ipad pencil|стилус|автомоб|тримач|держател|кабел|зарядн|powerbank|павербанк'), re.I)
    stop_rz = {str(x) for x in cfg.get('stop_rz_ids', [])}
    excl_stop = bool(cfg.get('exclude_stop_categories', False))
    stop_brand = {b.lower() for b in cfg.get('stop_brands', [])}

    for gid, did, p in price_alerts:
        rep['donor_price_suspicious'] += 1; issues.write(f'{gid}\tdonor_price_suspicious\t{did}: {p}\n')
    anchors_new = {}

    for o in iter_offers(a.src):
        rep['src_offers'] += 1
        if clean(o.get('id')) in hidden:
            rep['merged_into_other_offer'] += 1; continue
        cid = o.findtext('categoryId')
        if excluded(cid, clean(o.get('id'))):
            nm = clean(o.findtext('name'))
            if any(k.search(nm) and not (g and g.search(nm)) for k, g in rescue):
                rep['rescued_from_excluded_by_name'] += 1
                review.write(f"{clean(o.get('id'))}\trescued_from_excluded\t{cid}\t{nm}\n")
            else:
                rep['excluded_category'] += 1
                if susp_re.search(nm):
                    review.write(f"{clean(o.get('id'))}\texcluded_category_suspicious\t{cid}\t{nm}\n")
                continue
        if gx and gx.search(clean(o.findtext('name'))) and not (gxg and gxg.search(clean(o.findtext('name')))):
            rep['excluded_by_name_global'] += 1
            review.write(f"{clean(o.get('id'))}\texcluded_by_name_global\t{cid}\t{clean(o.findtext('name'))}\n")
            continue
        if cid in name_excl:
            nm = clean(o.findtext('name'))
            if name_excl[cid].search(nm):
                rep['excluded_by_name_in_rubric'] += 1
                review.write(f"{clean(o.get('id'))}\texcluded_by_name\t{cid}\t{nm}\n")
                continue
            review.write(f"{clean(o.get('id'))}\tkept_in_rubric\t{cid}\t{nm}\n")
        elif leak_re.search(clean(o.findtext('name'))):
            review.write(f"{clean(o.get('id'))}\tkept_name_looks_like_case\t{cid}\t{clean(o.findtext('name'))}\n")
        oid = clean(o.get('id'))
        if overrides:
            new = overrides.get(f'{gid_of(oid)}|{cid}')
            if new and new in cats and new != cid:
                cid = new
                rep['category_overridden_by_site_group'] += 1
        if not ID_RE.match(oid):
            rep['skip_bad_id'] += 1; issues.write(f'{oid}\tbad_id\t\n'); continue
        try:
            price = float(clean(o.findtext('price')).replace(',', '.'))
        except ValueError:
            rep['skip_no_price'] += 1; issues.write(f'{oid}\tno_price\t\n'); continue
        if price <= 0:
            rep['skip_no_price'] += 1; issues.write(f'{oid}\tzero_price\t\n'); continue
        try:
            stock = int(float(clean(o.findtext('stock_quantity') or '0')))
        except ValueError:
            stock = 0
        stock = max(stock, 0)
        available = clean(o.get('available')).lower() == 'true' and stock > 0
        if clean(o.get('available')).lower() == 'true' and stock == 0:
            rep['available_but_zero_stock->false'] += 1
        old = o.findtext('price_old') or o.findtext('oldprice') or o.findtext('old_price')
        try:
            old = float(clean(old).replace(',', '.')) if old else None
        except ValueError:
            old = None
        if old is not None and old <= price:
            old = None; rep['price_old_dropped'] += 1
        cur = clean(o.findtext('currencyId')) or 'UAH'
        if oid in donor_of:
            d = donor_of[oid]
            if d:
                price, stock, available = d['price'], d['stock'], True
                old = d['old'] if d['old'] and d['old'] > price else None
            else:
                stock, available = 0, False

        # params
        params = []
        has_country = False
        for p in o.findall('param'):
            n, v = clean(p.get('name')), clean(p.text)
            if not n or not v or n.lower() in drop_params:
                continue
            if len(v) > 500:
                v = v[:500]
            if n.lower() in ('країна-виробник', 'страна-производитель', 'страна производитель'):
                has_country = True
            params.append((n, v))

        flags = []
        vendor = clean(o.findtext('vendor'))
        vl = vendor.lower()
        if vl in stop_brand:
            rep['excluded_stop_brand'] += 1; issues.write(f'{oid}\tstop_brand\t{vendor}\n'); continue
        if not vendor:
            vendor = 'Без бренду'; rep['vendor_empty->no_brand'] += 1; flags.append('empty_vendor')
            if not has_country:
                issues.write(f'{oid}\tno_brand_no_country\tvendor was empty\n')
        elif vl in china_brand:
            vendor = 'Без бренду'; rep['vendor_china->no_brand'] += 1; flags.append('china')
            if not has_country:
                params.append(('Країна-виробник', 'Китай')); has_country = True
        elif vl in no_brand:
            vendor = 'Без бренду'; rep['vendor_noname->no_brand'] += 1
            if not has_country:
                issues.write(f'{oid}\tno_brand_no_country\tvendor was {vl}\n')

        name = clean(o.findtext('name'))
        name_ua = clean(o.findtext('name_ua'))
        article = clean(o.findtext('article') or o.findtext('vendorCode'))
        if names[name] > 1:
            suffix = f' ({article or oid})'
            name = (name[:255 - len(suffix)] + suffix)
            if name_ua:
                name_ua = name_ua[:255 - len(suffix)] + suffix
            rep['name_dedup'] += 1; flags.append('dedup')
        if meas_re and (meas_re.search(name) or meas_re.search(name_ua)):
            # measured goods (price per metre etc.): Rozetka wants the sold quantity stated explicitly
            unit = meas.get('unit_label', '1 м')
            def fix(t):
                t = meas_re.sub('', t)
                t = re.sub(r'\(\s*\)', ' ', t); t = re.sub(r'[\s_]+\)', ')', t); t = re.sub(r'\(\s+', '(', t)
                t = re.sub(r'\s+,', ',', t); t = re.sub(r',\s*,', ',', t); t = re.sub(r'\s{2,}', ' ', t).strip(' ,')
                return f"{t}, {unit}" if t else t
            name, name_ua = fix(name), fix(name_ua)
            dropn = {x.lower() for x in meas.get('drop_params', [])}
            params = [(n, v) for n, v in params if n.lower() not in dropn] + [(meas.get('length_param', 'Довжина'), unit)]
            rep['measured_goods_fixed'] += 1; issues.write(f'{oid}\tmeasured_goods\tsold per {unit}\n')
        name, name_ua = name[:255], name_ua[:255]
        for rx, rz, lbl in name_rules.get(cid, ()):
            if rx.search(name) or rx.search(name_ua):
                vid = f'{cid}0{rz}'  # numeric id: Rozetka expects digits
                if vid not in cats:
                    cats[vid] = (f'{cats[cid][0]} / {lbl}', cats[cid][1]); catmap[vid] = rz
                cid = vid; rep['category_by_name_rule'] += 1
                break
        if stop_rz and catmap.get(cid) in stop_rz:
            rep['in_stop_category'] += 1
            issues.write(f'{oid}\tstop_category\t{catmap.get(cid)}\n')
            if excl_stop:
                rep['excluded_stop_category'] += 1; continue

        d_ru, d_ua = o.findtext('description') or '', o.findtext('description_ua') or ''
        d_ru, d_ua = STYLE_TAG.sub('', d_ru), STYLE_TAG.sub('', d_ua)
        d_ru2, d_ua2 = clean_desc(d_ru), clean_desc(d_ua)
        if d_ru2 != d_ru or d_ua2 != d_ua:
            rep['desc_links_removed'] += 1; flags.append('links')
        if not clean(d_ru2) and not clean(d_ua2):
            rep['skip_no_description'] += 1; issues.write(f'{oid}\tno_description\t\n'); continue

        pics = []
        for p in o.findall('picture'):
            u = fix_pic(p.text)
            if u and u not in pics:
                pics.append(u)
        pics = pics[:max_pics]
        if not pics:
            rep['skip_no_picture'] += 1; issues.write(f'{oid}\tno_picture\t\n'); continue

        mapped = []
        if catmap.get(cid) in mapper:  # characteristics -> Rozetka reference fields
            mapped, params = mapper.apply(catmap[cid], name, name_ua, params)
            rep['params_mapped_offers'] += bool(mapped); rep['params_mapped_fields'] += len(mapped)

        url = clean(o.findtext('url'))[:500]

        used_cats.update(chain(cats, cid))
        av = 'true' if available else 'false'
        price_s = f'{price:.2f}'.rstrip('0').rstrip('.')
        lines = [f'<offer id="{oid}" available="{av}">']
        if url: lines.append(f'<url>{esc(url)}</url>')
        lines.append(f'<price>{price_s}</price>')
        if old: lines.append(f'<price_old>{old:.2f}'.rstrip('0').rstrip('.') + '</price_old>')
        lines += [f'<currencyId>{esc(cur)}</currencyId>', f'<categoryId>{esc(cid)}</categoryId>']
        lines += [f'<picture>{esc(u)}</picture>' for u in pics]
        lines.append(f'<vendor>{esc(vendor)}</vendor>')
        if article: lines.append(f'<article>{esc(article)}</article>')
        lines.append(f'<stock_quantity>{stock}</stock_quantity>')
        lines.append(f'<name>{esc(name)}</name>')
        if name_ua: lines.append(f'<name_ua>{esc(name_ua)}</name_ua>')
        lines.append(f'<description>{cdata(d_ru2 or d_ua2)}</description>')
        if clean(d_ua2): lines.append(f'<description_ua>{cdata(d_ua2)}</description_ua>')
        lines += [f'<param name="{esc(n)}" paramid="{pid}" valueid="{vid}">{esc(v)}</param>' for n, v, pid, vid in mapped]
        lines += [f'<param name="{esc(n)}">{esc(v)}</param>' for n, v in params]
        lines.append('</offer>')
        if oid in donor_of:
            rep['merged_offers'] += 1; rep['merged_offers_available'] += available
            anchors_new[oid] = {'xml': '\n'.join(lines), 'price': price, 'currencyId': cur, 'categoryId': cid,
                                'cats': [[c, *cats[c], catmap.get(c)] for c in chain(cats, cid)],
                                'test': bool(mapped and catmap.get(cid) in test_rz_ids)}
        full_body.write('\n'.join(lines) + '\n')
        # small test feed: a couple of offers per root category + a few edge cases
        root_name = cats[chain(cats, cid)[0]][0]
        if test_ids is not None:
            pick = oid in test_ids or oid in test2_ids  # one price-list per shop: batch 2 rides in test.xml too
        else:
            pick = available and len(test_lines) < test_max and (
                test_by_root[root_name] < test_per_root or any(test_flags[f] < 2 for f in flags))
        if mapped and catmap.get(cid) in test_rz_ids:
            pick = True
        if oid in test2_ids:
            test2_lines.append('\n'.join(lines) + '\n'); test2_cats.update(chain(cats, cid))
        if pick:
            test_lines.append('\n'.join(lines) + '\n')
            test_cats.update(chain(cats, cid))
            test_by_root[root_name] += 1
            for f in flags:
                test_flags[f] += 1

        lite = [f'<offer id="{oid}" available="{av}">', f'<price>{price_s}</price>']
        if old: lite.append(f'<price_old>{old:.2f}'.rstrip('0').rstrip('.') + '</price_old>')
        lite += [f'<currencyId>{esc(cur)}</currencyId>', f'<categoryId>{esc(cid)}</categoryId>',
                 f'<stock_quantity>{stock}</stock_quantity>', '</offer>']
        lite_body.write(''.join(lite) + '\n')
        state_new[oid] = {'price': price_s, 'currencyId': cur, 'categoryId': cid}
        rep['kept'] += 1
        rep['kept_available'] += available

    # merged offers whose own card is gone from prom: keep the id alive on cached content
    for gid, c in anchors_old.items():
        if gid not in donor_of or gid in found:
            continue
        for k, n, p, rz in c['cats']:
            cats.setdefault(k, (n, p))
            if rz: catmap.setdefault(k, rz)
        cid, d = c['categoryId'], donor_of[gid]
        price, old, stock = (d['price'], d['old'], d['stock']) if d else (c['price'], None, 0)
        xml = donors.patch(c['xml'], price, old, stock, bool(d))
        anchors_new[gid] = {**c, 'xml': xml, 'price': price}
        full_body.write(xml + '\n'); used_cats.update(chain(cats, cid))
        if c['test']:
            test_lines.append(xml + '\n'); test_cats.update(chain(cats, cid))
        price_s = f'{price:.2f}'.rstrip('0').rstrip('.')
        lite_body.write(f'<offer id="{gid}" available="{"true" if d else "false"}"><price>{price_s}</price><currencyId>{c["currencyId"]}</currencyId><categoryId>{cid}</categoryId><stock_quantity>{stock}</stock_quantity></offer>\n')
        state_new[gid] = {'price': price_s, 'currencyId': c['currencyId'], 'categoryId': cid}
        rep['kept'] += 1; rep['kept_available'] += bool(d)
        rep['merged_offers'] += 1; rep['merged_offers_available'] += bool(d); rep['merged_offers_from_cache'] += 1

    # offers that disappeared from prom since last run -> out of stock in lite feed
    for oid, s in state_old.items():
        if oid in state_new:
            continue
        cid = s['categoryId']
        if cid in cats:
            used_cats.update(chain(cats, cid))
        lite_body.write(f'<offer id="{oid}" available="false"><price>{s["price"]}</price><currencyId>{s["currencyId"]}</currencyId><categoryId>{cid}</categoryId><stock_quantity>0</stock_quantity></offer>\n')
        state_new[oid] = s  # keep remembering it
        rep['lite_gone_marked_out_of_stock'] += 1

    full_body.close(); lite_body.close(); issues.close(); review.close()

    def head_for(cset):
        cat_xml = []
        for cid in sorted(cset, key=lambda x: (len(chain(cats, x)), x)):
            n, p = cats[cid]
            pa = f' parentId="{p}"' if p and p in cset else ''
            rz = f' rz_id="{esc(catmap[cid])}"' if cid in catmap else ''
            cat_xml.append(f'<category id="{cid}"{pa}{rz}>{esc(n)}</category>')
        return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<yml_catalog date="{stamp}">\n<shop>\n<name>{esc(cfg.get("shop_name", ""))}</name>\n'
            f'<company>{esc(cfg.get("company", ""))}</company>\n<url>{esc(cfg.get("shop_url", ""))}</url>\n'
            '<currencies><currency id="UAH" rate="1"/></currencies>\n<categories>\n' + '\n'.join(cat_xml) +
            '\n</categories>\n<offers>\n')
    head = head_for(used_cats)
    tail = '</offers>\n</shop>\n</yml_catalog>\n'
    for kind in ('full', 'lite'):
        tmp = os.path.join(a.out, f'.{kind}_offers.tmp')
        with open(os.path.join(a.out, f'{kind}.xml'), 'w', encoding='utf-8') as w, open(tmp, encoding='utf-8') as r:
            w.write(head)
            for chunk in iter(lambda: r.read(1 << 20), ''):
                w.write(chunk)
            w.write(tail)
        os.remove(tmp)
    with open(os.path.join(a.out, 'test.xml'), 'w', encoding='utf-8') as w:
        w.write(head_for(test_cats) + ''.join(test_lines) + tail)
    with open(os.path.join(a.out, 'test2.xml'), 'w', encoding='utf-8') as w:
        w.write(head_for(test2_cats) + ''.join(test2_lines) + tail)
    rep['test2_offers'] = len(test2_lines)
    rep['test_offers'] = len(test_lines)
    rep['test_roots'] = len(test_by_root)
    if a.state:
        json.dump(state_new, open(a.state, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    if a.anchors:
        json.dump(anchors_new, open(a.anchors, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    if donor_of:  # for the private Google Sheet, not published to the release
        with open('donors.json', 'w', encoding='utf-8') as w:
            json.dump([{'offer': g, 'name': (found.get(g) or found.get(groups[g][0]) or {}).get('name', ''),
                        'donor': d['article'] if d else '', 'donor_id': d['id'] if d else '',
                        'price': d['price'] if d else '', 'stock': d['stock'] if d else 0,
                        'others': ', '.join(f"{found[x]['article']}: {found[x]['price']:g}" for x in [g, *groups[g]]
                                            if x in found and found[x]['available'] and d and x != d['id'])}
                       for g, d in donor_of.items() if g in anchors_new], w, ensure_ascii=False)
    rep['categories'] = len(used_cats)
    rep['categories_with_rz_id'] = sum(1 for c in used_cats if c in catmap)
    json.dump(dict(rep), open(os.path.join(a.out, 'report.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(dict(rep), ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
