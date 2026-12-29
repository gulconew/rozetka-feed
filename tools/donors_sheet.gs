/** @OnlyCurrentDoc */
// Google-таблица → Расширения → Apps Script. Принимает donors.json от сборки (workflow build-feeds).
// Лист «Сейчас»: от какого поставщика везти каждый склеенный оффер. Лист «История»: каждая смена донора или цены.
const HEAD = ['ID оффера', 'Название', 'Артикул донора', 'ID донора', 'Цена', 'Остаток', 'Другие доноры в наличии', 'Обновлено'];
const LOG = ['Время', 'ID оффера', 'Название', 'Был донор', 'Стал донор', 'Была цена', 'Стала цена'];

function sheet_(name, head) {
  const book = SpreadsheetApp.getActive();
  let s = book.getSheetByName(name);
  if (!s) {
    s = book.insertSheet(name);
    s.appendRow(head);
    s.setFrozenRows(1);
  }
  return s;
}

function doPost(e) {
  const lock = LockService.getScriptLock();
  lock.waitLock(60000);
  try {
    const rows = JSON.parse(e.postData.contents);
    if (!rows.length) return ContentService.createTextOutput('ok');
    const now = new Date();
    const cur = sheet_('Сейчас', HEAD), log = sheet_('История', LOG);
    const was = {};
    if (cur.getLastRow() > 1) {
      cur.getRange(2, 1, cur.getLastRow() - 1, HEAD.length).getValues().forEach(r => { was[r[0]] = r; });
    }
    const changes = rows.filter(r => {
      const o = was[r.offer];
      return !o || String(o[2]) !== String(r.donor) || String(o[4]) !== String(r.price);
    }).map(r => {
      const o = was[r.offer] || [];
      return [now, r.offer, r.name, o[2] || '', r.donor || 'нет в наличии', o[4] || '', r.price];
    });
    if (changes.length) log.getRange(log.getLastRow() + 1, 1, changes.length, LOG.length).setValues(changes);
    if (cur.getLastRow() > 1) cur.getRange(2, 1, cur.getLastRow() - 1, HEAD.length).clearContent();
    cur.getRange(2, 1, rows.length, HEAD.length).setValues(
      rows.map(r => [r.offer, r.name, r.donor || 'нет в наличии', r.donor_id, r.price, r.stock, r.others, now]));
    return ContentService.createTextOutput('ok');
  } finally {
    lock.releaseLock();
  }
}
