/*! Daily Market View · 2026.12 */
/* 주간 테마 · 주도주 추적: 순위표(한눈에) → 테마 카드(신호·지표·종목·뉴스) */
(function () {
  "use strict";
  function start() {
    const { $, esc, isN, cls, pct, spark, seg, staleBadge } = window.MV;
    const box = $("#leadBox");
    if (!box) return;
    let D = null, sort = "tv";

    const eok = (v, sign) => {
      if (!isN(v)) return "–";
      const s = sign && v > 0 ? "+" : "", a = Math.abs(v);
      return s + (a >= 10000 ? (v / 10000).toFixed(1) + "조" : Math.round(v).toLocaleString("en-US") + "억");
    };
    const SIG = [
      ["align", "정배열", (s) => `${s.v}종목`],
      ["tv", "거래대금", (s) => (isN(s.v) ? `평소 ${s.v.toFixed(1)}배` : "–")],
      ["flow", "외인+기관", (s) => eok(s.v, true)],
      ["news", "뉴스", (s) => { const [a, b] = String(s.v).split("/"); return `${a}건 (전주 ${b})`; }],
      ["eps", "실적", (s) => (s.src === "직접" ? { up: "상향", down: "하향", flat: "유지" }[s.v] || "–" : `상향 ${s.up} · 하향 ${s.dn}`)],
    ];
    const dot = (ok) => `<i class="ld-dot ${ok === true ? "on" : ok === false ? "off" : "na"}"></i>`;
    const bars = (arr, w, h) => {
      const a = (arr || []).filter(isN);
      if (!a.length) return "";
      const mx = Math.max(...a) || 1, bw = w / a.length;
      return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" preserveAspectRatio="none" class="ld-bars">${a.map((v, i) =>
        `<rect x="${(i * bw + 1).toFixed(1)}" y="${(h - (v / mx) * h).toFixed(1)}" width="${Math.max(1, bw - 2).toFixed(1)}" height="${((v / mx) * h).toFixed(1)}"${i >= a.length - 5 ? ' class="hi"' : ""}/>`).join("")}</svg>`;
    };

    fetch(`data/leaders.json?t=${Date.now()}`).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((d) => {
      D = d;
      if (!D || !D.weeks) { box.innerHTML = `<div class="err">주간 테마 데이터를 불러오지 못했습니다.</div>`; return; }
      $("#asof-ld").innerHTML = `${esc(D.asof || "")} 종가 기준 · 갱신 ${esc(D.updated || "")}` + staleBadge("leaders");
      render();
      radar();
    });

    /* ── 주도 레이더 ─────────────────────────────── */
    function radar() {
      const rb = $("#radarBox"), R = D.radar;
      if (!rb) return;
      if (!R || !R.items) { rb.innerHTML = `<div class="err">주도 레이더 데이터를 불러오지 못했습니다.</div>`; return; }
      $("#asof-rd").innerHTML = `${esc(D.asof || "")} 종가 기준 · 매주 금요일 단계 기록`;
      const ST = R.stages, SC = ["s0", "s1", "s2", "s3", "s4"];
      const DESC = ["신호 4개 이상 + 상대강도, 그리고 아직 1년간 시장보다 30% 넘게 오르지 않음",
        "신호는 강하지만 이미 1년간 시장보다 30% 넘게 오름 — 과거 같은 경우 6개월 뒤 시장보다 15% 넘게 뒤처진 비율이 57%(덜 오른 경우 13%)",
        "상대강도가 강하거나 신호 3개 — 지켜볼 단계",
        "최근 강했지만 시장 대비 약해지거나 정배열이 무너지는 중",
        "뚜렷한 신호 없음"];
      const SG = [["rs", "상대강도"], ["align", "정배열"], ["walk", "밴드"], ["nh", "신고가"], ["tv", "거래대금"]];
      const cnt = ST.map((_, k) => R.items.filter((z) => z.stage === k).length);
      rb.innerHTML = `
        <div class="rd-sum">${ST.map((l, k) => `<div class="${SC[k]}"><b>${cnt[k]}</b><span>${esc(l)}</span></div>`).join("")}</div>
        <div class="rd-list">${R.items.map((z) => `
          <article class="rd-item">
            <div class="rd-h"><b>${esc(z.name)}</b><small>${esc(z.kind)} · ${z.n}종목</small>
              <span class="rd-st ${SC[z.stage]}">${esc(ST[z.stage])}</span><span class="rd-wk">${z.weeks}주째</span></div>
            <div class="rd-m">
              <div class="rd-sig">${SG.map(([k, l]) => `<span class="${z.sig[k] ? "on" : ""}">${dot(z.sig[k])}${l}</span>`).join("")}</div>
              <div class="rd-num"><span>3개월 시장 대비 <b class="${cls(z.rs63)}">${pct(z.rs63, 1)}</b></span><span>1년 시장 대비 <b class="${cls(z.p52)}">${pct(z.p52, 1)}</b></span></div>
            </div>
            <div class="rd-ch">
              <div><span>최근 13주 단계</span><div class="rd-hist">${z.hist.map((h, i) => `<i class="${SC[h]}" title="${esc(R.weeks[R.weeks.length - z.hist.length + i] || "")} ${esc(ST[h])}"></i>`).join("")}</div></div>
              <div><span>시장 대비 흐름 (6개월)</span>${spark(z.spark, 200, 34, "100%")}</div>
            </div>
            ${z.stage === 1 ? `<p class="rd-warn">이미 1년간 시장보다 ${pct(z.p52, 0)} 오른 상태입니다. 과거에 이런 상태에서 신호가 켜진 경우 6개월 뒤 시장보다 15% 넘게 뒤처진 비율이 57%였습니다(덜 오른 경우 13%).</p>` : ""}
            <div class="rd-det">정배열 ${z.align}% · 밴드 상단 ${z.walk}% · 신고가 근처 ${z.nhp}% · 거래대금 평소 ${isN(z.tvr) ? z.tvr.toFixed(1) : "–"}배
              ${z.top && z.top.length ? `<br>3개월 강한 종목: ${z.top.map((t) => `${esc(t.name)} <em class="${cls(t.r3m)}">${pct(t.r3m, 0)}</em>`).join(" · ")}` : ""}</div>
          </article>`).join("")}</div>
        <div class="rd-legend">${ST.map((l, k) => `<p><span class="rd-st ${SC[k]}">${esc(l)}</span>${esc(DESC[k])}</p>`).join("")}
          <p class="rd-how">신호 5개: <b>상대강도</b> 3개월 수익이 시장보다 높고 전체 묶음 중 상위 1/3인 주가 최근 6주 중 4주 이상 · <b>정배열</b> 종목 절반 이상 · <b>밴드</b> 볼린저밴드가 벌어지며 상단을 타는 정배열 종목 30% 이상 · <b>신고가</b> 52주 신고가 3% 이내 종목 30% 이상 · <b>거래대금</b> 최근 20일 평균이 120일 평균의 1.3배 이상.<br>
          <b>과거 검증</b> (2021~2026, WICS 28개 업종, 그해 연초 구성종목, 신호가 켜진 뒤 26주 코스피 대비): 1년 +30% 미만에서 켜진 경우 중앙값 +4.3%·이긴 비율 67%(15건), +30% 이상에서 켜진 경우 −16.8%·29%(14건). 기준을 10%·20%로 바꿔도 같은 경향이었습니다. 아무 업종을 아무 때나 산 경우는 −0.8%·48%. 정배열+밴드 확장만 켜진 경우는 오히려 평균보다 나빴습니다(−5.4%·41%). 사례가 적고, 과거 결과가 앞으로를 보장하지 않습니다.</p></div>`;
    }

    function all() {
      return D.weeks.flatMap((w, wi) => w.themes.map((t, ti) => ({ ...t, wk: w.label, cur: wi === 0, id: `ld-${wi}-${ti}` })));
    }

    function render() {
      const list = all();
      const key = { tv: (t) => -(t.tv || 0), r5d: (t) => -(t.r5d || -999), score: (t) => -(t.score * 1e6 + (t.tv || 0)) }[sort];
      const ranked = [...list].sort((a, b) => key(a) - key(b));
      box.innerHTML = `
        <div class="ld-rank">
          <div class="ld-rh"><b>테마 순위</b><div id="ldSort" class="seg"></div></div>
          <div class="ld-legend">신호 ${SIG.map(([, l]) => `<span>${l}</span>`).join("")}</div>
          ${ranked.map((t, i) => `<a class="ld-row" href="#${t.id}" data-id="${t.id}">
              <span class="ld-no">${i + 1}</span>
              <span class="ld-nm"><b>${esc(t.name)}</b><small class="${t.cur ? "cur" : ""}">${esc(t.wk)}</small></span>
              <span class="ld-r5 ${cls(t.r5d)}">${pct(t.r5d, 1)}<small>5일</small></span>
              <span class="ld-tv">${eok(t.tv)}<small>${isN(t.share) ? `시장의 ${t.share.toFixed(1)}%` : "오늘"}</small></span>
              <span class="ld-sg">${SIG.map(([k]) => dot(t.sig && t.sig[k] && t.sig[k].ok)).join("")}</span>
            </a>`).join("")}
          <p class="ld-note">점 순서: <b>정배열 · 거래대금 · 외인+기관 · 뉴스 · 실적</b><br>● 충족 ○ 미충족 · 회색 판단 불가 — 정배열: 절반 이상 · 거래대금: 최근 5일 평균이 20일 평균 이상 · 외인+기관: 5일 순매수 · 뉴스: 최근 7일이 그 전 7일 이상 · 실적: 최근 30일 상향 기사가 더 많음</p>
        </div>
        ${D.weeks.map((w, wi) => `<h3 class="ld-wk">${esc(w.label)} 테마${wi === 0 ? " <span>이번 주</span>" : " <span class='old'>계속 추적 중</span>"}</h3>
          <div class="ld-cards">${w.themes.map((t, ti) => card(t, `ld-${wi}-${ti}`)).join("")}</div>`).join("")}`;
      seg($("#ldSort"), [{ k: "tv", l: "거래대금" }, { k: "r5d", l: "5일 등락" }, { k: "score", l: "신호" }], sort, (k) => { sort = k; render(); });
      box.querySelectorAll(".ld-row").forEach((a) => (a.onclick = (e) => {
        e.preventDefault();
        const c = document.getElementById(a.dataset.id);
        if (c) { c.scrollIntoView({ behavior: "smooth", block: "start" }); c.classList.add("flash"); setTimeout(() => c.classList.remove("flash"), 1200); }
      }));
      box.querySelectorAll(".ld-more").forEach((b) => (b.onclick = () => {
        const c = b.closest(".ld-card"); const on = c.classList.toggle("open"); b.textContent = on ? "접기" : `종목 전체 (${c.dataset.n}개)`;
      }));
    }

    function card(t, id) {
      if (!t.stocks || !t.stocks.length) return `<div class="ld-card" id="${id}"><div class="ld-h"><b>${esc(t.name)}</b></div><div class="err">종목 데이터를 찾지 못했습니다.</div></div>`;
      const s = t.sig || {};
      const ep = s.eps || {};
      const SHOW = 4;
      return `<article class="ld-card" id="${id}" data-n="${t.stocks.length}">
        <div class="ld-h"><div><b>${esc(t.name)}</b><span class="ld-sc">신호 ${t.score}/5</span></div>
          <span class="ld-up">오늘 상승 ${t.up}/${t.n}</span></div>
        <p class="ld-why ${t.why ? "" : "empty"}">${t.why ? esc(t.why) : "상승 이유 입력 전 — 아래 뉴스 참고"}</p>
        <div class="ld-kpi">
          <div><span>5일 등락</span><b class="${cls(t.r5d)}">${pct(t.r5d, 1)}</b><small>1일 <em class="${cls(t.r1d)}">${pct(t.r1d, 1)}</em> · 20일 <em class="${cls(t.r20d)}">${pct(t.r20d, 1)}</em></small></div>
          <div><span>오늘 거래대금</span><b>${eok(t.tv)}</b><small>${isN(t.share) ? `시장 전체의 ${t.share.toFixed(1)}%` : ""}</small></div>
          <div><span>외국인 5일</span><b class="${cls(t.f5)}">${eok(t.f5, true)}</b><small>20일 ${eok(t.f20, true)}</small></div>
          <div><span>기관 5일</span><b class="${cls(t.i5)}">${eok(t.i5, true)}</b><small>20일 ${eok(t.i20, true)}</small></div>
        </div>
        <div class="ld-ch">
          <div><span>테마 지수 (60일, 동일가중)</span>${spark(t.idx, 300, 54, "100%")}</div>
          <div><span>테마 거래대금 (20일, 빨간 막대 = 최근 5일)</span>${bars(t.tv_hist, 300, 54)}</div>
        </div>
        <div class="ld-sig">${SIG.map(([k, l, f]) => s[k] ? `<span class="${s[k].ok === true ? "on" : s[k].ok === false ? "off" : "na"}">${dot(s[k].ok)}${l} <b>${esc(f(s[k]))}</b></span>` : "").join("")}</div>
        <div class="ld-tbl">
          <div class="ld-tr th"><span>종목</span><span>1일/5일</span><span>거래대금</span><span>외인/기관</span><span>정배열</span></div>
          ${t.stocks.map((r, i) => `<div class="ld-tr${i >= SHOW ? " ex" : ""}">
            <span class="nm"><b>${esc(r.name)}</b><small>${r.close.toLocaleString("en-US")}</small></span>
            <span><em class="${cls(r.r1d)}">${pct(r.r1d, 1)}</em><em class="${cls(r.r5d)}">${pct(r.r5d, 1)}</em></span>
            <span>${eok(r.tv)}<small>평소 ${r.tv20 ? (r.tv5 / r.tv20).toFixed(1) : "–"}배</small></span>
            <span><em class="${cls(r.f5)}">${eok(r.f5, true)}</em><em class="${cls(r.i5)}">${eok(r.i5, true)}</em></span>
            <span>${r.aligned ? `<i class="ld-al on">${r.streak}일째</i>` : r.aligned === false ? `<i class="ld-al ${r.above20 ? "mid" : "off"}">${r.above20 ? "20일선 위" : "이탈"}</i>` : "–"}</span>
          </div>`).join("")}
        </div>
        ${t.stocks.length > SHOW ? `<button type="button" class="more ld-more">종목 전체 (${t.stocks.length}개)</button>` : ""}
        ${t.news && t.news.length ? `<div class="ld-news"><span>최근 뉴스</span>${t.news.map((n) => `<a href="${esc(n.u)}" target="_blank" rel="noopener"><time>${esc(n.d.slice(5, 10).replace("-", "/"))}</time>${esc(n.t)}</a>`).join("")}</div>` : ""}
        ${ep.items && ep.items.length ? `<div class="ld-news ld-eps"><span>실적 관련 기사</span>${ep.items.map((n) => `<a href="${esc(n.u)}" target="_blank" rel="noopener"><time class="${n.k === "up" ? "up" : "down"}">${n.k === "up" ? "상향" : "하향"}</time>${esc(n.t)}</a>`).join("")}</div>` : ""}
      </article>`;
    }
  }
  if (window.MV) start(); else document.addEventListener("mv:ready", start, { once: true });
})();
