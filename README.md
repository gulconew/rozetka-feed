# rozetka-feed

Собирает из YML-экспорта prom.ua два фида для Rozetka. Чехлы и защитные стёкла исключены (см. `config.json`).

- `full.xml` — полный фид для создания товаров (название, описание, фото, характеристики).
- `lite.xml` — цена, наличие и остаток. Товары, которые пропали из prom, остаются в нём с `available="false"` и `stock_quantity=0`, потому что Rozetka сама не снимает их с продажи.

Ссылки (после первого запуска):
- https://github.com/OWNER/rozetka-feed/releases/download/feeds/full.xml
- https://github.com/OWNER/rozetka-feed/releases/download/feeds/lite.xml

Отчёты `report.json` и `issues.tsv` лежат там же.

## Настройка
1. Settings → Secrets → Actions → `PROM_FEED_URL` = ссылка экспорта prom (с hash).
2. Actions → build-feeds → Run workflow.

## Правила преобразования
- Бренд пустой / PRC / China / noname → «Без бренду». Для PRC/China добавляется «Країна-виробник: Китай».
- `available` = true только при `stock_quantity` > 0.
- Повторяющиеся названия получают суффикс `(артикул)`.
- Ссылки удаляются из описаний, теги `<a>` разворачиваются.
- Параметры `Заводской номер`, `УКТЗЕД`, `Summary` и пустые параметры удаляются.
- `price_old` удаляется, если она не больше `price`.
- Товары без описания или без фото пропускаются, см. `issues.tsv`.

Локально: `python build.py prom.xml out --config config.json --state state.json`

## Категории и исключения
- `PROM_ORIG_URL` (секрет, необязательный): полная YML-выгрузка prom с группами сайта. Если он задан, чехлы и стёкла исключаются по группам сайта из неё (связь по id товара), даже когда выгрузка «Робота з Rozetka» отдаёт рубрики prom.
- `category_map.json`: `{"id категории из фида": "rz_id Rozetka"}` → атрибут `rz_id` у `<category>`.
- `test_ids.json`: закреплённый состав test.xml (60 товаров). Целые категории Rozetka добавляются в test.xml через `test_rz_ids` в `config.json`.

## Характеристики по справочнику Rozetka

Для категорий из `map_params_rz_ids` (`config.json`) характеристики prom переводятся в поля Rozetka с `paramid` и `valueid`. Правила лежат в `rz_params.py`, допустимые значения в `rz_reference/<rz_id>.json` (из кабинета: Управління товарами → Довідники). Значения не из справочника не подставляются, поле остаётся пустым. Подключены: 146341 «Зарядні пристрої», 80073 «Кабелі та адаптери» (правила в `rz_cables.py`), 387969 «Універсальні мобільні батареї» (`rz_powerbanks.py`) и 80027 «Навушники» (`rz_headphones.py`).

Тесты: `python -m pytest tests`.
