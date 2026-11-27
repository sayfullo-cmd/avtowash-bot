// AvtoWash — buyurtmalarni Google Sheets'ga yozuvchi skript.
// Qo'yish: Google Sheets jadvalida  Extensions (Kengaytmalar) → Apps Script → shu kodni qo'ying.
// So'ng: Deploy → New deployment → Web app → Execute as: Me → Who has access: Anyone → Deploy.

const SECRET = 'BU_YERGA_O_ZINGIZ_PAROL_YOZING';   // hostingdagi SHEETS_SECRET bilan BIR XIL bo'lsin
const SHEET_NAME = 'Buyurtmalar';
const HEADERS = ['ID', 'Yaratilgan', 'Mijoz', 'Username', 'Telefon', 'Xizmat', 'Avto',
                 'Sana', 'Vaqt', 'Manzil', 'Lokatsiya', 'Narx (so\'m)', 'Chegirma %', 'Holat', 'Baho'];

function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(15000);
    const data = JSON.parse(e.postData.contents);
    if (data.secret !== SECRET) return out({ ok: false, error: 'secret noto\'g\'ri' });

    const ss = SpreadsheetApp.getActiveSpreadsheet();
    let sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
    if (sh.getLastRow() === 0) {
      sh.appendRow(HEADERS);
      sh.setFrozenRows(1);
      sh.getRange(1, 1, 1, HEADERS.length).setFontWeight('bold').setBackground('#1565c0').setFontColor('#ffffff');
      sh.getRange('E:E').setNumberFormat('@');   // telefon (+998...) matn bo'lsin
      sh.getRange('H:I').setNumberFormat('@');   // sana va vaqt matn bo'lsin
    }

    const row = data.row;
    let rowIndex = -1;
    const last = sh.getLastRow();
    if (last > 1) {
      const ids = sh.getRange(2, 1, last - 1, 1).getValues().map(r => String(r[0]));
      const idx = ids.indexOf(String(row[0]));
      if (idx >= 0) rowIndex = idx + 2;
    }
    if (rowIndex > 0) sh.getRange(rowIndex, 1, 1, row.length).setValues([row]);   // holat yangilandi
    else sh.appendRow(row);                                                       // yangi buyurtma
    return out({ ok: true });
  } catch (err) {
    return out({ ok: false, error: String(err) });
  } finally {
    lock.releaseLock();
  }
}

function doGet() { return out({ ok: true, info: 'AvtoWash Sheets webhook ishlayapti' }); }

function out(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}
