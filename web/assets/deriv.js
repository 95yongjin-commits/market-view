/*! Daily Market View · 2026.12 */
/* 파생 수급(테스트): 한 줄 판정 · 코스피200 선물 투자자별 순매수 · 프로그램 매매 · 베이시스 · 만기 일정 */
(function () {
  "use strict";
  function start() {
    const { $, esc, isN, cls, seg, showTip, hideTip, staleBadge, WD } = window.MV;
    const box = $("#dvBox");
    if (!box) return;
    let D = null, inv = "외국인";
    const C = { 외국인: "var(--c-for)", 개인: "var(--c-ind)", 기관: "var(--c-ins)" };

    const eok = (v) => (isN(v) ? (v > 0 ? "+" : "") + Math.round(v).toLocaleString("en-US") : "–");
    const sp = (v, u = "억") => `<span class="${cls(v)}">${eok(v)}${isN(v) ? u : ""}</span>`;
    const md = (d) => `${+d.slice(5, 7)}/${+d.slice(8, 10)}`;
    const ez = (t) => `<p class="dv-ez"><b>쉽게 말하면</b> ${t}</p>`;

    fetch(`data/deriv.json?t=${Date.now()}`).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((d) => {
      D = d;
      if (!D || !D.fut) { box.innerHTML = `<div class="err">파생 수급 데이터를 불러오지 못했습니다.</div>`; return; }
      $("#asof-dv").innerHTML = `KRX ${esc(D.asof)} 장마감 기준 · 단위 억원` + staleBadge("deriv");
      render();
    });

    function render() {
      const S = D.summary, E = D.expiry, b = S.basis_today, p = S.prog_today;
      const last = D.fut[D.fut.length - 1];
      const ed = new Date(E.date + "T00:00:00");
      box.innerHTML = `
        <div class="dv-chips">${D.chips.map((c) => `<span class="dv-chip ${c.tone}">${esc(c.text)}</span>`).join("")}</div>
        <div class="dv-grid">
          <div class="card">
            <div class="card-h"><h3>코스피200 선물 · 투자자별 순매수</h3><div class="seg sm" id="dvInv"></div></div>
            <div class="ft">${["외국인", "개인", "기관"].map((k) => `<div><span class="k"><i style="background:${C[k]}"></i>${k}</span><span class="v">${sp(last[k], "")}</span></div>`).join("")}</div>
            <div class="dv-kpi" id="dvKpi"></div>
            <div id="dvFut"></div>
            ${ez("외국인이 선물을 며칠째 사거나 팔고 있는지가 핵심입니다. 선물은 지수 전체에 거는 것이라 현물보다 방향이 먼저 드러나는 경우가 많습니다. 다만 현물을 들고 있는 외국인이 헤지로 선물을 팔기도 해서, 순매수가 곧 상승을 뜻하지는 않습니다.")}
          </div>
          ${costCard()}
          <div class="card">
            <div class="card-h"><h3>프로그램 매매 · 코스피</h3></div>
            <div class="ft">
              <div><span class="k"><i style="background:var(--accent)"></i>비차익</span><span class="v">${sp(p && p.비차익, "")}</span></div>
              <div><span class="k"><i style="background:var(--faint)"></i>차익</span><span class="v">${sp(p && p.차익, "")}</span></div>
              <div><span class="k">5일 비차익</span><span class="v">${sp(S.prog_bi_5d, "")}</span></div>
            </div>
            <div id="dvProg"></div>
            ${ez("비차익은 외국인·기관이 대형주를 바구니로 한꺼번에 사고파는 주문입니다. 대량 매도가 나오면 삼성전자·SK하이닉스 같은 대형주가 함께 밀립니다. 차익은 선물과 현물의 가격 차이를 노린 기계적 매매라 베이시스를 따라 움직입니다.")}
          </div>
          <div class="card">
            <div class="card-h"><h3>베이시스 <span class="muted sm-txt">${esc(b ? b.name : "")}</span></h3></div>
            <div class="ft">
              <div><span class="k">선물</span><span class="v">${b ? b.fut.toFixed(2) : "–"}</span></div>
              <div><span class="k">코스피200</span><span class="v">${b ? b.spot.toFixed(2) : "–"}</span></div>
              <div><span class="k">베이시스</span><span class="v ${cls(b && b.basis)}">${b && isN(b.basis) ? (b.basis > 0 ? "+" : "") + b.basis.toFixed(2) : "–"}</span></div>
            </div>
            <div id="dvBasis"></div>
            ${ez("베이시스 = 선물값 − 현물값입니다. 플러스(콘탱고)면 정상이고, 마이너스(백워데이션)로 떨어지면 '현물 팔고 선물 사는' 차익 매도가 나오기 쉬워 지수에 부담이 됩니다. 점선은 금리 등을 반영한 이론 베이시스입니다.")}
          </div>
          <div class="card">
            <div class="card-h"><h3>만기 일정</h3></div>
            <div class="dv-exp">
              <div><b>${md(E.date)}(${WD[ed.getDay()]})</b><span>${E.quad ? "선물·옵션 동시만기" : "옵션 만기"}</span></div>
              <em class="${E.dday <= 5 ? "hot" : ""}">${E.dday === 0 ? "오늘" : "D-" + E.dday}</em>
            </div>
            ${E.quad ? "" : `<p class="dv-sub">다음 동시만기 ${md(E.next_quad)} · D-${E.next_quad_dday}</p>`}
            ${ez("옵션은 매월 둘째 목요일, 선물은 3·6·9·12월 둘째 목요일에 만기가 돌아옵니다. 만기일에는 쌓여 있던 차익 물량이 장 마감 동시호가에 한꺼번에 정리되면서 막판 변동성이 커질 수 있습니다. 휴장일과 겹치면 하루 앞당겨집니다.")}
          </div>
        </div>
        ${mpCard()}
        <p class="hint">자료: 한국거래소(KRX) 장마감 확정치. 판정 문구는 지표를 기계적으로 읽은 참고용이며 매수·매도 권유가 아닙니다.</p>`;
      seg($("#dvInv"), ["외국인", "개인", "기관"].map((k) => ({ k, l: k })), inv, (v) => { inv = v; drawFut(); });
      drawFut();
      bars($("#dvProg"), D.prog, [["비차익", "var(--accent)"], ["차익", "var(--faint)"]], false);
      basisLine($("#dvBasis"), D.basis);
      if (D.cost) costLine($("#dvCost"), D.cost);
      if (D.maxpain && D.maxpain.oi) oiBars($("#dvOi"), D.maxpain);
    }

    // 투자자별 선물 추정 평단 (직전 동시만기 다음 날부터 누적)
    function costCard() {
      const c = D.cost;
      if (!c) return "";
      const f = c.now["외국인"], won = (v) => (isN(v) ? (v > 0 ? "+" : "") + Math.round(v).toLocaleString("en-US") + "억" : "–");
      const side = (n) => (n.pos > 0 ? "매수" : n.pos < 0 ? "매도" : "없음");
      const zone = (n) => (!n.avg ? "–" : n.pos > 0 ? `${n.avg.toFixed(1)} 위` : `${n.avg.toFixed(1)} 아래`);
      const man = (v) => (Math.abs(v) >= 10000 ? (Math.abs(v) / 10000).toFixed(1) + "만" : Math.abs(v).toLocaleString("en-US"));
      const winNow = f.avg && (f.pos > 0 ? c.price >= f.avg : c.price <= f.avg);
      return `<div class="card">
        <div class="card-h"><h3>선물 추정 평단 <span class="muted sm-txt">${md(c.start)} 이후 · ${esc(c.contract)}</span></h3></div>
        ${f.avg ? `<div class="dv-cost">
          <div><span>외국인 추정 평단</span><b>${f.avg.toFixed(2)}</b></div>
          <div><span>현재 선물</span><b>${c.price.toFixed(2)}</b><small class="${cls(f.gap)}">평단 대비 ${f.gap > 0 ? "+" : ""}${f.gap.toFixed(2)}%</small></div>
        </div>
        <p class="dv-say">외국인은 ${md(c.start)} 이후 선물 <b>${side(f)} ${man(f.pos)}계약</b>을 쌓았습니다. 지수가 <b>${zone(f)}</b>에 있으면 외국인 수익 구간이고, 지금은 <b class="${winNow ? "up" : "down"}">${winNow ? "외국인 수익" : "외국인 손실"} 구간</b>(평가 ${won(f.pnl)})입니다.</p>` : ""}
        <div class="dv-tbl">
          <div class="dv-tr th"><span>투자자</span><span>포지션</span><span>추정 평단</span><span>수익 구간</span><span>평가손익</span></div>
          ${["외국인", "개인", "기관"].map((k) => { const n = c.now[k]; return `<div class="dv-tr">
            <span><i style="background:${C[k]}"></i>${k}</span><span class="${cls(n.pos)}">${side(n)} ${n.pos ? man(n.pos) : ""}</span>
            <span>${n.avg ? n.avg.toFixed(1) : "–"}</span><span>${zone(n)}</span><span class="${cls(n.pnl)}">${won(n.pnl)}</span></div>`; }).join("")}
        </div>
        <div id="dvCost"></div>
        ${ez(`투자자별로 선물을 평균 얼마에 잡았는지 추정한 값입니다. 매수 포지션이면 지수가 평단 위에 있어야, 매도 포지션이면 평단 아래에 있어야 수익입니다. 직전 동시만기 다음 날(${md(c.start)})부터 매일 순매수 계약 수 × 그날 최근월물 종가로 쌓은 <b>추정치</b>라, 그 전에 들고 있던 포지션이나 현물 헤지 목적인지는 반영되지 않습니다. 만기가 지나면 새로 계산을 시작합니다.`)}
      </div>`;
    }

    // 옵션 맥스페인 + 지난 만기 검증 + 투자자별 콜·풋
    function mpCard() {
      const m = D.maxpain;
      if (!m || !m.max_pain) return "";
      const ed = new Date(m.expiry + "T00:00:00"), st = m.stat, f5 = m.flow5 || {};
      const e1 = (v) => (isN(v) ? (v > 0 ? "+" : "") + v.toLocaleString("en-US", { maximumFractionDigits: 0 }) : "–");
      return `<div class="card dv-wide">
        <div class="card-h"><h3>옵션 맥스페인 <span class="muted sm-txt">${m.month.slice(0, 4)}년 ${+m.month.slice(4)}월물 · 만기 ${md(m.expiry)}(${WD[ed.getDay()]}) · ${md(m.asof)} 미결제약정</span></h3></div>
        <div class="dv-mp">
          <div class="dv-cost">
            <div><span>맥스페인</span><b>${m.max_pain.toFixed(1)}</b></div>
            <div><span>현재 코스피200</span><b>${m.spot.toFixed(2)}</b><small class="${cls(m.gap)}">맥스페인 대비 ${m.gap > 0 ? "+" : ""}${m.gap.toFixed(2)}%</small></div>
          </div>
          <p class="dv-say">만기일 코스피200이 <b>${m.max_pain.toFixed(1)}</b>에서 끝나면 옵션을 산 쪽 전체의 손실이 가장 커집니다. 지금 지수는 그보다 <b>${Math.abs(m.gap).toFixed(1)}% ${m.gap < 0 ? "아래" : "위"}</b>에 있습니다.</p>
          <div id="dvOi"></div>
          ${st ? `<div class="dv-check">
            <b>지난 ${st.n}번 만기로 검증해 보면</b>
            <div class="dv-kpi">
              <div><span>±1% 안에서 끝남</span><b>${st.in1}/${st.n}번</b></div>
              <div><span>±2% 안에서 끝남</span><b>${st.in2}/${st.n}번</b></div>
              <div><span>전날보다 맥스페인 쪽으로</span><b>${st.toward}/${st.n}번</b></div>
            </div>
            <p>만기 전날 미결제약정으로 구한 맥스페인과 만기일 코스피200 종가의 차이는 평균 <b>${st.avg}%</b>였습니다. ${st.in2 <= st.n / 4 ? "최근에는 지수 변동이 커서 '만기에 맥스페인으로 끌려간다'는 얘기가 잘 맞지 않았습니다." : "맥스페인 근처에서 끝난 경우가 적지 않았습니다."}</p>
            <details><summary>만기별 보기</summary><div class="dv-tbl">
              <div class="dv-tr th"><span>만기</span><span>맥스페인</span><span>전날</span><span>만기일</span><span>차이</span></div>
              ${m.hist.map((h) => `<div class="dv-tr"><span>${h.month.slice(2).replace("-", ".")}</span><span>${h.max_pain.toFixed(1)}</span><span>${h.before.toFixed(1)}</span><span>${h.final.toFixed(1)}</span><span class="${cls(h.gap)}">${h.gap > 0 ? "+" : ""}${h.gap.toFixed(1)}%</span></div>`).join("")}
            </div></details>
          </div>` : ""}
          <div class="dv-tbl">
            <div class="dv-tr th dv-of"><span>최근 5일 옵션 순매수(억원)</span><span>콜</span><span>풋</span></div>
            ${["외국인", "개인", "기관"].map((k) => `<div class="dv-tr dv-of"><span><i style="background:${C[k]}"></i>${k}</span><span class="${cls(f5.C && f5.C[k])}">${e1(f5.C && f5.C[k])}</span><span class="${cls(f5.P && f5.P[k])}">${e1(f5.P && f5.P[k])}</span></div>`).join("")}
          </div>
          ${ez("맥스페인은 행사가마다 쌓인 콜·풋 미결제약정을 보고, 만기일 지수가 어디서 끝나야 옵션을 산 사람들이 가장 많이 잃는지 계산한 값입니다. 옵션은 주로 개인이 사고 외국인·기관이 판다는 통념 때문에 '만기 때 지수가 맥스페인 쪽으로 끌려간다'는 얘기가 나옵니다. 다만 행사가별로 누가 들고 있는지는 공개되지 않아 투자자별로 나눌 수는 없고, 위 검증처럼 실제로 맞는지는 시기마다 다릅니다. 옵션 순매수는 프리미엄(옵션 가격) 기준 금액이라 선물보다 단위가 작습니다.")}
        </div>
      </div>`;
    }

    function oiBars(el, m) {
      const rows = m.oi, W = Math.max(el.clientWidth || 320, 260), H = 180, pl = 44, pr = 6, pb = 20, pt = 22;
      const mx = Math.max(1, ...rows.flatMap((r) => [r.c, r.p]));
      const y0 = pt + (H - pt - pb) / 2, sc = (H - pt - pb) / 2 / mx;
      const lo = rows[0].k, hi = rows[rows.length - 1].k, x = (k) => pl + ((k - lo) / (hi - lo || 1)) * (W - pl - pr);
      const bw = Math.max(1.5, (W - pl - pr) / rows.length - 1);
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      s += `<line x1="${pl}" x2="${W - pr}" y1="${y0}" y2="${y0}" stroke="var(--line-2)"/>`;
      s += `<text x="${pl - 6}" y="${pt + 8}" text-anchor="end" font-size="10.5" fill="var(--muted)">콜</text><text x="${pl - 6}" y="${H - pb}" text-anchor="end" font-size="10.5" fill="var(--muted)">풋</text>`;
      rows.forEach((r) => {
        const cx = x(r.k) - bw / 2;
        s += `<rect x="${cx.toFixed(1)}" y="${(y0 - r.c * sc).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(r.c * sc, 0.3).toFixed(1)}" fill="var(--up)" opacity=".8"/>`;
        s += `<rect x="${cx.toFixed(1)}" y="${y0}" width="${bw.toFixed(1)}" height="${Math.max(r.p * sc, 0.3).toFixed(1)}" fill="var(--down)" opacity=".8"/>`;
        s += `<rect class="hit" data-k="${r.k}" x="${cx - 1}" y="0" width="${bw + 2}" height="${H}" fill="transparent"/>`;
      });
      // 두 세로선 라벨은 맨 위에, 서로 반대쪽으로 (맥스페인이 오른쪽이면 맥스페인 라벨은 선 오른쪽, 현재 라벨은 선 왼쪽)
      const right = m.max_pain >= m.spot;
      const vl = (v, c, t, side) => `<line x1="${x(v)}" x2="${x(v)}" y1="${pt - 4}" y2="${H - pb}" stroke="${c}" stroke-width="1.5" stroke-dasharray="4 3"/><text x="${x(v) + (side === "start" ? 4 : -4)}" y="${pt - 3}" text-anchor="${side}" font-size="10.5" font-weight="700" fill="${c}">${t}</text>`;
      s += vl(m.max_pain, "var(--accent)", `맥스페인 ${m.max_pain.toFixed(1)}`, right ? "start" : "end") + vl(m.spot, "var(--ink)", `현재 ${m.spot.toFixed(1)}`, right ? "end" : "start");
      [lo, hi].forEach((k, i) => (s += `<text x="${x(k)}" y="${H - 5}" text-anchor="${["start", "end"][i]}" font-size="10.5" fill="var(--muted)">${k.toFixed(0)}</text>`));
      s += "</svg>";
      el.innerHTML = `<div class="fchart">${s}</div><div class="legend"><span><i style="background:var(--up)"></i>콜 미결제약정</span><span><i style="background:var(--down)"></i>풋 미결제약정</span><span>현재가 ±12% 행사가</span></div>`;
      const svg = el.querySelector("svg"), by = Object.fromEntries(rows.map((r) => [r.k, r]));
      svg.onmousemove = (e) => {
        const h = e.target.closest(".hit");
        if (!h) return hideTip();
        const r = by[h.dataset.k];
        showTip(e, `<b>행사가 ${r.k.toFixed(1)}</b><br>콜 ${r.c.toLocaleString("en-US")}계약<br>풋 ${r.p.toLocaleString("en-US")}계약`);
      };
      svg.onmouseleave = hideTip;
    }

    function costLine(el, c) {
      const rows = c.series, W = Math.max(el.clientWidth || 320, 260), H = 170, pl = 44, pr = 8, pb = 20, pt = 10;
      const ks = ["fut", "외국인", "개인", "기관"];
      const vals = rows.flatMap((r) => ks.map((k) => r[k])).filter(isN);
      const lo = Math.min(...vals), hi = Math.max(...vals), pad = (hi - lo) * 0.06 || 1;
      const n = rows.length, x = (i) => pl + (n > 1 ? (i * (W - pl - pr)) / (n - 1) : 0), y = (v) => pt + ((hi + pad - v) * (H - pt - pb)) / (hi - lo + 2 * pad);
      const pts = (k) => rows.map((r, i) => (isN(r[k]) ? `${x(i).toFixed(1)},${y(r[k]).toFixed(1)}` : "")).filter(Boolean).join(" ");
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      [hi, (hi + lo) / 2, lo].forEach((t) => (s += `<line x1="${pl}" x2="${W - pr}" y1="${y(t)}" y2="${y(t)}" stroke="var(--line)" stroke-dasharray="2 3"/><text x="${pl - 6}" y="${y(t) + 4}" text-anchor="end" font-size="10.5" fill="var(--muted)">${t.toFixed(0)}</text>`));
      s += `<polyline fill="none" stroke="var(--ink)" stroke-width="2" points="${pts("fut")}"/>`;
      ["개인", "기관", "외국인"].forEach((k) => (s += `<polyline fill="none" stroke="${C[k]}" stroke-width="${k === "외국인" ? 2 : 1.3}" stroke-dasharray="${k === "외국인" ? "" : "4 3"}" points="${pts(k)}"/>`));
      rows.forEach((r, i) => { if (i % 15 === (n - 1) % 15) s += `<text x="${x(i)}" y="${H - 5}" text-anchor="${i === n - 1 ? "end" : "middle"}" font-size="10.5" fill="var(--muted)">${md(r.date)}</text>`; });
      rows.forEach((r, i) => (s += `<rect class="hit" data-i="${i}" x="${x(i) - (W - pl - pr) / n / 2}" y="0" width="${(W - pl - pr) / n}" height="${H}" fill="transparent"/>`));
      s += "</svg>";
      el.innerHTML = `<div class="fchart">${s}</div><div class="legend"><span><i style="background:var(--ink);height:2px"></i>선물 종가</span>${["외국인", "개인", "기관"].map((k) => `<span><i style="background:${C[k]};height:2px"></i>${k} 평단</span>`).join("")}</div>`;
      const svg = el.querySelector("svg");
      svg.onmousemove = (e) => {
        const h = e.target.closest(".hit");
        if (!h) return hideTip();
        const r = rows[+h.dataset.i];
        showTip(e, `<b>${r.date}</b><br>선물 ${r.fut.toFixed(2)}<br>${["외국인", "개인", "기관"].map((k) => `${k} 평단 ${isN(r[k]) ? r[k].toFixed(2) : "–"}`).join("<br>")}`);
      };
      svg.onmouseleave = hideTip;
    }

    function drawFut() {
      const v = D.fut.map((r) => r[inv]);
      const st = (() => { let n = 0, s = 0; for (const x of v.slice().reverse()) { const g = Math.sign(x); if (!g || (s && g !== s)) break; s = g; n++; } return n * s; })();
      const sum = (a) => a.reduce((x, y) => x + y, 0);
      $("#dvKpi").innerHTML = `
        <div><span>연속</span><b class="${cls(st)}">${st ? `${Math.abs(st)}일 순${st > 0 ? "매수" : "매도"}` : "–"}</b></div>
        <div><span>5일 누적</span><b>${sp(sum(v.slice(-5)))}</b></div>
        <div><span>${v.length}일 누적</span><b>${sp(sum(v))}</b></div>`;
      bars($("#dvFut"), D.fut, [[inv, C[inv]]], true);
    }

    // 막대(+/-) 차트. cum=true면 누적선을 함께 그린다.
    function bars(el, rows, ser, cum) {
      const W = Math.max(el.clientWidth || 320, 260), H = 160, pl = 46, pr = cum ? 46 : 6, pb = 20, pt = 8;
      const mx = Math.max(1, ...rows.flatMap((r) => ser.map(([k]) => Math.abs(r[k] || 0))));
      const y0 = pt + (H - pt - pb) / 2, sc = (H - pt - pb) / 2 / mx;
      const n = rows.length || 1, gw = (W - pl - pr) / n, bw = Math.max(2, Math.min(12, (gw - 3) / ser.length));
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      s += `<line x1="${pl}" x2="${W - pr}" y1="${y0}" y2="${y0}" stroke="var(--line-2)"/>`;
      [mx, -mx].forEach((t) => (s += `<text x="${pl - 6}" y="${y0 - t * sc + 4}" text-anchor="end" font-size="10.5" fill="var(--muted)">${eok(t)}</text>`));
      rows.forEach((r, i) => {
        const gx = pl + i * gw + (gw - bw * ser.length) / 2;
        ser.forEach(([k, c], j) => {
          const v = r[k] || 0, h = Math.abs(v) * sc;
          const col = ser.length === 1 ? (v >= 0 ? "var(--up)" : "var(--down)") : c;
          s += `<rect x="${(gx + j * bw).toFixed(1)}" y="${(v >= 0 ? y0 - h : y0).toFixed(1)}" width="${(bw - 1).toFixed(1)}" height="${Math.max(h, 0.5).toFixed(1)}" fill="${col}" rx="1"/>`;
        });
        s += `<rect class="hit" data-i="${i}" x="${pl + i * gw}" y="0" width="${gw}" height="${H}" fill="transparent"/>`;
        if (i % 5 === (n - 1) % 5) s += `<text x="${pl + i * gw + gw / 2}" y="${H - 5}" text-anchor="middle" font-size="10.5" fill="var(--muted)">${md(r.date)}</text>`;
      });
      let acc = [];
      if (cum) {
        const k = ser[0][0];
        let a = 0; acc = rows.map((r) => (a += r[k] || 0));
        const cm = Math.max(1, ...acc.map(Math.abs)), cs = (H - pt - pb) / 2 / cm;
        s += `<polyline fill="none" stroke="var(--ink-2)" stroke-width="1.6" points="${acc.map((v, i) => `${(pl + i * gw + gw / 2).toFixed(1)},${(y0 - v * cs).toFixed(1)}`).join(" ")}"/>`;
        [cm, -cm].forEach((t) => (s += `<text x="${W - pr + 6}" y="${y0 - t * cs + 4}" font-size="10.5" fill="var(--muted)">${eok(t)}</text>`));
      }
      s += "</svg>";
      el.innerHTML = `<div class="fchart">${s}</div><div class="legend">${ser.map(([k, c]) => `<span><i style="background:${ser.length === 1 ? "var(--up)" : c}"></i>${k}${ser.length === 1 ? " 일별" : ""}</span>`).join("")}${cum ? `<span><i style="background:var(--ink-2);height:2px"></i>누적</span>` : ""}<span>최근 ${n}거래일</span></div>`;
      const svg = el.querySelector("svg");
      svg.onmousemove = (e) => {
        const h = e.target.closest(".hit");
        if (!h) return hideTip();
        const i = +h.dataset.i, r = rows[i];
        showTip(e, `<b>${r.date}</b><br>${ser.map(([k]) => `${k} ${sp(r[k])}`).join("<br>")}${cum ? `<br>누적 ${sp(acc[i])}` : ""}${isN(r.k200) ? `<br>코스피200 ${r.k200.toFixed(2)}` : ""}`);
      };
      svg.onmouseleave = hideTip;
    }

    function basisLine(el, rows) {
      const W = Math.max(el.clientWidth || 320, 260), H = 130, pl = 40, pr = 6, pb = 20, pt = 8;
      const vals = rows.flatMap((r) => [r.basis, r.theory]).filter(isN);
      if (!vals.length) { el.innerHTML = ""; return; }
      let lo = Math.min(0, ...vals), hi = Math.max(0, ...vals);
      if (hi - lo < 1) hi += 0.5, lo -= 0.5;
      const n = rows.length, x = (i) => pl + (n > 1 ? (i * (W - pl - pr)) / (n - 1) : 0), y = (v) => pt + ((hi - v) * (H - pt - pb)) / (hi - lo);
      const line = (k) => rows.map((r, i) => (isN(r[k]) ? `${x(i).toFixed(1)},${y(r[k]).toFixed(1)}` : "")).filter(Boolean).join(" ");
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}">`;
      s += `<line x1="${pl}" x2="${W - pr}" y1="${y(0)}" y2="${y(0)}" stroke="var(--line-2)"/>`;
      [hi, 0, lo].forEach((t) => (s += `<text x="${pl - 6}" y="${y(t) + 4}" text-anchor="end" font-size="10.5" fill="var(--muted)">${t.toFixed(1)}</text>`));
      s += `<polyline fill="none" stroke="var(--muted)" stroke-dasharray="3 3" stroke-width="1.2" points="${line("theory")}"/>`;
      s += `<polyline fill="none" stroke="var(--accent)" stroke-width="1.8" points="${line("basis")}"/>`;
      rows.forEach((r, i) => { if (i % 5 === (n - 1) % 5) s += `<text x="${x(i)}" y="${H - 5}" text-anchor="${i === n - 1 ? "end" : "middle"}" font-size="10.5" fill="var(--muted)">${md(r.date)}</text>`; });
      s += "</svg>";
      el.innerHTML = `<div class="fchart">${s}</div><div class="legend"><span><i style="background:var(--accent);height:2px"></i>시장 베이시스</span><span><i style="background:var(--muted);height:2px"></i>이론 베이시스</span></div>`;
    }

    let rz;
    addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => D && render(), 150); });
  }
  if (window.MV) start(); else document.addEventListener("mv:ready", start, { once: true });
})();
