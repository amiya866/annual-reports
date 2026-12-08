(() => {
  "use strict";

  const library = window.REPORT_LIBRARY || { reports: [] };
  const reports = library.reports || [];
  const byId = new Map(reports.map(report => [report.id, report]));
  const institutionOrder = ["国泰君安期货", "中信期货", "华泰期货", "金瑞期货", "创元期货", "方正中期期货", "卓创资讯", "高盛", "摩根大通", "摩根士丹利", "瑞银", "花旗", "本目录报告"];
  const categoryOrder = ["有色与贵金属", "黑色与建材", "能源与化工", "农产品与纸浆", "新能源与电力", "航运", "宏观与金融", "策略与其他"];
  const storageKeys = { favorites: "annual-library-favorites", recent: "annual-library-recent", view: "annual-library-view" };
  const state = { query: "", institution: "all", year: "all", category: "all", tag: "all", special: "all", sort: "relevance", view: localStorage.getItem(storageKeys.view) || "grid", tagQuery: "" };
  let favorites = new Set(readStorage(storageKeys.favorites));
  let recent = readStorage(storageKeys.recent).filter(id => byId.has(id));
  let filtered = [];
  let currentReaderId = null;
  let searchTimer = null;
  let toastTimer = null;
  const pdfCacheName = "annual-reports-pdf-v1";
  const cacheAvailable = location.protocol.startsWith("http") && "caches" in window;
  let cachedIds = new Set();
  let cachingIds = new Set();
  let cachingBatch = false;
  let clearCacheArmed = false;
  let clearCacheTimer = null;

  const $ = selector => document.querySelector(selector);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const grid = $("#reportGrid");
  const reader = $("#readerModal");

  function readStorage(key) {
    try {
      const value = JSON.parse(localStorage.getItem(key) || "[]");
      return Array.isArray(value) ? value : [];
    } catch {
      return [];
    }
  }

  function writeStorage(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch {}
  }

  function icon(name) {
    return `<svg class="icon" aria-hidden="true"><use href="#i-${name}"></use></svg>`;
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>'"]/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[char]);
  }

  function normalize(value) {
    return String(value ?? "").toLowerCase().replace(/\s+/g, " ").trim();
  }

  function fileUrl(path) {
    return path.split("/").map(encodeURIComponent).join("/");
  }

  function formatSize(bytes) {
    return bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
  }

  function baseReports() {
    return reports.filter(report => {
      if (state.institution !== "all" && report.institution !== state.institution) return false;
      if (state.year !== "all" && report.year !== state.year) return false;
      if (!state.query) return true;
      const haystack = normalize([report.title, report.fileName, report.institution, report.authors, report.category, ...report.tags].join(" "));
      return state.query.split(" ").filter(Boolean).every(token => haystack.includes(token));
    });
  }

  function applyFilters() {
    filtered = baseReports().filter(report => {
      if (state.special === "favorites" && !favorites.has(report.id)) return false;
      if (state.special === "recent" && !recent.includes(report.id)) return false;
      if (state.category !== "all" && report.category !== state.category) return false;
      if (state.tag !== "all" && !report.tags.includes(state.tag)) return false;
      return true;
    });
    sortResults();
    renderAll();
  }

  function sortResults() {
    if (state.special === "recent" && state.sort === "relevance") {
      filtered.sort((a, b) => recent.indexOf(a.id) - recent.indexOf(b.id));
      return;
    }
    const collator = new Intl.Collator("zh-CN", { numeric: true });
    const sorters = {
      date: (a, b) => (b.date || "").localeCompare(a.date || "") || collator.compare(a.title, b.title),
      institution: (a, b) => institutionOrder.indexOf(a.institution) - institutionOrder.indexOf(b.institution) || collator.compare(a.title, b.title),
      title: (a, b) => collator.compare(a.title, b.title),
      pages: (a, b) => b.pages - a.pages || collator.compare(a.title, b.title),
      relevance: (a, b) => {
        if (state.query) return score(b) - score(a) || (b.date || "").localeCompare(a.date || "");
        return institutionOrder.indexOf(a.institution) - institutionOrder.indexOf(b.institution) || (b.date || "").localeCompare(a.date || "") || collator.compare(a.title, b.title);
      }
    };
    filtered.sort(sorters[state.sort] || sorters.relevance);
  }

  function score(report) {
    const query = normalize(state.query);
    const title = normalize(report.title);
    const file = normalize(report.fileName);
    const tags = report.tags.map(normalize);
    let value = 0;
    if (tags.includes(query)) value += 100;
    if (title === query) value += 90;
    if (title.startsWith(query)) value += 50;
    if (title.includes(query)) value += 30;
    if (file.includes(query)) value += 20;
    if (tags.some(tag => tag.includes(query))) value += 25;
    return value;
  }

  function renderAll() {
    renderNavigation();
    renderHeading();
    renderFilters();
    renderCards();
    renderCounts();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function renderCounts() {
    const uniqueTags = new Set(reports.flatMap(report => report.tags));
    $("#statReports").textContent = reports.length;
    $("#statInstitutions").textContent = new Set(reports.map(report => report.institution)).size;
    $("#statTags").textContent = uniqueTags.size;
    $("#statPages").textContent = reports.reduce((sum, report) => sum + report.pages, 0).toLocaleString("zh-CN");
    $("#tagTotal").textContent = `${uniqueTags.size} 项`;
    $("#allCount").textContent = reports.length;
    $("#favoriteCount").textContent = favorites.size;
    $("#recentCount").textContent = recent.length;
    const excluded = new Set(["大宗商品", "商品配置策略", "资产配置", "宏观", "海外宏观", "金融期货", "金融期权", "金融工程", "FOF", "量化策略", "综合研究", "其他", "贸易流向", "风险管理", "港美股", "新能源", "传统能源", "碳中和", "AI算力", "电力", "储能", "光伏", "新能源车", "股指", "国债", "汇率", "集运指数（欧线）", "大宗贸易", "黑色金属", "贵金属", "油脂", "饲料", "养殖"]);
    const counts = new Map();
    reports.forEach(report => report.tags.forEach(tag => {
      if (!excluded.has(tag)) counts.set(tag, (counts.get(tag) || 0) + 1);
    }));
    const collator = new Intl.Collator("zh-CN");
    const popular = [...counts.entries()].sort((a, b) => b[1] - a[1] || collator.compare(a[0], b[0])).slice(0, 4);
    $("#focusLinks").innerHTML = popular.map(([tag, count]) => {
      const category = reports.find(report => report.tags.includes(tag))?.category || "all";
      return `<button data-focus-tag="${escapeHtml(tag)}" data-focus-category="${escapeHtml(category)}"><span class="metal-dot"></span>${escapeHtml(tag)}<span>${count}</span></button>`;
    }).join("");
  }

  function renderNavigation() {
    const base = baseReports();
    const tagQuery = normalize(state.tagQuery);
    const html = categoryOrder.map((category, index) => {
      const categoryReports = reports.filter(report => report.category === category);
      if (!categoryReports.length) return "";
      const tags = [...new Set(categoryReports.flatMap(report => report.tags))].sort(new Intl.Collator("zh-CN").compare);
      const visibleTags = tagQuery ? tags.filter(tag => normalize(tag).includes(tagQuery)) : tags;
      if (tagQuery && !visibleTags.length && !normalize(category).includes(tagQuery)) return "";
      const shownTags = tagQuery && normalize(category).includes(tagQuery) ? tags : visibleTags;
      const open = tagQuery || state.category === category || (state.category === "all" && state.tag === "all" && index === 0);
      const count = base.filter(report => report.category === category).length;
      return `<details class="category-group ${state.category === category ? "selected" : ""}" ${open ? "open" : ""}>
        <summary data-category="${escapeHtml(category)}">${icon("chevron")}<span>${escapeHtml(category)}</span><b>${count}</b></summary>
        <div class="tag-list">${shownTags.map(tag => {
          const tagCount = base.filter(report => report.tags.includes(tag)).length;
          return `<button class="tag-link ${state.tag === tag ? "active" : ""}" data-tag="${escapeHtml(tag)}" data-category="${escapeHtml(category)}">${escapeHtml(tag)}<em>${tagCount}</em></button>`;
        }).join("")}</div>
      </details>`;
    }).join("");
    $("#categoryNav").innerHTML = html;
    $$(".quick-link").forEach(button => button.classList.toggle("active", button.dataset.special === state.special));
    $$("[data-focus-tag]").forEach(button => button.classList.toggle("active", button.dataset.focusTag === state.tag));
  }

  function renderHeading() {
    let title = "全部报告";
    let overline = "报告库";
    if (state.special === "favorites") { title = "我的收藏"; overline = "个人书单"; }
    else if (state.special === "recent") { title = "最近阅读"; overline = "阅读记录"; }
    else if (state.tag !== "all") { title = state.tag; overline = state.category; }
    else if (state.category !== "all") { title = state.category; overline = "板块报告"; }
    if (state.query) overline = `搜索：${state.query}`;
    $("#resultsTitle").textContent = title;
    $("#resultsOverline").textContent = overline;
    $("#resultCount").textContent = `${filtered.length} 份`;
  }

  function renderFilters() {
    const chips = [];
    if (state.query) chips.push(["query", `关键词：${state.query}`]);
    if (state.institution !== "all") chips.push(["institution", state.institution]);
    if (state.year !== "all") chips.push(["year", state.year]);
    if (state.category !== "all" && state.tag === "all") chips.push(["category", state.category]);
    if (state.tag !== "all") chips.push(["tag", state.tag]);
    if (state.special !== "all") chips.push(["special", state.special === "favorites" ? "我的收藏" : "最近阅读"]);
    $("#activeFilters").innerHTML = chips.map(([key, label]) => `<span class="filter-chip">${escapeHtml(label)}<button data-clear-filter="${key}" aria-label="移除此筛选">${icon("close")}</button></span>`).join("") + (chips.length ? `<button class="filter-reset" id="resetFilters">清除全部筛选</button>` : "");
  }

  function renderCards() {
    grid.classList.toggle("list-view", state.view === "list");
    $("#gridView").classList.toggle("active", state.view === "grid");
    $("#listView").classList.toggle("active", state.view === "list");
    $("#emptyState").hidden = filtered.length > 0;
    grid.hidden = filtered.length === 0;
    grid.innerHTML = filtered.map(report => `<article class="report-card" data-report="${report.id}" tabindex="0" aria-label="阅读 ${escapeHtml(report.title)}">
      <div class="cover-wrap">
        <img src="${escapeHtml(fileUrl(report.cover))}" alt="" loading="lazy">
        <div class="cover-shade"></div>
        <span class="institution-badge">${escapeHtml(report.institution)}</span>
        <button class="favorite-button ${favorites.has(report.id) ? "active" : ""}" data-favorite="${report.id}" aria-label="${favorites.has(report.id) ? "取消收藏" : "收藏"}">${icon("star")}</button>
        <span class="card-year">${escapeHtml(report.year)}</span>
        <span class="offline-mark" data-cache-mark="${report.id}" ${cachedIds.has(report.id) ? "" : "hidden"}>${icon("check")}已缓存</span>
      </div>
      <div class="card-body">
        <div class="card-category">${escapeHtml(report.category)}</div>
        <h3 class="card-title" title="${escapeHtml(report.title)}">${escapeHtml(report.title)}</h3>
        <div class="card-file" title="${escapeHtml(report.fileName)}">${escapeHtml(report.fileName)}</div>
        <div class="card-tags">${report.tags.slice(0, 4).map(tag => `<button class="card-tag" data-card-tag="${escapeHtml(tag)}" data-category="${escapeHtml(report.category)}">${escapeHtml(tag)}</button>`).join("")}</div>
        <div class="card-footer"><span>${icon("file")}${report.pages} 页</span><span>${formatSize(report.size)}</span>${report.date ? `<span>${report.date.slice(0, 7)}</span>` : ""}<span class="read-link">阅读${icon("right")}</span></div>
      </div>
    </article>`).join("");
  }

  function setSpecial(special) {
    state.special = special;
    state.category = "all";
    state.tag = "all";
    applyFilters();
    closeSidebar();
  }

  function selectTag(tag, category) {
    state.tag = tag;
    state.category = category || reports.find(report => report.tags.includes(tag))?.category || "all";
    state.special = "all";
    applyFilters();
    closeSidebar();
  }

  function resetFilters() {
    state.query = "";
    state.institution = "all";
    state.year = "all";
    state.category = "all";
    state.tag = "all";
    state.special = "all";
    $("#searchInput").value = "";
    $("#institutionSelect").value = "all";
    $("#yearSelect").value = "all";
    applyFilters();
  }

  function toggleFavorite(id) {
    const report = byId.get(id);
    if (!report) return;
    if (favorites.has(id)) {
      favorites.delete(id);
      showToast("已取消收藏");
    } else {
      favorites.add(id);
      showToast("已加入收藏");
    }
    writeStorage(storageKeys.favorites, [...favorites]);
    applyFilters();
    if (currentReaderId === id) updateReaderFavorite();
  }

  function openReader(id) {
    const report = byId.get(id);
    if (!report) return;
    currentReaderId = id;
    recent = [id, ...recent.filter(item => item !== id)].slice(0, 40);
    writeStorage(storageKeys.recent, recent);
    $("#readerInstitution").textContent = `${report.institution} · ${report.year}`;
    $("#readerTitle").textContent = report.title;
    $("#readerMeta").innerHTML = `<span>${escapeHtml(report.tags.join(" / "))}</span><span>${report.pages} 页</span><span>${formatSize(report.size)}</span>${report.date ? `<span>${report.date}</span>` : ""}`;
    $("#readerExternal").href = fileUrl(report.path);
    $("#readerFrame").src = fileUrl(report.path);
    const index = filtered.findIndex(item => item.id === id);
    $("#readerPosition").textContent = index >= 0 ? `${index + 1} / ${filtered.length}` : "报告阅读";
    $("#readerPrev").disabled = index <= 0;
    $("#readerNext").disabled = index < 0 || index >= filtered.length - 1;
    updateReaderFavorite();
    updateReaderCache();
    reader.hidden = false;
    document.body.style.overflow = "hidden";
    history.replaceState(null, "", `#r=${id}`);
    renderCounts();
    $("#readerClose").focus();
    if (cacheAvailable && !cachedIds.has(id)) cacheReport(report, true).catch(() => {});
  }

  function updateReaderFavorite() {
    const active = favorites.has(currentReaderId);
    $("#readerFavorite").classList.toggle("active", active);
    $("#readerFavorite").title = active ? "取消收藏" : "收藏";
  }

  function reportCacheUrl(report) {
    return new URL(fileUrl(report.path), location.href).href;
  }

  function updateReaderCache() {
    const button = $("#readerCache");
    button.hidden = !cacheAvailable;
    const cached = cachedIds.has(currentReaderId);
    const caching = cachingIds.has(currentReaderId);
    button.classList.toggle("cached", cached);
    button.classList.toggle("caching", caching);
    button.innerHTML = `${icon(cached ? "check" : "download")}<span>${cached ? "已缓存" : caching ? "缓存中" : "缓存"}</span>`;
    button.title = cached ? "此 PDF 可离线阅读" : "缓存 PDF 供离线阅读";
  }

  function updateCacheIndicators() {
    $$('[data-cache-mark]').forEach(mark => { mark.hidden = !cachedIds.has(mark.dataset.cacheMark); });
    $("#cacheButtonText").textContent = cacheAvailable ? `离线 ${cachedIds.size}` : "离线缓存";
    $("#cachedReportCount").textContent = cachedIds.size;
    const size = reports.filter(report => cachedIds.has(report.id)).reduce((sum, report) => sum + report.size, 0);
    $("#cachedReportSize").textContent = formatSize(size);
    if (currentReaderId) updateReaderCache();
  }

  async function updateStorageEstimate() {
    if (!navigator.storage?.estimate) return;
    const estimate = await navigator.storage.estimate();
    $("#storageEstimate").textContent = formatSize(estimate.usage || 0);
  }

  async function refreshCacheStatus() {
    if (!cacheAvailable) return;
    try {
      const cache = await caches.open(pdfCacheName);
      const requests = await cache.keys();
      const urls = new Set(requests.map(request => request.url));
      cachedIds = new Set(reports.filter(report => urls.has(reportCacheUrl(report))).map(report => report.id));
      updateCacheIndicators();
      updateStorageEstimate().catch(() => {});
    } catch {}
  }

  async function cacheReport(report, automatic = false) {
    if (!cacheAvailable || !report || cachedIds.has(report.id)) return true;
    if (cachingIds.has(report.id)) return false;
    cachingIds.add(report.id);
    updateCacheIndicators();
    try {
      const response = await fetch(fileUrl(report.path), { credentials: "same-origin" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const cache = await caches.open(pdfCacheName);
      await cache.put(reportCacheUrl(report), response);
      cachedIds.add(report.id);
      if (!automatic) showToast(`已缓存：${report.title}`);
      return true;
    } catch (error) {
      if (!automatic) showToast("缓存失败，请检查网络后重试");
      throw error;
    } finally {
      cachingIds.delete(report.id);
      updateCacheIndicators();
      updateStorageEstimate().catch(() => {});
    }
  }

  function openCacheModal() {
    if (!cacheAvailable) {
      showToast("线上版本支持 PDF 离线缓存");
      return;
    }
    $("#cacheModal").hidden = false;
    refreshCacheStatus();
  }

  function closeCacheModal() {
    $("#cacheModal").hidden = true;
    clearCacheArmed = false;
    const clearButton = $("#clearPdfCache");
    clearButton.classList.remove("armed");
    clearButton.innerHTML = `${icon("trash")}<span>清空 PDF 缓存</span>`;
  }

  async function cacheFilteredReports() {
    if (cachingBatch) return;
    const pending = filtered.filter(report => !cachedIds.has(report.id) && !cachingIds.has(report.id));
    if (!pending.length) {
      showToast("当前列表已全部缓存");
      return;
    }
    cachingBatch = true;
    $("#cacheFiltered").disabled = true;
    $("#cacheProgress").hidden = false;
    if (navigator.storage?.persist) navigator.storage.persist().catch(() => {});
    let cursor = 0;
    let completed = 0;
    let failed = 0;
    const updateProgress = () => {
      $("#cacheProgressText").textContent = "正在缓存当前筛选结果";
      $("#cacheProgressCount").textContent = `${completed} / ${pending.length}`;
      $("#cacheProgressBar").style.width = `${completed / pending.length * 100}%`;
    };
    const worker = async () => {
      while (cursor < pending.length) {
        const report = pending[cursor++];
        try { await cacheReport(report, true); } catch { failed += 1; }
        completed += 1;
        updateProgress();
      }
    };
    updateProgress();
    await Promise.all([worker(), worker()]);
    cachingBatch = false;
    $("#cacheFiltered").disabled = false;
    $("#cacheProgressText").textContent = failed ? `完成，${failed} 份缓存失败` : "当前列表缓存完成";
    showToast(failed ? `缓存完成，${failed} 份失败` : `已缓存 ${pending.length - failed} 份报告`);
    refreshCacheStatus();
  }

  async function clearPdfCache() {
    if (cachingBatch) {
      showToast("请等待批量缓存完成");
      return;
    }
    const button = $("#clearPdfCache");
    if (!clearCacheArmed) {
      clearCacheArmed = true;
      button.classList.add("armed");
      button.innerHTML = `${icon("trash")}<span>再次点击确认清空</span>`;
      clearTimeout(clearCacheTimer);
      clearCacheTimer = setTimeout(() => {
        clearCacheArmed = false;
        button.classList.remove("armed");
        button.innerHTML = `${icon("trash")}<span>清空 PDF 缓存</span>`;
      }, 4000);
      return;
    }
    clearTimeout(clearCacheTimer);
    clearCacheArmed = false;
    await caches.delete(pdfCacheName);
    cachedIds = new Set();
    button.classList.remove("armed");
    button.innerHTML = `${icon("trash")}<span>清空 PDF 缓存</span>`;
    updateCacheIndicators();
    updateStorageEstimate().catch(() => {});
    showToast("PDF 离线缓存已清空");
  }

  function initializeOffline() {
    if (!cacheAvailable) {
      $("#readerCache").hidden = true;
      return;
    }
    refreshCacheStatus();
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./sw.js").catch(() => {
        $("#cacheNote").textContent = "当前浏览器未启用离线应用壳，PDF 缓存仍可使用。";
      });
    }
  }

  function closeReader() {
    reader.hidden = true;
    $("#readerFrame").src = "about:blank";
    document.body.style.overflow = "";
    currentReaderId = null;
    history.replaceState(null, "", location.pathname + location.search);
    applyFilters();
  }

  function stepReader(direction) {
    const index = filtered.findIndex(item => item.id === currentReaderId);
    const target = filtered[index + direction];
    if (target) openReader(target.id);
  }

  function showToast(message) {
    const toast = $("#toast");
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 1500);
  }

  function openSidebar() {
    $("#sidebar").classList.add("open");
    $("#sidebarBackdrop").classList.add("visible");
  }

  function closeSidebar() {
    $("#sidebar").classList.remove("open");
    $("#sidebarBackdrop").classList.remove("visible");
  }

  function initialize() {
    const institutions = [...new Set(reports.map(report => report.institution))].sort((a, b) => institutionOrder.indexOf(a) - institutionOrder.indexOf(b));
    const years = [...new Set(reports.map(report => report.year))].sort().reverse();
    $("#institutionSelect").insertAdjacentHTML("beforeend", institutions.map(value => `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join(""));
    $("#yearSelect").insertAdjacentHTML("beforeend", years.map(value => `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join(""));
    applyFilters();
    initializeOffline();
    const initialId = new URLSearchParams(location.hash.slice(1)).get("r");
    if (initialId && byId.has(initialId)) openReader(initialId);
  }

  $("#searchInput").addEventListener("input", event => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.query = normalize(event.target.value);
      applyFilters();
    }, 100);
  });
  $("#institutionSelect").addEventListener("change", event => { state.institution = event.target.value; applyFilters(); });
  $("#yearSelect").addEventListener("change", event => { state.year = event.target.value; applyFilters(); });
  $("#sortSelect").addEventListener("change", event => { state.sort = event.target.value; sortResults(); renderCards(); renderHeading(); });
  $("#tagSearch").addEventListener("input", event => { state.tagQuery = event.target.value; renderNavigation(); });
  $("#gridView").addEventListener("click", () => { state.view = "grid"; localStorage.setItem(storageKeys.view, "grid"); renderCards(); });
  $("#listView").addEventListener("click", () => { state.view = "list"; localStorage.setItem(storageKeys.view, "list"); renderCards(); });
  $("#mobileMenu").addEventListener("click", openSidebar);
  $("#sidebarClose").addEventListener("click", closeSidebar);
  $("#sidebarBackdrop").addEventListener("click", closeSidebar);
  $("#emptyReset").addEventListener("click", resetFilters);

  document.addEventListener("click", event => {
    const quick = event.target.closest("[data-special]");
    if (quick) { setSpecial(quick.dataset.special); return; }
    const focus = event.target.closest("[data-focus-tag]");
    if (focus) { selectTag(focus.dataset.focusTag, focus.dataset.focusCategory); return; }
    const favorite = event.target.closest("[data-favorite]");
    if (favorite) { event.stopPropagation(); toggleFavorite(favorite.dataset.favorite); return; }
    const cardTag = event.target.closest("[data-card-tag]");
    if (cardTag) { event.stopPropagation(); selectTag(cardTag.dataset.cardTag, cardTag.dataset.category); return; }
    const tag = event.target.closest("[data-tag]");
    if (tag) { selectTag(tag.dataset.tag, tag.dataset.category); return; }
    const summary = event.target.closest("summary[data-category]");
    if (summary && event.target.closest("b")) { event.preventDefault(); state.category = summary.dataset.category; state.tag = "all"; state.special = "all"; applyFilters(); return; }
    const card = event.target.closest("[data-report]");
    if (card) { openReader(card.dataset.report); return; }
    const clear = event.target.closest("[data-clear-filter]");
    if (clear) {
      const key = clear.dataset.clearFilter;
      if (key === "query") { state.query = ""; $("#searchInput").value = ""; }
      else if (["institution", "year"].includes(key)) { state[key] = "all"; $(`#${key}Select`).value = "all"; }
      else if (["category", "tag"].includes(key)) { state.category = "all"; state.tag = "all"; }
      else if (key === "special") state.special = "all";
      applyFilters(); return;
    }
    if (event.target.closest("#resetFilters")) resetFilters();
  });

  grid.addEventListener("keydown", event => {
    if ((event.key === "Enter" || event.key === " ") && event.target.matches("[data-report]")) {
      event.preventDefault();
      openReader(event.target.dataset.report);
    }
  });
  $("#readerClose").addEventListener("click", closeReader);
  $("#readerPrev").addEventListener("click", () => stepReader(-1));
  $("#readerNext").addEventListener("click", () => stepReader(1));
  $("#readerFavorite").addEventListener("click", () => currentReaderId && toggleFavorite(currentReaderId));
  $("#readerCache").addEventListener("click", () => {
    const report = byId.get(currentReaderId);
    if (report && !cachedIds.has(report.id)) cacheReport(report).catch(() => {});
  });
  $("#cacheManagerButton").addEventListener("click", openCacheModal);
  $("#cacheModalClose").addEventListener("click", closeCacheModal);
  $("#cacheModal").addEventListener("click", event => { if (event.target.id === "cacheModal") closeCacheModal(); });
  $("#cacheFiltered").addEventListener("click", cacheFilteredReports);
  $("#clearPdfCache").addEventListener("click", clearPdfCache);
  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (!reader.hidden) closeReader();
      $("#searchInput").focus();
      return;
    }
    if (event.key === "Escape") {
      if (!$("#cacheModal").hidden) closeCacheModal();
      else if (!reader.hidden) closeReader();
      else closeSidebar();
    }
    if (!reader.hidden && event.key === "ArrowLeft") stepReader(-1);
    if (!reader.hidden && event.key === "ArrowRight") stepReader(1);
  });

  initialize();
})();
