const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
  tg.setHeaderColor?.("#000000");
  tg.setBackgroundColor?.("#000000");
}

const state = {
  initData: tg?.initData || "",
  user: null,
  rates: { ton_rub: 80.81, stars_per_ton: 47.619 },
  depositWallet: "",
  activeTab: "market",
  market: {
    currency: "TON",
    sort: "price_asc",
    collection: "all",
    lots: [],
    collections: [],
    visibleCount: 40,
  },
  offers: { segment: "sent", sent: [], incoming: [] },
  top: { segment: "deals", deals: [], buyers: [] },
  balance: { ton: 0, rub: 0, memo: "", history: [], swapFrom: "TON" },
  profile: { segment: "inventory", my_gifts: [], listed_gifts: [], favorites: [] },
};

const TAB_TITLES = {
  market: "Витрина",
  offers: "Офферы",
  top: "Топ",
  balance: "Баланс",
  profile: "Профиль",
};

const I18N = {
  ru: {
    tabs: { market: "Витрина", offers: "Офферы", top: "Топ", balance: "Баланс", profile: "Профиль" },
    sort: "Сортировка",
    collection: "Коллекция",
    sent: "Отправленные",
    incoming: "Входящие",
    create_offer: "+ Создать оффер",
    deals: "Сделки",
    buyers: "Покупатели",
    sample_data: "Примеры данных",
    deposit: "+ Пополнить",
    withdraw: "↑ Вывести",
    swap_title: "Обмен",
    give: "Отдаёте",
    get: "Получаете",
    swap_btn: "Обменять",
    history_title: "История",
    bought: "Куплено",
    sold: "Продано",
    turnover: "Оборот",
    balance_label: "Баланс",
    my_gifts: "Мои подарки",
    listed_gifts: "Выставленные",
    favorites: "Избранное",
    add_gift_hint: "Добавьте подарок кнопкой ниже, и выставьте его за любую цену.",
    add_btn: "Добавить",
    settings: "Настройки",
    language: "Язык",
    currency: "Валюта",
  },
  en: {
    tabs: { market: "Market", offers: "Offers", top: "Top", balance: "Balance", profile: "Profile" },
    sort: "Sort",
    collection: "Collection",
    sent: "Sent",
    incoming: "Incoming",
    create_offer: "+ Create Offer",
    deals: "Deals",
    buyers: "Buyers",
    sample_data: "Sample data",
    deposit: "+ Deposit",
    withdraw: "↑ Withdraw",
    swap_title: "Swap",
    give: "You send",
    get: "You receive",
    swap_btn: "Swap",
    history_title: "History",
    bought: "Bought",
    sold: "Sold",
    turnover: "Turnover",
    balance_label: "Balance",
    my_gifts: "My Gifts",
    listed_gifts: "Listed",
    favorites: "Favorites",
    add_gift_hint: "Add a gift using the button below and list it for any price.",
    add_btn: "Add",
    settings: "Settings",
    language: "Language",
    currency: "Currency",
  }
};

function currentLang() {
  return state.user?.language === "en" ? "en" : "ru";
}

function applyLanguage() {
  const lang = currentLang();
  const t = I18N[lang];
  TAB_TITLES.market = t.tabs.market;
  TAB_TITLES.offers = t.tabs.offers;
  TAB_TITLES.top = t.tabs.top;
  TAB_TITLES.balance = t.tabs.balance;
  TAB_TITLES.profile = t.tabs.profile;
  document.getElementById("header-subtitle").textContent = TAB_TITLES[state.activeTab] || "";

  document.querySelectorAll(".nav-item").forEach((b) => {
    const sp = b.querySelector("span");
    if (sp && t.tabs[b.dataset.tab]) sp.textContent = t.tabs[b.dataset.tab];
  });
  document.getElementById("sort-label").textContent = t.sort;
  if (state.market.collection === "all") document.getElementById("collection-label").textContent = t.collection;
  document.querySelector('#offers-segment [data-seg="sent"]').textContent = t.sent;
  document.querySelector('#offers-segment [data-seg="incoming"]').textContent = t.incoming;
  document.getElementById("btn-create-offer").textContent = t.create_offer;
  document.querySelector('#top-segment [data-seg="deals"]').textContent = t.deals;
  document.querySelector('#top-segment [data-seg="buyers"]').textContent = t.buyers;
  document.getElementById("btn-open-deposit").textContent = t.deposit;
  document.getElementById("btn-open-withdraw").textContent = t.withdraw;
  document.getElementById("btn-do-swap").textContent = t.swap_btn;
  document.querySelector('#profile-segment [data-seg="inventory"]').textContent = t.my_gifts;
  document.querySelector('#profile-segment [data-seg="listed"]').textContent = t.listed_gifts;
  document.querySelector('#profile-segment [data-seg="favorites"]').textContent = t.favorites;
  document.querySelector(".profile-add-text").textContent = t.add_gift_hint;
  document.querySelector("#btn-add-gift span:last-child").textContent = t.add_btn;
  document.querySelector("#btn-setting-lang .settings-label").textContent = t.language;
  document.querySelector("#btn-setting-curr .settings-label").textContent = t.currency;
}

function fmtTon(n) {
  const num = Number(n);
  return Number.isInteger(num) ? String(num) : num.toFixed(2).replace(/\.?0+$/, "");
}

function fmtInt(n) {
  return Math.round(Number(n)).toLocaleString("ru-RU");
}

function giftSlug(name) {
  return String(name || "")
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");
}

const COLLECTION_FALLBACK_NUM = {
  "bdaycandle": 10421, "deskcalendar": 4120, "candycane": 12450, "cookieheart": 33190,
  "gingercookie": 22104, "sleighbell": 18420, "partysparkler": 9812, "jesterhat": 14220,
  "starnotepad": 7721, "holidaydrink": 15902, "snowmittens": 8410, "lunarsnake": 36270,
  "lolpop": 165425, "bigyear": 71531, "whipcupcake": 11205, "spicedwine": 6432,
  "homemadecake": 8830, "easteregg": 1502, "petsnake": 19032, "tamagadget": 5210,
  "jellybunny": 5412, "recordplayer": 3920, "tophat": 3210, "witchhat": 7190,
  "toybear": 4812, "spyagaric": 2150, "evileye": 3104, "crystalball": 1904,
  "vintagecigar": 4110, "signetring": 1122, "scaredcat": 754, "diamondring": 612,
  "astralshard": 318, "preciouspeach": 290, "sakuraflower": 49643, "algorithmcup": 64,
  "lowrider": 16593, "lootbag": 5888, "durovscap": 1896, "plushpepe": 934
};

function giftFallbackUrl(name) {
  const slug = giftSlug(name);
  const num = COLLECTION_FALLBACK_NUM[slug] || 1;
  return `https://nft.fragment.com/gift/${slug}-${num}.medium.jpg`;
}

function giftImageUrl(name, number) {
  return `https://nft.fragment.com/gift/${giftSlug(name)}-${number}.medium.jpg`;
}

function offerImageUrl(nftInput) {
  const raw = String(nftInput || "").trim();
  const m = raw.match(/t\.me\/nft\/([A-Za-z0-9_-]+)/i);
  if (m) return `https://nft.fragment.com/gift/${m[1].toLowerCase()}.medium.jpg`;
  const m2 = raw.match(/^([A-Za-z\s']+?)\s*#(\d+)$/);
  if (m2) return giftImageUrl(m2[1], m2[2]);
  return "";
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 2400);
}

async function api(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    "X-Telegram-Init-Data": state.initData,
    ...(options.headers || {}),
  };
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Ошибка запроса");
  }
  return data;
}

function tonIcon(size = 13) {
  return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M4.5 6.5L12 19.5L19.5 6.5C19.8 5.9 19.4 5.2 18.7 5.2H5.3C4.6 5.2 4.2 5.9 4.5 6.5Z"/><path d="M12 5.2V19.5"/></svg>`;
}

function switchTab(tab) {
  state.activeTab = tab;
  document.getElementById("header-subtitle").textContent = TAB_TITLES[tab] || "";
  document.querySelectorAll(".tab-view").forEach((s) => s.classList.remove("active"));
  document.getElementById(`tab-${tab}`).classList.add("active");
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));

  if (tab === "market") loadMarket();
  if (tab === "offers") loadOffers();
  if (tab === "top") loadTop();
  if (tab === "balance") loadBalance();
  if (tab === "profile") loadProfile();
}

async function initAuth() {
  const data = await api("/api/auth", { method: "POST" });
  state.user = data.user;
  state.rates = data.rates;
  state.depositWallet = data.deposit_wallet;
  if (data.user.display_currency) {
    state.market.currency = data.user.display_currency;
  }
  updateHeaderBalance();
  applyLanguage();
}

function updateHeaderBalance() {
  if (!state.user) return;
  document.getElementById("header-ton-balance").textContent = fmtTon(state.user.ton_balance);
}

/* Market Tab */
async function loadMarket() {
  const q = new URLSearchParams({
    collection: state.market.collection,
    sort: state.market.sort,
  });
  const data = await api(`/api/market?${q.toString()}`);
  state.market.lots = data.lots;
  state.market.collections = data.collections;
  state.market.visibleCount = 40;
  renderMarket();
}

function renderMarket() {
  document.getElementById("market-count").textContent = `${state.market.lots.length} лотов`;
  document.querySelectorAll("#market-currency-switch .curr-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.curr === state.market.currency);
  });

  const grid = document.getElementById("market-grid");
  if (!state.market.lots.length) {
    grid.innerHTML = `<div class="empty-text" style="grid-column:span 2">Лоты не найдены</div>`;
    return;
  }

  const slice = state.market.lots.slice(0, state.market.visibleCount);
  grid.innerHTML = slice
    .map((lot) => {
      let mainPrice = `${tonIcon(13)} ${fmtTon(lot.price_ton)}`;
      if (state.market.currency === "STARS") mainPrice = `★ ${fmtInt(lot.price_stars)}`;
      if (state.market.currency === "RUB") mainPrice = `₽ ${fmtInt(lot.price_rub)}`;

      const imgSrc = giftImageUrl(lot.name, lot.number);

      return `
      <div class="lot-card" data-lot-id="${lot.id}">
        <div class="lot-art" style="background: ${lot.bg_gradient}">
          <img class="lot-img" src="${imgSrc}" alt="${lot.name}" loading="lazy" onerror="this.onerror=null;this.src=giftFallbackUrl('${lot.name.replace(/'/g, "")}');" />
          <button class="lot-fav-btn ${lot.is_favorite ? "active" : ""}" data-fav-id="${lot.id}" aria-label="Избранное">
            ${lot.is_favorite ? "♥" : "♡"}
          </button>
        </div>
        <div class="lot-body">
          <div class="lot-title">${lot.name} <span class="lot-num">#${lot.number}</span></div>
          <button class="lot-buy-btn" data-buy-id="${lot.id}">${mainPrice}</button>
          <div class="lot-subprices">★ ${fmtInt(lot.price_stars)} · ₽ ${fmtInt(lot.price_rub)}</div>
        </div>
      </div>`;
    })
    .join("");

  grid.querySelectorAll("[data-fav-id]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.stopPropagation();
      const id = Number(btn.dataset.favId);
      const res = await api("/api/market/favorite", {
        method: "POST",
        body: JSON.stringify({ gift_id: id }),
      });
      btn.classList.toggle("active", res.is_favorite);
      btn.textContent = res.is_favorite ? "♥" : "♡";
    });
  });

  if (state.market.lots.length > state.market.visibleCount) {
    const moreBtn = document.createElement("button");
    moreBtn.className = "btn-dark mt-14";
    moreBtn.style.gridColumn = "span 2";
    moreBtn.textContent = `Показать ещё (${state.market.lots.length - state.market.visibleCount})`;
    moreBtn.onclick = () => {
      state.market.visibleCount += 40;
      renderMarket();
    };
    grid.appendChild(moreBtn);
  }

  grid.querySelectorAll(".lot-card").forEach((card) => {
    card.addEventListener("click", () => {
      const id = Number(card.dataset.lotId);
      const lot = state.market.lots.find((l) => l.id === id);
      if (lot) openLotModal(lot);
    });
  });
}

function openLotModal(lot) {
  const imgSrc = giftImageUrl(lot.name, lot.number);
  openModal(`${lot.name} #${lot.number}`, `
    <div class="lot-art" style="background:${lot.bg_gradient}; border-radius:16px; height:220px;">
      <img class="lot-img" src="${imgSrc}" alt="${lot.name}" />
    </div>
    <div class="copy-card">
      <div class="copy-row"><span>Коллекция</span><strong>${lot.collection}</strong></div>
      <div class="copy-row mt-14"><span>Цена</span><strong>${fmtTon(lot.price_ton)} TON (≈ ${fmtInt(lot.price_rub)} ₽)</strong></div>
    </div>
    <button class="btn-peach mt-14" id="modal-buy-ton">Купить за ${fmtTon(lot.price_ton)} TON</button>
    <button class="btn-dark mt-14" id="modal-buy-rub">Купить за ${fmtInt(lot.price_rub)} ₽</button>
    <button class="btn-dark mt-14" id="modal-make-offer">Предложить свою цену (оффер)</button>
  `);

  document.getElementById("modal-buy-ton").onclick = async () => {
    try {
      const res = await api("/api/market/buy", {
        method: "POST",
        body: JSON.stringify({ gift_id: lot.id, currency: "TON" }),
      });
      state.user = res.user;
      updateHeaderBalance();
      closeModal();
      showToast("Подарок куплен и добавлен в профиль!");
      loadMarket();
    } catch (err) {
      showToast(err.message);
    }
  };

  document.getElementById("modal-buy-rub").onclick = async () => {
    try {
      const res = await api("/api/market/buy", {
        method: "POST",
        body: JSON.stringify({ gift_id: lot.id, currency: "RUB" }),
      });
      state.user = res.user;
      updateHeaderBalance();
      closeModal();
      showToast("Подарок куплен за ₽ и добавлен в профиль!");
      loadMarket();
    } catch (err) {
      showToast(err.message);
    }
  };

  document.getElementById("modal-make-offer").onclick = () => {
    const slug = `${giftSlug(lot.name)}-${lot.number}`;
    openCreateOfferModal(`t.me/nft/${slug}`);
  };
}

/* Offers Tab */
async function loadOffers() {
  const data = await api("/api/offers");
  state.offers.sent = data.sent;
  state.offers.incoming = data.incoming;
  renderOffers();
}

function renderOffers() {
  const list = document.getElementById("offers-list");
  const items = state.offers[state.offers.segment] || [];
  if (!items.length) {
    list.innerHTML = `<div class="empty-text">${
      state.offers.segment === "sent" ? "Ты ещё не отправлял офферов." : "Входящих офферов пока нет."
    }</div>`;
    return;
  }

  list.innerHTML = items
    .map((o) => {
      const title = o.gift_title || (o.gift_name ? `${o.gift_name} #${o.gift_number}` : "NFT Подарок");
      const targetMeta = o.receiver_username ? `Кому: @${o.receiver_username} · ` : "";
      const fromMeta = o.sender_username ? `От: @${o.sender_username} · ` : "";
      const preview = offerImageUrl(o.nft_link || title);
      return `
      <div class="offer-card">
        <div style="display:flex;align-items:center;gap:10px;min-width:0;">
          ${preview ? `<div class="top-thumb"><img src="${preview}" alt="" /></div>` : ""}
          <div style="min-width:0;">
            <div class="top-name">${title}</div>
            <div class="top-sub">${state.offers.segment === "sent" ? targetMeta : fromMeta}${fmtTon(o.amount_ton)} TON · ${o.status}</div>
          </div>
        </div>
        <div>
          ${
            o.status === "pending" && state.offers.segment === "sent"
              ? `<button class="btn-copy" data-offer-cancel="${o.id}">Отменить</button>`
              : o.status === "pending" && state.offers.segment === "incoming"
              ? `<button class="btn-copy" data-offer-accept="${o.id}">Принять</button>`
              : ""
          }
        </div>
      </div>`;
    })
    .join("");

  list.querySelectorAll("[data-offer-cancel]").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/offers/${b.dataset.offerCancel}/action`, {
        method: "POST",
        body: JSON.stringify({ action: "cancel" }),
      });
      loadOffers();
    };
  });
  list.querySelectorAll("[data-offer-accept]").forEach((b) => {
    b.onclick = () => {
      openModal("Добавьте подарок", `
        <p style="color:var(--text-muted);font-size:14px;margin:0 0 14px;">
          Чтобы принять оффер, сначала добавьте подарок в инвентарь маркета через @PlayerokReserve.
        </p>
        <button class="btn-peach" id="btn-offer-add-gift">Добавить</button>
        <button class="btn-dark mt-14" id="btn-offer-close">Закрыть</button>
      `);
      document.getElementById("btn-offer-add-gift").onclick = () => {
        const url = "https://t.me/PlayerokReserve";
        if (tg?.openTelegramLink) tg.openTelegramLink(url);
        else window.open(url, "_blank");
      };
      document.getElementById("btn-offer-close").onclick = closeModal;
    };
  });
}

function openCreateOfferModal(prefillNft = "") {
  openModal("Создать оффер", `
    <div class="copy-label">Ссылка или название NFT (например: t.me/nft/LunarSnake-36270)</div>
    <div class="modal-input-box">
      <input id="offer-nft-input" type="text" value="${prefillNft}" placeholder="t.me/nft/..." class="modal-input" style="font-size:15px;" />
    </div>
    <div id="offer-nft-preview" style="margin-top:10px;"></div>
    <div class="copy-label mt-14">Юзернейм получателя</div>
    <div class="modal-input-box">
      <input id="offer-username-input" type="text" placeholder="@username" class="modal-input" style="font-size:15px;" />
    </div>
    <div class="copy-label mt-14">Цена оффера (TON)</div>
    <div class="modal-input-box">
      <input id="offer-amount-input" type="number" step="0.01" min="0.1" placeholder="5.00" class="modal-input" />
      <span>TON</span>
    </div>
    <button class="btn-peach mt-14" id="btn-submit-offer">Отправить оффер</button>
  `);

  const nftInp = document.getElementById("offer-nft-input");
  const previewBox = document.getElementById("offer-nft-preview");
  const updatePreview = () => {
    const url = offerImageUrl(nftInp.value);
    if (url) {
      previewBox.innerHTML = `<div class="copy-card" style="display:flex;align-items:center;gap:12px;margin-top:0;"><div class="top-thumb"><img src="${url}" alt="NFT" /></div><div class="top-sub">Превью NFT</div></div>`;
    } else {
      previewBox.innerHTML = "";
    }
  };
  nftInp.addEventListener("input", updatePreview);
  updatePreview();

  document.getElementById("btn-submit-offer").onclick = async () => {
    const nftInput = nftInp.value.trim();
    const receiverUsername = document.getElementById("offer-username-input").value.trim();
    const amount = Number(document.getElementById("offer-amount-input").value);
    try {
      await api("/api/offers", {
        method: "POST",
        body: JSON.stringify({
          nft_input: nftInput,
          receiver_username: receiverUsername,
          amount_ton: amount,
        }),
      });
      closeModal();
      showToast("Оффер отправлен!");
      loadOffers();
    } catch (err) {
      showToast(err.message);
    }
  };
}

/* Top Tab */
async function loadTop() {
  const data = await api("/api/top");
  state.top.deals = data.deals;
  state.top.buyers = data.buyers;
  renderTop();
}

function renderTop() {
  const list = document.getElementById("top-list");
  if (state.top.segment === "deals") {
    list.innerHTML = state.top.deals
      .map(
        (d, idx) => `
      <div class="top-card">
        <div class="top-rank">${idx + 1}</div>
        <div class="top-thumb" style="background: ${d.bg_gradient}">
          <img src="${giftImageUrl(d.gift_name, d.gift_number)}" alt="${d.gift_name}" loading="lazy" />
        </div>
        <div class="top-info">
          <div class="top-name">${d.gift_name} <span class="lot-num">#${d.gift_number}</span></div>
          <div class="top-sub">Купил: ${d.buyer_name} · ${d.deal_date}</div>
        </div>
        <div class="top-prices">
          <div class="top-ton">${tonIcon(12)} ${fmtInt(d.price_ton)}</div>
          <div class="top-rub">≈ ${fmtInt(d.approx_rub)} ₽</div>
        </div>
      </div>`
      )
      .join("");
  } else {
    list.innerHTML = state.top.buyers
      .map(
        (b, idx) => `
      <div class="top-card">
        <div class="top-rank">${idx + 1}</div>
        <div class="top-info">
          <div class="top-name">${b.buyer_name}</div>
          <div class="top-sub">${b.purchases_count} покупок</div>
        </div>
        <div class="top-prices">
          <div class="top-ton">${tonIcon(12)} ${fmtInt(b.total_ton)}</div>
          <div class="top-rub">≈ ${fmtInt(b.approx_rub)} ₽</div>
        </div>
      </div>`
      )
      .join("");
  }
}

/* Balance & Swap Tab */
async function loadBalance() {
  const data = await api("/api/balance");
  state.balance.ton = data.ton_balance;
  state.balance.rub = data.rub_balance;
  state.balance.memo = data.deposit_memo;
  state.balance.history = data.history;
  if (state.user) {
    state.user.ton_balance = data.ton_balance;
    state.user.rub_balance = data.rub_balance;
  }
  updateHeaderBalance();
  renderBalance();
}

function renderBalance() {
  document.getElementById("bal-ton-value").textContent = `${fmtTon(state.balance.ton)} TON`;
  document.getElementById("bal-rub-value").textContent = `${fmtInt(state.balance.rub)} ₽`;
  document.getElementById("swap-rate-text").textContent = `1 TON = ${state.rates.ton_rub} ₽`;

  const fromCurr = state.balance.swapFrom;
  const maxVal = fromCurr === "TON" ? state.balance.ton : state.balance.rub;
  document.getElementById("swap-from-curr").textContent = fromCurr;
  document.getElementById("swap-max-btn").textContent = `из ${fmtTon(maxVal)}`;

  const fromIcon = document.getElementById("swap-from-icon");
  const toIcon = document.getElementById("swap-to-icon");
  if (fromCurr === "TON") {
    fromIcon.className = "swap-circle swap-circle-ton";
    fromIcon.innerHTML = tonIcon(18);
    toIcon.className = "swap-circle swap-circle-rub";
    toIcon.textContent = "₽";
  } else {
    fromIcon.className = "swap-circle swap-circle-rub";
    fromIcon.textContent = "₽";
    toIcon.className = "swap-circle swap-circle-ton";
    toIcon.innerHTML = tonIcon(18);
  }

  recalcSwap();

  const histEl = document.getElementById("history-list");
  if (!state.balance.history.length) {
    histEl.innerHTML = `<div class="empty-text">Здесь появятся пополнения, покупки и продажи.</div>`;
  } else {
    histEl.innerHTML = state.balance.history
      .map((h) => {
        const amtText = h.amount_ton
          ? `${h.amount_ton > 0 ? "+" : ""}${fmtTon(h.amount_ton)} TON`
          : `${h.amount_rub > 0 ? "+" : ""}${fmtInt(h.amount_rub)} ₽`;
        return `
        <div class="history-item">
          <div>
            <div class="history-title">${h.title}</div>
            <div class="history-sub">${h.subtitle || h.created_at}</div>
          </div>
          <div class="history-amt">${amtText}</div>
        </div>`;
      })
      .join("");
  }
}

function recalcSwap() {
  const raw = Number(document.getElementById("swap-from-input").value || 0);
  const outEl = document.getElementById("swap-to-value");
  const btn = document.getElementById("btn-do-swap");

  if (raw <= 0) {
    outEl.textContent = "0";
    btn.disabled = true;
    return;
  }
  const out =
    state.balance.swapFrom === "TON"
      ? raw * state.rates.ton_rub
      : raw / state.rates.ton_rub;
  outEl.textContent = fmtTon(out);
  btn.disabled = false;
}

/* Deposit & Withdraw Modals */
function openDepositModal(defaultMethod = "STARS") {
  let activeMethod = defaultMethod;

  const renderDepositBody = () => {
    const tabsHtml = `
      <div class="segmented-control" id="deposit-method-tabs">
        <button class="seg-btn ${activeMethod === "TON" ? "active" : ""}" data-m="TON">${tonIcon(12)} TON</button>
        <button class="seg-btn ${activeMethod === "STARS" ? "active" : ""}" data-m="STARS">★ Stars</button>
        
      </div>
    `;

    let contentHtml = "";
    if (activeMethod === "TON") {
      const tonLink = `ton://transfer/${state.depositWallet}?text=${encodeURIComponent(state.balance.memo || "GM41PK015")}`;
      contentHtml = `
        <p style="color:var(--text-muted); font-size:13.5px; margin:14px 0 0;">
          Отправьте TON на этот адрес и обязательно укажите комментарий — по нему мы поймём, что перевод ваш.
        </p>
        <div class="copy-card">
          <div class="copy-label">Адрес кошелька</div>
          <div class="copy-row">
            <div class="copy-val">${state.depositWallet}</div>
            <button class="btn-copy" id="copy-wallet-btn">Копировать</button>
          </div>
          <div class="settings-divider" style="margin:12px 0;"></div>
          <div class="copy-label">Комментарий к переводу</div>
          <div class="copy-row">
            <div class="copy-val">${state.balance.memo || "GM41PK015"}</div>
            <button class="btn-copy" id="copy-memo-btn">Копировать</button>
          </div>
        </div>
        <div class="warn-box">Без комментария мы не сможем определить, чей это перевод.</div>
        <a href="${tonLink}" class="btn-peach mt-14" style="text-decoration:none;">Открыть в кошельке</a>
        <div class="section-caption">Баланс пополнится после поступления платежа.</div>
      `;
    } else if (activeMethod === "STARS") {
      contentHtml = `
        <div class="modal-input-box">
          <input id="stars-input" type="number" min="1" value="100" class="modal-input" />
          <span>★</span>
        </div>
        <div class="quick-pills">
          <button class="quick-pill" data-stars="100">100</button>
          <button class="quick-pill" data-stars="500">500</button>
          <button class="quick-pill" data-stars="1000">1 000</button>
          <button class="quick-pill" data-stars="5000">5 000</button>
        </div>
        <div id="stars-ton-preview" class="lots-count">Зачислится на счёт TON ≈ 2.1 TON</div>
        <button class="btn-peach" id="btn-pay-stars">Оплатить 100 ★</button>
      `;
    }

    document.getElementById("modal-body").innerHTML = tabsHtml + contentHtml;

    document.querySelectorAll("#deposit-method-tabs .seg-btn").forEach((b) => {
      b.onclick = () => {
        activeMethod = b.dataset.m;
        renderDepositBody();
      };
    });

    if (activeMethod === "TON") {
      document.getElementById("copy-wallet-btn").onclick = () => {
        navigator.clipboard?.writeText(state.depositWallet);
        showToast("Адрес скопирован");
      };
      document.getElementById("copy-memo-btn").onclick = () => {
        navigator.clipboard?.writeText(state.balance.memo || "GM41PK015");
        showToast("Комментарий скопирован");
      };
    } else if (activeMethod === "STARS") {
      const inp = document.getElementById("stars-input");
      const updateStars = () => {
        const s = Math.max(0, Number(inp.value || 0));
        const ton = (s / state.rates.stars_per_ton).toFixed(2);
        document.getElementById("stars-ton-preview").textContent = `Зачислится на счёт TON ≈ ${ton} TON`;
        document.getElementById("btn-pay-stars").textContent = `Оплатить ${fmtInt(s)} ★`;
      };
      inp.oninput = updateStars;
      document.querySelectorAll("[data-stars]").forEach((p) => {
        p.onclick = () => {
          inp.value = p.dataset.stars;
          updateStars();
        };
      });
      document.getElementById("btn-pay-stars").onclick = async () => {
        const stars = Number(inp.value || 0);
        try {
          const res = await api("/api/balance/stars-invoice", {
            method: "POST",
            body: JSON.stringify({ stars }),
          });
          if (res.mode === "telegram_invoice" && tg?.openInvoice) {
            tg.openInvoice(res.invoice_url, (status) => {
              if (status === "paid") {
                showToast("Оплата получена!");
                closeModal();
                loadBalance();
              }
            });
          } else {
            showToast(`Зачислено +${res.ton_amount} TON`);
            closeModal();
            loadBalance();
          }
        } catch (err) {
          showToast(err.message);
        }
      };
    }
  };

  openModal("Пополнение", "");
  renderDepositBody();
}

function openWithdrawModal() {
  openModal("Вывод средств", `
    <div class="copy-label">Валюта</div>
    <div class="segmented-control" id="wd-curr-seg">
      <button class="seg-btn active" data-c="TON">TON</button>
      <button class="seg-btn" data-c="RUB">Рубли</button>
    </div>
    <div class="modal-input-box">
      <input id="wd-amount" type="number" step="any" min="0" placeholder="Сумма" class="modal-input" />
    </div>
    <div class="modal-input-box">
      <input id="wd-dest" type="text" placeholder="Адрес кошелька / номер карты" class="modal-input" style="font-size:14px;" />
    </div>
    <button class="btn-peach mt-14" id="btn-submit-wd">Создать заявку</button>
  `);

  let curr = "TON";
  document.querySelectorAll("#wd-curr-seg .seg-btn").forEach((b) => {
    b.onclick = () => {
      curr = b.dataset.c;
      document.querySelectorAll("#wd-curr-seg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
    };
  });

  document.getElementById("btn-submit-wd").onclick = async () => {
    try {
      await api("/api/balance/withdraw", {
        method: "POST",
        body: JSON.stringify({
          currency: curr,
          amount: Number(document.getElementById("wd-amount").value || 0),
          destination: document.getElementById("wd-dest").value,
        }),
      });
      closeModal();
      showToast("Заявка на вывод создана!");
      loadBalance();
    } catch (err) {
      showToast(err.message);
    }
  };
}

/* Profile Tab */
async function loadProfile() {
  const data = await api("/api/profile");
  state.user = data.user;
  state.profile.my_gifts = data.my_gifts;
  state.profile.listed_gifts = data.listed_gifts;
  state.profile.favorites = data.favorites;
  renderProfile();
}

function renderProfile() {
  const u = state.user;
  if (!u) return;

  const avatarEl = document.getElementById("profile-avatar");
  if (u.photo_url) {
    avatarEl.innerHTML = `<img src="${u.photo_url}" alt="avatar" />`;
  } else {
    avatarEl.textContent = (u.first_name || "U")[0].toUpperCase();
  }

  document.getElementById("profile-name").textContent = u.first_name || "User";
  document.getElementById("profile-username").textContent = u.username ? `@${u.username}` : `id${u.telegram_id}`;
  document.getElementById("stat-bought").textContent = u.bought_count;
  document.getElementById("stat-sold").textContent = u.sold_count;
  document.getElementById("stat-turnover").textContent = `${fmtTon(u.turnover_ton)} TON`;
  document.getElementById("profile-balance-summary").textContent = `${fmtTon(u.ton_balance)} TON · ${fmtInt(u.rub_balance)} ₽`;
  document.getElementById("setting-lang-val").textContent = u.language === "en" ? "English (en)" : "Русский (ru)";
  document.getElementById("setting-curr-val").textContent = u.display_currency || "TON";

  const banner = document.getElementById("profile-add-banner");
  banner.style.display = state.profile.segment === "inventory" ? "block" : "none";

  const container = document.getElementById("profile-gifts-container");
  const listMap = {
    inventory: state.profile.my_gifts,
    listed: state.profile.listed_gifts,
    favorites: state.profile.favorites,
  };
  const items = listMap[state.profile.segment] || [];

  if (!items.length) {
    const emptyMsg =
      state.profile.segment === "inventory"
        ? "На складе пока нет твоих подарков."
        : state.profile.segment === "listed"
        ? "У тебя нет выставленных подарков."
        : "В избранном пока пусто.";
    container.innerHTML = `<div class="empty-text">${emptyMsg}</div>`;
    return;
  }

  container.innerHTML = `<div class="market-grid mt-14">${items
    .map(
      (g) => `
    <div class="lot-card">
      <div class="lot-art" style="background: ${g.bg_gradient}">
        <img class="lot-img" src="${giftImageUrl(g.name, g.number)}" alt="${g.name}" loading="lazy" />
      </div>
      <div class="lot-body">
        <div class="lot-title">${g.name} <span class="lot-num">#${g.number}</span></div>
        ${
          state.profile.segment === "inventory"
            ? `<button class="lot-buy-btn" data-list-gift="${g.id}">Выставить</button>`
            : state.profile.segment === "listed"
            ? `<button class="lot-buy-btn" data-unlist-gift="${g.id}">Снять (${fmtTon(g.price_ton)} TON)</button>`
            : `<button class="lot-buy-btn" data-open-fav="${g.id}">${tonIcon(12)} ${fmtTon(g.price_ton)}</button>`
        }
      </div>
    </div>`
    )
    .join("")}</div>`;

  container.querySelectorAll("[data-list-gift]").forEach((b) => {
    b.onclick = () => openListGiftModal(Number(b.dataset.listGift));
  });
  let existingAdmin = document.getElementById("profile-admin-panel");
  if (existingAdmin) existingAdmin.remove();
  if (u.is_admin) {
    const adminDiv = document.createElement("div");
    adminDiv.id = "profile-admin-panel";
    adminDiv.innerHTML = `
      <h2 class="section-title mt-22">Админ-панель</h2>
      <div class="copy-card">
        <div class="copy-label">Выдать или снять Gram / Stars по Telegram ID</div>
        <div class="segmented-control mt-14" id="adm-curr-seg">
          <button class="seg-btn active" data-ac="TON">Gram (TON)</button>
          <button class="seg-btn" data-ac="STARS">Stars (★)</button>
        </div>
        <div class="modal-input-box">
          <input id="adm-target-id" type="number" placeholder="Telegram ID" class="modal-input" style="font-size:14px;" />
        </div>
        <div class="modal-input-box">
          <input id="adm-amount" type="number" step="any" placeholder="Сумма (напр. 10 или -10)" class="modal-input" style="font-size:14px;" />
        </div>
        <button class="btn-peach mt-14" id="btn-adm-apply">Применить баланс</button>
      </div>
      <div class="copy-card mt-14">
        <div class="copy-label">База данных (Загрузки и восстановление)</div>
        <div class="top-sub" style="margin-bottom:10px;">Скачайте полный файл базы перед обновлением на Render, чтобы не потерять балансы, NFT и логи.</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button class="btn-peach" id="btn-adm-download-db" style="flex:1;min-width:140px;">Скачать в Загрузки</button>
          <button class="btn-ghost" id="btn-adm-restore-db" style="flex:1;min-width:140px;">Загрузить базу</button>
        </div>
        <input id="adm-restore-file" type="file" accept=".json,application/json" style="display:none;" />
      </div>
      <div class="copy-card mt-14" id="adm-users-box">
        <div class="copy-label">Пользователи в боте</div>
        <div id="adm-users-list" class="top-sub">Загрузка...</div>
      </div>
    `;
    document.getElementById("tab-profile").appendChild(adminDiv);
    let admCurr = "TON";
    adminDiv.querySelectorAll("#adm-curr-seg .seg-btn").forEach((b) => {
      b.onclick = () => {
        admCurr = b.dataset.ac;
        adminDiv.querySelectorAll("#adm-curr-seg .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      };
    });
    const dlBtn = document.getElementById("btn-adm-download-db");
    if (dlBtn) {
      dlBtn.onclick = () => {
        const initData = window.Telegram?.WebApp?.initData || "";
        const url = `/api/admin/backup?init_data=${encodeURIComponent(initData)}`;
        if (window.Telegram?.WebApp?.openLink) {
          window.Telegram.WebApp.openLink(window.location.origin + url);
        } else {
          window.open(url, "_blank");
        }
        showToast("Скачивание playerok_backup.json...");
      };
    }
    const rstBtn = document.getElementById("btn-adm-restore-db");
    const rstInput = document.getElementById("adm-restore-file");
    if (rstBtn && rstInput) {
      rstBtn.onclick = () => rstInput.click();
      rstInput.onchange = async (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        try {
          const text = await file.text();
          const res = await api("/api/admin/restore", {
            method: "POST",
            body: JSON.stringify({ backup_json: text }),
          });
          showToast(`База восстановлена! Пользователей: ${res.restored.users}`);
          loadProfile();
          loadMarket();
        } catch (err) {
          showToast(err.message);
        }
        rstInput.value = "";
      };
    }
    document.getElementById("btn-adm-apply").onclick = async () => {
      try {
        const targetId = Number(document.getElementById("adm-target-id").value);
        const amount = Number(document.getElementById("adm-amount").value);
        const res = await api("/api/admin/balance", {
          method: "POST",
          body: JSON.stringify({ target_id: targetId, amount: amount, currency: admCurr }),
        });
        showToast(`Готово! Баланс ${targetId}: ${res.target_user.ton_balance} TON`);
        if (targetId === u.telegram_id) loadProfile();
      } catch (err) {
        showToast(err.message);
      }
    };
    api("/api/admin/overview").then((ov) => {
      const box = document.getElementById("adm-users-list");
      if (!box) return;
      if (!ov.users.length) {
        box.textContent = "Пока нет пользователей.";
        return;
      }
      box.innerHTML = ov.users.map((usr) => `
        <div class="history-item" style="margin-top:6px;padding:8px 10px;">
          <div>
            <div class="history-title">${usr.first_name || "User"} ${usr.username ? `(@${usr.username})` : ""}</div>
            <div class="history-sub">ID: ${usr.telegram_id}</div>
          </div>
          <div class="history-amt">${fmtTon(usr.ton_balance)} TON</div>
        </div>
      `).join("");
    }).catch(() => {});
  }

  container.querySelectorAll("[data-unlist-gift]").forEach((b) => {
    b.onclick = async () => {
      await api("/api/profile/gift/list", {
        method: "POST",
        body: JSON.stringify({ gift_id: Number(b.dataset.unlistGift), action: "unlist" }),
      });
      showToast("Подарок снят с продажи");
      loadProfile();
    };
  });
}

function openListGiftModal(giftId) {
  openModal("Выставить подарок", `
    <div class="copy-label">Цена продажи в TON</div>
    <div class="modal-input-box">
      <input id="list-price-input" type="number" step="0.01" min="0.1" placeholder="10.00" class="modal-input" />
      <span>TON</span>
    </div>
    <button class="btn-peach mt-14" id="btn-confirm-list">Выставить на витрину</button>
  `);
  document.getElementById("btn-confirm-list").onclick = async () => {
    try {
      await api("/api/profile/gift/list", {
        method: "POST",
        body: JSON.stringify({
          gift_id: giftId,
          price_ton: Number(document.getElementById("list-price-input").value || 0),
          action: "list",
        }),
      });
      closeModal();
      showToast("Подарок выставлен на витрину!");
      loadProfile();
    } catch (err) {
      showToast(err.message);
    }
  };
}

function openModal(title, html) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = html;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}

function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}

function bindEvents() {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("modal-close").onclick = closeModal;
  document.getElementById("modal-backdrop").addEventListener("click", (e) => {
    if (e.target.id === "modal-backdrop") closeModal();
  });

  document.getElementById("btn-header-deposit").onclick = () => openDepositModal("TON");
  document.getElementById("btn-open-deposit").onclick = () => openDepositModal("STARS");
  document.getElementById("btn-open-withdraw").onclick = openWithdrawModal;

  document.querySelectorAll("#market-currency-switch .curr-btn").forEach((b) => {
    b.onclick = () => {
      state.market.currency = b.dataset.curr;
      renderMarket();
    };
  });

  document.getElementById("btn-sort-modal").onclick = () => {
    openModal("Сортировка", `
      <button class="btn-dark mt-14" data-s="price_asc">Сначала дешевле</button>
      <button class="btn-dark mt-14" data-s="price_desc">Сначала дороже</button>
      <button class="btn-dark mt-14" data-s="newest">Сначала новые</button>
    `);
    document.querySelectorAll("[data-s]").forEach((b) => {
      b.onclick = () => {
        state.market.sort = b.dataset.s;
        closeModal();
        loadMarket();
      };
    });
  };

  document.getElementById("btn-collection-modal").onclick = () => {
    const btns = ["all", ...state.market.collections]
      .map((c) => `<button class="btn-dark mt-14" data-col="${c}">${c === "all" ? "Все коллекции" : c}</button>`)
      .join("");
    openModal("Коллекция", btns);
    document.querySelectorAll("[data-col]").forEach((b) => {
      b.onclick = () => {
        state.market.collection = b.dataset.col;
        document.getElementById("collection-label").textContent =
          b.dataset.col === "all" ? "Коллекция" : b.dataset.col;
        closeModal();
        loadMarket();
      };
    });
  };

  document.querySelectorAll("#offers-segment .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.offers.segment = b.dataset.seg;
      document.querySelectorAll("#offers-segment .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderOffers();
    };
  });
  document.getElementById("btn-create-offer").onclick = () => openCreateOfferModal();

  document.querySelectorAll("#top-segment .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.top.segment = b.dataset.seg;
      document.querySelectorAll("#top-segment .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderTop();
    };
  });

  document.getElementById("swap-from-input").addEventListener("input", recalcSwap);
  document.getElementById("swap-max-btn").onclick = () => {
    const maxVal = state.balance.swapFrom === "TON" ? state.balance.ton : state.balance.rub;
    document.getElementById("swap-from-input").value = maxVal;
    recalcSwap();
  };
  document.getElementById("btn-swap-dir").onclick = () => {
    state.balance.swapFrom = state.balance.swapFrom === "TON" ? "RUB" : "TON";
    renderBalance();
  };
  document.getElementById("btn-do-swap").onclick = async () => {
    const amount = Number(document.getElementById("swap-from-input").value || 0);
    try {
      await api("/api/balance/swap", {
        method: "POST",
        body: JSON.stringify({ from_currency: state.balance.swapFrom, amount }),
      });
      document.getElementById("swap-from-input").value = "";
      showToast("Обмен выполнен!");
      loadBalance();
    } catch (err) {
      showToast(err.message);
    }
  };

  document.getElementById("btn-profile-to-balance").onclick = () => switchTab("balance");
  document.querySelectorAll("#profile-segment .seg-btn").forEach((b) => {
    b.onclick = () => {
      state.profile.segment = b.dataset.seg;
      document.querySelectorAll("#profile-segment .seg-btn").forEach((x) => x.classList.toggle("active", x === b));
      renderProfile();
    };
  });
  document.getElementById("btn-add-gift").onclick = () => {
    const reserveUrl = "https://t.me/PlayerokReserve";
    if (tg?.openTelegramLink) {
      tg.openTelegramLink(reserveUrl);
    } else {
      window.open(reserveUrl, "_blank");
    }
  };

  document.getElementById("btn-setting-lang").onclick = () => {
    openModal("Язык / Language", `
      <button class="btn-dark mt-14" data-lang="ru">Русский (ru)</button>
      <button class="btn-dark mt-14" data-lang="en">English (en)</button>
    `);
    document.querySelectorAll("[data-lang]").forEach((b) => {
      b.onclick = async () => {
        const res = await api("/api/profile/settings", {
          method: "POST",
          body: JSON.stringify({ language: b.dataset.lang }),
        });
        state.user = res.user;
        applyLanguage();
        closeModal();
        loadProfile();
      };
    });
  };

  document.getElementById("btn-setting-curr").onclick = () => {
    openModal("Валюта", `
      <button class="btn-dark mt-14" data-cur="TON">TON</button>
      <button class="btn-dark mt-14" data-cur="STARS">Stars (★)</button>
      <button class="btn-dark mt-14" data-cur="RUB">Рубли (₽)</button>
    `);
    document.querySelectorAll("[data-cur]").forEach((b) => {
      b.onclick = async () => {
        state.market.currency = b.dataset.cur;
        await api("/api/profile/settings", {
          method: "POST",
          body: JSON.stringify({ display_currency: b.dataset.cur }),
        });
        closeModal();
        loadProfile();
      };
    });
  };
}


function initSnow() {
  const canvas = document.getElementById("snow-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  let w = (canvas.width = window.innerWidth);
  let h = (canvas.height = window.innerHeight);

  window.addEventListener("resize", () => {
    w = canvas.width = window.innerWidth;
    h = canvas.height = window.innerHeight;
  });

  const flakes = Array.from({ length: 42 }, () => ({
    x: Math.random() * w,
    y: Math.random() * h,
    r: 1 + Math.random() * 2.2,
    vy: 0.45 + Math.random() * 0.95,
    vx: (Math.random() - 0.5) * 0.4,
    alpha: 0.3 + Math.random() * 0.55,
  }));

  function tick() {
    ctx.clearRect(0, 0, w, h);
    for (const f of flakes) {
      f.y += f.vy;
      f.x += f.vx;
      if (f.y > h) { f.y = -4; f.x = Math.random() * w; }
      if (f.x > w) f.x = 0;
      if (f.x < 0) f.x = w;
      ctx.beginPath();
      ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(255, 255, 255, ${f.alpha})`;
      ctx.fill();
    }
    requestAnimationFrame(tick);
  }
  tick();
}

(async function bootstrap() {
  initSnow();
  bindEvents();
  try {
    await initAuth();
    await loadMarket();
  } catch (err) {
    showToast(err.message);
  }
})();
