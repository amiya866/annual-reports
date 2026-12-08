(() => {
  "use strict";
  const library = window.OUTLOOK_LIBRARY || { tags: {} };
  const tags = library.tags || {};
  const categoryOrder = ["有色与贵金属", "黑色与建材", "能源与化工", "农产品与纸浆", "新能源与电力", "航运", "宏观与金融", "策略与其他"];
  let selectedTag = null;
  let query = "";
  const $ = selector => document.querySelector(selector);
  const $$ = selector => [...document.querySelectorAll(selector)];
  const collator = new Intl.Collator("zh-CN", { numeric: true });

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>'"]/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" })[char]);
  }
  function icon(name) { return `<svg class="icon" aria-hidden="true"><use href="#i-${name}"></use></svg>`; }
  function normalize(value) { return String(value ?? "").toLowerCase().replace(/\s+/g, " ").trim(); }
  function reportLink(id) { return `index.html#r=${encodeURIComponent(id)}`; }
  function stanceClass(stance) { return stance.includes("偏弱") ? "bearish" : stance.includes("偏强") ? "bullish" : "mixed"; }
  function stanceChip(stance) { return `<span class="stance-chip ${stanceClass(stance)}">${escapeHtml(stance)}</span>`; }
  function sourceLink(view) { return `<a href="${reportLink(view.reportId || view.id)}">${escapeHtml(view.institution)}${icon("external")}</a>`; }

  function matches(tag, data) {
    if (!query) return true;
    const institutions = data.reports.map(report => report.institution).join(" ");
    const themes = data.topThemes.map(theme => theme.theme).join(" ");
    return normalize(`${tag} ${data.category} ${institutions} ${themes}`).includes(query);
  }

  function initialize() {
    $("#allTagCount").textContent = library.tagCount;
    $("#sideTagCount").textContent = `${library.tagCount} 项`;
    $("#statTags").textContent = library.tagCount;
    $("#statReports").textContent = library.reportCount;
    $("#statCompared").textContent = Object.values(tags).filter(tag => tag.institutionCount > 1).length;
    $("#statSplit").textContent = Object.values(tags).filter(tag => Object.keys(tag.directionCounts).length > 1).length;
    renderNavigation();
    const initial = new URLSearchParams(location.hash.slice(1)).get("tag");
    if (initial && tags[initial]) showTag(initial);
    else showOverview();
  }

  function renderNavigation() {
    $("#categoryNav").innerHTML = categoryOrder.map((category, index) => {
      const items = Object.values(tags).filter(tag => tag.category === category && matches(tag.tag, tag)).sort((a, b) => b.reportCount - a.reportCount || collator.compare(a.tag, b.tag));
      if (!items.length) return "";
      const open = query || selectedTag && tags[selectedTag].category === category || !selectedTag && index === 0;
      return `<details class="category-group" ${open ? "open" : ""}><summary>${icon("chevron")}<span>${category}</span><b>${items.length}</b></summary><div class="tag-list">${items.map(item => `<button class="tag-link ${selectedTag === item.tag ? "active" : ""}" data-tag="${escapeHtml(item.tag)}">${escapeHtml(item.tag)}<em>${item.reportCount}</em></button>`).join("")}</div></details>`;
    }).join("");
  }

  function showOverview() {
    selectedTag = null;
    $("#overviewPanel").hidden = false;
    $("#tagDetail").hidden = true;
    $("#overviewButton").classList.add("active");
    renderNavigation();
    renderOverview();
    history.replaceState(null, "", location.pathname + location.search);
    closeSidebar();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function renderOverview() {
    const items = Object.values(tags).filter(tag => matches(tag.tag, tag)).sort((a, b) => b.institutionCount - a.institutionCount || b.reportCount - a.reportCount || collator.compare(a.tag, b.tag));
    $("#overviewCount").textContent = `${items.length} 个品种`;
    $("#overviewEmpty").hidden = items.length > 0;
    $("#outlookGrid").innerHTML = items.map(item => {
      const directions = Object.entries(item.directionCounts).map(([stance]) => stanceChip(stance)).join("");
      const split = Object.keys(item.directionCounts).length > 1;
      return `<article class="outlook-card ${split ? "has-split" : ""}" data-tag="${escapeHtml(item.tag)}" tabindex="0"><div class="outlook-card-category">${escapeHtml(item.category)}</div><div class="outlook-card-head"><h3>${escapeHtml(item.tag)}</h3><span class="outlook-card-count">${item.institutionCount} 家 · ${item.reportCount} 份</span></div><div class="outlook-card-themes">${item.topThemes.slice(0, 2).map(theme => `<span>${escapeHtml(theme.theme)}</span>`).join("")}</div><div class="outlook-card-bottom">${directions}<a href="#tag=${encodeURIComponent(item.tag)}">查看对照${icon("right")}</a></div></article>`;
    }).join("");
  }

  function showTag(tag) {
    if (!tags[tag]) return;
    selectedTag = tag;
    $("#overviewPanel").hidden = true;
    $("#tagDetail").hidden = false;
    $("#overviewButton").classList.remove("active");
    renderNavigation();
    renderDetail(tags[tag]);
    history.replaceState(null, "", `#tag=${encodeURIComponent(tag)}`);
    closeSidebar();
    window.scrollTo({ top: 0, behavior: "instant" });
  }

  function renderDetail(item) {
    const directions = Object.entries(item.directionCounts).map(([stance, count]) => `${stanceChip(stance)}<span class="direction-count">${count} 份</span>`).join("");
    $("#detailContent").innerHTML = `<div class="detail-hero"><div><div class="eyebrow">${escapeHtml(item.category)} · ANNUAL OUTLOOK</div><h2>${escapeHtml(item.tag)}</h2><p>${item.institutionCount} 家机构 · ${item.reportCount} 份相关报告</p></div><div class="detail-directions">${directions}</div></div><div class="detail-note">${escapeHtml(item.note)}</div>
      ${renderContradictions(item)}
      ${renderDisagreements(item)}
      ${renderReports(item)}
      ${renderConsensus(item)}`;
  }

  function renderContradictions(item) {
    return `<section class="outlook-section"><div class="outlook-section-heading">${icon("layers")}<h3>主要矛盾汇总</h3><span>按机构覆盖与原文出现频次归纳</span></div><div class="contradiction-grid">${item.topThemes.map(theme => `<article class="contradiction-card"><h4>${escapeHtml(theme.theme)}<span>${theme.institutionCount} 家关注</span></h4><p>${escapeHtml(theme.evidence.sentence)}</p>${sourceLink(theme.evidence)}</article>`).join("")}</div></section>`;
  }

  function renderDisagreements(item) {
    const body = item.disagreements.length ? item.disagreements.map(disagreement => `<article class="disagreement-block"><div class="disagreement-title">${escapeHtml(disagreement.theme)}</div><div class="disagreement-sides">${disagreement.sides.map(side => `<div class="disagreement-side">${stanceChip(side.label)}${side.views.map(view => `<div class="disagreement-view"><a href="${reportLink(view.reportId)}">${escapeHtml(view.institution)} · ${escapeHtml(view.title || "")}</a><p>${escapeHtml(view.summary || view.sentence)}</p></div>`).join("")}</div>`).join("")}</div></article>`).join("") : `<div class="section-empty">当前没有可列示的机构方向分歧，或仅有单一机构报告。</div>`;
    return `<section class="outlook-section"><div class="outlook-section-heading">${icon("split")}<h3>分歧观点分列</h3><span>方向为原文关键词归纳，摘要保留机构原意</span></div>${body}</section>`;
  }

  function renderReports(item) {
    return `<section class="outlook-section"><div class="outlook-section-heading">${icon("book")}<h3>机构观点汇总</h3><span>${item.reportCount} 份报告 · 点击回原 PDF</span></div><div class="report-view-grid">${item.reports.map(report => `<article class="report-view-card"><div class="report-view-top"><span class="report-view-institution">${escapeHtml(report.institution)}</span>${stanceChip(report.stance)}</div><h4 class="report-view-title">${escapeHtml(report.title)}</h4><p class="report-view-summary">${escapeHtml(report.summary)}</p>${report.outlook ? `<div class="report-view-outlook"><b>价格 / 策略展望</b>${escapeHtml(report.outlook)}</div>` : ""}<div class="report-view-themes">${report.themes.slice(0, 4).map(theme => `<span>${escapeHtml(theme)}</span>`).join("")}</div><a class="report-view-link" href="${reportLink(report.id)}">阅读原始 PDF${icon("right")}</a></article>`).join("")}</div></section>`;
  }

  function renderConsensus(item) {
    const body = item.consensus.length ? `<div class="consensus-list">${item.consensus.map(consensus => `<article class="consensus-card"><h4>${escapeHtml(consensus.theme)}</h4><span>${escapeHtml(consensus.text)}</span><div class="consensus-evidence">${consensus.evidence.map(view => `<div>${sourceLink(view)}<p>${escapeHtml(view.sentence)}</p></div>`).join("")}</div></article>`).join("")}</div>` : `<div class="section-empty">单一机构报告无法形成机构间共识对照。</div>`;
    return `<section class="outlook-section"><div class="outlook-section-heading">${icon("layers")}<h3>共识与共同关注</h3><span>共同关注不等同于方向完全一致</span></div>${body}</section>`;
  }

  function openSidebar() { $("#sidebar").classList.add("open"); $("#sidebarBackdrop").classList.add("visible"); }
  function closeSidebar() { $("#sidebar").classList.remove("open"); $("#sidebarBackdrop").classList.remove("visible"); }

  $("#overviewButton").addEventListener("click", showOverview);
  $("#backOverview").addEventListener("click", showOverview);
  $("#mobileMenu").addEventListener("click", openSidebar);
  $("#sidebarClose").addEventListener("click", closeSidebar);
  $("#sidebarBackdrop").addEventListener("click", closeSidebar);
  $("#tagSearch").addEventListener("input", event => { query = normalize(event.target.value); showOverview(); });
  document.addEventListener("click", event => {
    const target = event.target.closest("[data-tag]");
    if (target) showTag(target.dataset.tag);
  });
  $("#outlookGrid").addEventListener("keydown", event => {
    if ((event.key === "Enter" || event.key === " ") && event.target.dataset.tag) { event.preventDefault(); showTag(event.target.dataset.tag); }
  });
  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") { event.preventDefault(); $("#tagSearch").focus(); }
    if (event.key === "Escape") { if (selectedTag) showOverview(); else closeSidebar(); }
  });
  window.addEventListener("hashchange", () => {
    const tag = new URLSearchParams(location.hash.slice(1)).get("tag");
    if (tag && tags[tag]) showTag(tag);
    else if (!tag) showOverview();
  });
  initialize();
})();
