/*! Daily Market View · 2026.12 */
/* 키맨 레이더: 인물 관련 소식 + 관심 분야 주간 추이.
   데이터(약 0.5~1MB)는 첫 화면을 느리게 하지 않도록 '키맨 레이더'를 처음 열 때 받는다. */
(function () {
  "use strict";
  function start() {
    const { $, esc, seg, staleBadge } = window.MV;
    const box = $("#kmBox");
    if (!box) return;
    const NC = "?t=" + Date.now();
    const WD = ["일", "월", "화", "수", "목", "금", "토"];
    let D = null, P = null, kind = "all", field = null, all = false;

    const sec = document.getElementById("sec-keyman");
    const pane = sec && sec.closest(".pane");
    let loaded = false;
    const shown = () => sec.classList.contains("on") && (!pane || pane.classList.contains("on"));
    function load() {
      if (loaded || !shown()) return;
      loaded = true;
      mo.disconnect();
      fetch(`data/keyman.json${NC}`).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((d) => {
        D = d;
        if (!D || !D.people || !D.people.length) { box.innerHTML = `<div class="err">키맨 소식을 불러오지 못했습니다.</div>`; return; }
        P = D.people[0];
        $("#asof-km").innerHTML = `갱신 ${esc(D.updated || "")} · 출처 구글 뉴스·각 회사 공식 사이트` + staleBadge("keyman");
        render();
      });
    }
    // 탭·버튼 전환은 class "on"으로 표시된다 → 바뀔 때마다 보이는지 확인
    const mo = new MutationObserver(load);
    [sec, pane].filter(Boolean).forEach((n) => mo.observe(n, { attributes: true, attributeFilter: ["class"] }));
    load();

    const since = (days) => { const d = new Date(Date.now() - days * 864e5); return d.toISOString().slice(0, 10); };
    const match = (x) => (kind === "all" || (kind === "official" ? x.kind === "official" : x.kind === "news" && x.region === kind))
      && (!field || x.fields.includes(field));

    function bars(weeks, f) {
      const v = weeks.map((w) => (f ? w.f[f] || 0 : w.n));
      const mx = Math.max(1, ...v);
      return `<div class="km-bars" title="주별 건수 (월요일 시작, 맨 오른쪽이 이번 주)">${weeks.map((w, i) =>
        `<div class="km-b"><i style="height:${Math.round((v[i] / mx) * 100)}%"></i><b>${v[i]}</b><small>${esc(w.wk)}</small></div>`).join("")}</div>`;
    }

    function render() {
      const d30 = since(30);
      const recent = P.items.filter((x) => x.t.slice(0, 10) >= d30);
      const fc = D.fields.map((f) => ({ f, n: recent.filter((x) => x.fields.includes(f)).length })).sort((a, b) => b.n - a.n);
      const list = P.items.filter(match);
      const show = all ? list : list.slice(0, 30);
      let last = "", html = "";
      show.forEach((x) => {
        const day = x.t.slice(0, 10);
        if (day !== last) {
          const dt = new Date(day + "T00:00:00");
          html += `<li class="day">${dt.getMonth() + 1}월 ${dt.getDate()}일 (${WD[dt.getDay()]})</li>`;
          last = day;
        }
        const badge = x.kind === "official" ? `<span class="km-off">공식</span>` : "";
        html += `<li class="it"><span class="tm">${x.t.slice(11)}</span><span class="src ${x.region === "global" && x.kind !== "official" ? "g" : ""}">${esc(x.src)}</span>
          <span class="ttl">${badge}<a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a>${x.fields.map((f) => `<span class="tg">${esc(f)}</span>`).join("")}</span></li>`;
      });
      const d7 = since(7);
      const kinds = [{ k: "all", l: "전체" }, ...(P.official ? [{ k: "official", l: `${P.official} 공식` }] : []), { k: "global", l: "해외 보도" }, { k: "kr", l: "국내 보도" }];
      box.innerHTML = `
        <div class="km-people" id="kmPeople">${D.people.map((p) => {
          const n7 = p.items.filter((x) => x.t.slice(0, 10) >= d7).length;
          const top = D.fields.map((f) => [f, p.items.filter((x) => x.t.slice(0, 10) >= d30 && x.fields.includes(f)).length]).sort((a, b) => b[1] - a[1])[0];
          return `<button type="button" class="km-p ${p === P ? "on" : ""}" data-id="${esc(p.id)}"><b>${esc(p.name)}</b><small>${esc(p.role)}</small>
            <span>최근 7일 ${n7}건${top && top[1] ? ` · 30일 최다 <em>${esc(top[0])}</em>` : ""}</span></button>`;
        }).join("")}</div>
        <div class="km-grid">
          <div class="card km-card">
            <div class="km-t">관심 분야 <span class="muted">최근 30일 · 제목 단어 기준</span></div>
            <div class="chips" id="kmFields"><button type="button" class="chip ${field ? "" : "on"}" data-f="">전체<em>${recent.length}</em></button>${fc.map(({ f, n }) =>
              `<button type="button" class="chip ${field === f ? "on" : ""}" data-f="${esc(f)}" ${n ? "" : "disabled"}>${esc(f)}<em>${n}</em></button>`).join("")}</div>
          </div>
          <div class="card km-card">
            <div class="km-t">${field ? esc(field) + " 언급" : "전체 소식"} · 주별 건수 <span class="muted">최근 8주</span></div>
            ${bars(P.weeks, field)}
          </div>
        </div>
        <div class="news-ctrl"><div class="seg sm" id="kmKind"></div><span class="muted sm-txt">${list.length}건 · 제목·링크만 모음, 누르면 원문</span></div>
        <ol class="news">${html || `<li class="empty">조건에 맞는 소식이 없습니다.</li>`}</ol>
        ${list.length > 30 ? `<button type="button" class="nt-more" id="kmMore">${all ? "접기" : `${list.length - 30}건 더 보기`}</button>` : ""}`;
      seg($("#kmKind"), kinds, kind, (k) => { kind = k; all = false; render(); });
      $("#kmFields").onclick = (e) => { const b = e.target.closest("button"); if (!b || b.disabled) return; field = b.dataset.f || null; all = false; render(); };
      $("#kmPeople").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; P = D.people.find((p) => p.id === b.dataset.id) || P; kind = "all"; field = null; all = false; render(); };
      const m = $("#kmMore");
      if (m) m.onclick = () => { all = !all; render(); };
    }
  }
  if (window.MV) start(); else document.addEventListener("mv:ready", start, { once: true });
})();
