/*! Daily Market View · 2026.12 */
/* 주간 테마: 주차별 이슈 테마 → 상승 이유 · 종목별 거래대금 · 향후 일정. 같은 테마가 이어지면 'N주 연속' */
(function () {
  "use strict";
  function start() {
    const { $, esc, isN, cls, pct, staleBadge } = window.MV;
    const box = $("#leadBox");
    if (!box) return;
    let D = null, wi = 0;

    const eok = (v) => {
      if (!isN(v)) return "–";
      return Math.abs(v) >= 10000 ? (v / 10000).toFixed(2) + "조" : Math.round(v).toLocaleString("en-US") + "억";
    };
    const md = (d) => (d ? `${+d.slice(5, 7)}/${+d.slice(8, 10)}` : "");
    const WD = ["일", "월", "화", "수", "목", "금", "토"];
    const dday = (d) => {
      if (!d) return "";
      const t = new Date(); t.setHours(0, 0, 0, 0);
      const n = Math.round((new Date(d + "T00:00:00") - t) / 864e5);
      return n === 0 ? "D-day" : n > 0 ? `D-${n}` : "지남";
    };

    fetch(`data/leaders.json?t=${Date.now()}`).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((d) => {
      D = d;
      if (!D || !D.weeks || !D.weeks.length) { box.innerHTML = `<div class="err">주간 테마 데이터를 불러오지 못했습니다.</div>`; return; }
      $("#asof-ld").innerHTML = `${esc(D.asof || "")} 종가 기준 · 갱신 ${esc(D.updated || "")}` + staleBadge("leaders");
      render();
    });

    function render() {
      const W = D.weeks[wi];
      // 주차별 테마 이력 (최근 8주) — 같은 테마가 이어지면 표시
      const hist = D.weeks.slice(0, 8).map((w, i) => `
        <button type="button" class="lw-row${i === wi ? " on" : ""}" data-i="${i}">
          <span class="lw-wk"><b>${esc(w.label)}</b><small>${esc(w.range)}</small></span>
          <span class="lw-chips">${w.themes.map((t) => `<i class="${t.streak >= 2 ? "hot" : ""}">${esc(t.name)}${t.streak >= 2 ? ` <em>${t.streak}주 연속</em>` : ""}</i>`).join("")}</span>
        </button>`).join("");
      box.innerHTML = `
        <div class="lw-hist"><div class="lw-h"><b>주차별 테마</b><span>같은 테마가 2주 이상 이어지면 <i class="hot">N주 연속</i> — 주도업종 후보</span></div>${hist}</div>
        <div class="lw-title"><h3>${esc(W.label)} <small>${esc(W.range)}</small></h3>${wi > 0 ? `<span class="lw-past">지난 주 테마 · '이후'는 그 주 마지막 날부터 지금까지</span>` : ""}</div>
        <div class="lw-cards">${W.themes.map((t) => card(t, wi > 0)).join("")}</div>
        <p class="hint">등락은 전주 금요일 종가 → 그 주 마지막 종가, 테마 등락은 종목 평균입니다. 거래대금은 종가×거래량으로 계산한 추정치입니다. 상승 이유는 공개 뉴스를 정리한 것이며 특정 종목의 매수·매도 권유가 아닙니다.</p>`;
      box.querySelectorAll(".lw-row").forEach((b) => (b.onclick = () => { wi = +b.dataset.i; render(); }));
    }

    function card(t, past) {
      const mx = Math.max(...t.stocks.map((r) => r.wk_tv || 0), 1);
      const ev = (t.events || []).slice().sort((a, b) => (a.date || "9999").localeCompare(b.date || "9999"));
      const news = t.stocks.flatMap((r) => r.news.map((n) => ({ ...n, s: r.name }))).sort((a, b) => b.d.localeCompare(a.d)).slice(0, 6);
      return `<article class="lw-card">
        <div class="lw-ch"><b>${esc(t.name)}</b>${t.streak >= 2 ? `<span class="lw-st">${t.streak}주 연속 · 주도업종 후보</span>` : ""}</div>
        <div class="lw-kpi">
          <div><span>주간 등락</span><b class="${cls(t.wk_r)}">${pct(t.wk_r, 1)}</b><small>상승 ${t.up}/${t.n}종목</small></div>
          <div><span>주간 거래대금</span><b>${eok(t.wk_tv)}</b><small>${t.n}종목 합계</small></div>
          ${past
            ? `<div><span>이후 등락</span><b class="${cls(t.after_r)}">${pct(t.after_r, 1)}</b><small>그 주 이후 지금까지</small></div>`
            : `<div><span>최근일 거래대금</span><b>${eok(t.tv1)}</b><small>등락 <em class="${cls(t.r1d)}">${pct(t.r1d, 1)}</em></small></div>`}
        </div>
        ${t.why && t.why.length ? `<ul class="lw-why">${t.why.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : `<p class="lw-why empty">상승 이유 입력 전</p>`}
        <div class="lw-tbl">
          <div class="lw-tr th"><span>종목</span><span>주간 등락</span><span>주간 거래대금</span><span>${past ? "이후" : "최근일"}</span></div>
          ${t.stocks.map((r) => `<div class="lw-tr">
            <span class="nm"><b>${esc(r.name)}</b><small>${r.close.toLocaleString("en-US")}원</small></span>
            <span class="${cls(r.wk_r)}">${pct(r.wk_r, 1)}</span>
            <span class="tv"><b>${eok(r.wk_tv)}</b><small>${isN(r.share) ? r.share.toFixed(0) + "%" : ""}</small><i style="width:${Math.max(3, (r.wk_tv / mx) * 100).toFixed(0)}%"></i></span>
            ${past ? `<span class="${cls(r.after_r)}">${pct(r.after_r, 1)}</span>`
                   : `<span class="r1"><em class="${cls(r.r1d)}">${pct(r.r1d, 1)}</em><small>${eok(r.tv1)}</small></span>`}
          </div>`).join("")}
          ${t.missing && t.missing.length ? `<p class="lw-miss">찾지 못한 종목: ${t.missing.map(esc).join(", ")}</p>` : ""}
        </div>
        ${ev.length ? `<div class="lw-ev"><span>향후 일정 · 체크포인트</span>${ev.map((e) => `<p><time>${e.date ? `${md(e.date)}(${WD[new Date(e.date + "T00:00:00").getDay()]})` : "미정"}</time>${esc(e.text)}${e.date ? `<em>${dday(e.date)}</em>` : ""}</p>`).join("")}</div>` : ""}
        ${news.length ? `<details class="lw-news"><summary>관련 뉴스 ${news.length}건</summary>${news.map((n) => `<a href="${esc(n.u)}" target="_blank" rel="noopener"><time>${md(n.d)}</time>${esc(n.t)}</a>`).join("")}</details>` : ""}
      </article>`;
    }
  }
  if (window.MV) start(); else document.addEventListener("mv:ready", start, { once: true });
})();
