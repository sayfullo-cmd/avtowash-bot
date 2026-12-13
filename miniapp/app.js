(() => {
  const tg = window.Telegram?.WebApp;
  const apiBase = (window.AVTOWASH_API_URL || "").replace(/\/$/, "");
  const $ = id => document.getElementById(id);
  const form = $("order-form");
  let settings = null;
  if (tg) { tg.ready(); tg.expand(); tg.setHeaderColor?.("#101827"); tg.setBackgroundColor?.("#f3f6fa"); }

  function notify(text, kind = "info") {
    const box = $("message"); box.hidden = false; box.className = "message " + kind; box.textContent = text;
  }
  function money(value) { return new Intl.NumberFormat("uz-UZ").format(value) + " so'm"; }
  function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
      "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
    })[char]);
  }
  async function request(path, options = {}) {
    if (!apiBase || apiBase.includes("YOUR-AVTOWASH")) throw new Error("API manzili miniapp/config.js faylida sozlanmagan.");
    if (!tg?.initData) throw new Error("Mini App'ni AvtoWash Telegram botining ichidan oching.");
    const response = await fetch(apiBase + path, {
      ...options,
      headers: {"Content-Type":"application/json","Authorization":"tma " + tg.initData,...(options.headers || {})}
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Server bilan bog'lanib bo'lmadi.");
    return data;
  }
  function fill(select, items, label) {
    select.innerHTML = '<option value="">Tanlang</option>' + items.map(item =>
      '<option value="' + String(item.id) + '">' + label(item) + '</option>').join("");
  }
  function calculate() {
    if (!settings) return;
    const service = settings.services.find(x => x.id === $("service").value);
    const car = settings.cars.find(x => x.id === $("car").value);
    if (!service || !car) { $("price").textContent = "—"; return; }
    let total = service.price + car.extra;
    if (settings.firstOrder && !service.subscription && settings.firstOrderDiscount > 0) {
      total = Math.floor((total * (100 - settings.firstOrderDiscount) + 50) / 100);
    }
    $("price").textContent = money(total) + (settings.firstOrder && !service.subscription ? " · chegirma bilan" : "");
  }
  function renderOrders(items) {
    const root = $("orders-list");
    if (!items.length) { root.innerHTML = '<p class="muted">Hozircha buyurtmalaringiz yo‘q.</p>'; return; }
    root.innerHTML = items.map(order => {
      const status = ({new:"Yangi",confirmed:"Tasdiqlangan",done:"Bajarilgan",cancelled:"Bekor qilingan"})[order.status] || order.status;
      return '<article class="order-card"><div class="order-top"><strong>Buyurtma #' + order.id + '</strong><span>' + escapeHTML(status) + '</span></div>' +
        '<p>' + escapeHTML(order.service) + ' · ' + escapeHTML(order.car) + '</p><p>' + escapeHTML(order.date) + ' · ' + escapeHTML(order.time) + '</p>' +
        '<div class="order-bottom"><span>' + escapeHTML(order.address) + '</span><b>' + money(order.price) + '</b></div></article>';
    }).join("");
  }
  async function load() {
    try {
      settings = await request("/api/v1/config");
      fill($("service"), settings.services, x => x.name + " · " + money(x.price));
      fill($("car"), settings.cars, x => x.name + (x.extra ? " · +" + money(x.extra) : ""));
      fill($("date"), settings.dates.map(x => ({id:x})), x => x.id);
      fill($("time"), [], x => x.id);
      await loadSlots();
      calculate();
      const data = await request("/api/v1/orders"); renderOrders(data.orders);
    } catch (error) { notify(error.message, "error"); $("orders-list").innerHTML = '<p class="muted">Buyurtmalarni yuklab bo‘lmadi.</p>'; }
  }
  async function loadSlots() {
    if (!$("date").value) return;
    try {
      const data = await request("/api/v1/slots?date=" + encodeURIComponent($("date").value));
      fill($("time"), data.slots.map(x => ({id:x})), x => x.id);
    } catch (error) {
      notify(error.message, "error");
    }
  }
  $("date").addEventListener("change", loadSlots);
  ["service","car"].forEach(id => $(id).addEventListener("change", calculate));
  form.addEventListener("submit", async event => {
    event.preventDefault(); const button = $("submit"); button.disabled = true; button.textContent = "Yuborilmoqda...";
    try {
      await request("/api/v1/orders", {method:"POST",body:JSON.stringify({
        service:$("service").value,car:$("car").value,date:$("date").value,time:$("time").value,
        address:$("address").value.trim(),phone:$("phone").value.trim()
      })});
      notify("Buyurtmangiz qabul qilindi! Operator tasdiqlashini kuting.", "success");
      form.reset(); calculate(); renderOrders((await request("/api/v1/orders")).orders);
      tg?.HapticFeedback?.notificationOccurred("success");
    } catch (error) { notify(error.message, "error"); tg?.HapticFeedback?.notificationOccurred("error"); }
    finally { button.disabled = false; button.innerHTML = 'Buyurtma berish <span>→</span>'; }
  });
  load();
})();
