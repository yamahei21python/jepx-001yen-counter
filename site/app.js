var DATA = __JEPX_DATA_JSON__;
var COLORS = ["#7a8699","#4a90d9","#12a594","#e5484d","#f76b15","#8e4ec6","#d6409f","#b7791f","#46a758","#d99a06"];
var AREAS = DATA.areas;
var FIRST = DATA.first_date, LAST = DATA.last_date;
// 初期表示は「完了した直近12か月」（データ最終日が月末ならその月まで、そうでなければ前月まで）
function lastComplete12Months(){
  var p = LAST.split("-"), y = +p[0], m = +p[1], d = +p[2];
  var monthEnd = new Date(Date.UTC(y, m, 0)).getUTCDate();
  var endMs = (d === monthEnd) ? parseDate(LAST) : Date.UTC(y, m - 1, 1) - 86400000;
  var end = new Date(endMs);
  var startMs = Date.UTC(end.getUTCFullYear(), end.getUTCMonth() - 11, 1);
  return { from: fmtDate(startMs), to: fmtDate(endMs) };
}
var DEFAULT_RANGE = lastComplete12Months();
var DEFAULT_FROM = DEFAULT_RANGE.from, DEFAULT_TO = DEFAULT_RANGE.to;

function parseDate(s){ var p=s.split("-"); return Date.UTC(+p[0], +p[1]-1, +p[2]); }
function fmtDate(ms){ var d=new Date(ms); function z(n){return (n<10?"0":"")+n;}
  return d.getUTCFullYear()+"-"+z(d.getUTCMonth()+1)+"-"+z(d.getUTCDate()); }
function jpDate(s){ var p=s.split("-"); return p[0]+"年"+(+p[1])+"月"+(+p[2])+"日"; }
function num(n){ return n.toLocaleString("ja-JP"); }
function clampDate(s){ if(s<FIRST) return FIRST; if(s>LAST) return LAST; return s; }
function addYears(s, n){
  // 暦年でn年後（2/29はその年の月末に丸める）
  var p = s.split("-"), y = +p[0] + n, m = +p[1], d = +p[2];
  var dim = new Date(Date.UTC(y, m, 0)).getUTCDate();
  if(d > dim) d = dim;
  function z(v){ return (v<10?"0":"")+v; }
  return y + "-" + z(m) + "-" + z(d);
}
function validDate(s, fallback){
  // 実在する日付だけ通す（2025-13-99 のようなURLパラメータで表示と集計が食い違わないように）
  if(!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return fallback;
  return fmtDate(parseDate(s)) === s ? s : fallback;
}
function esc(s){ return s.replace(/&/g,"&amp;").replace(/</g,"&lt;"); }
function dispName(i){ return AREAS[i] === "システム" ? "システムプライス" : AREAS[i]; }

// ---- state from URL ----
var params = new URLSearchParams(location.search);
var state = {
  from: clampDate(validDate(params.get("from"), DEFAULT_FROM)),
  to: clampDate(validDate(params.get("to"), DEFAULT_TO)),
  areas: null
};
if(state.from > state.to){ var t=state.from; state.from=state.to; state.to=t; }
(function(){
  var a = params.get("areas");
  if(a === "none" || a === ""){
    state.areas = [];  // 0件選択もURLで再現できる
  } else if(a){
    var names = a.split(",").map(function(s){return s.trim();});
    var idx = names.map(function(n){return AREAS.indexOf(n);})
      .filter(function(i,pos,arr){return i>=0 && arr.indexOf(i)===pos;});
    if(idx.length) state.areas = idx;
  }
  if(state.areas === null) state.areas = [AREAS.indexOf("東北"), AREAS.indexOf("九州")];
})();

// ---- controls ----
var fromEl = document.getElementById("from"), toEl = document.getElementById("to");
fromEl.min = toEl.min = FIRST; fromEl.max = toEl.max = LAST;
fromEl.value = state.from; toEl.value = state.to;
document.getElementById("range-note").textContent =
  "データ範囲：" + jpDate(FIRST) + "〜" + jpDate(LAST) + "（受渡日）";

var lastMs = parseDate(LAST);
var PRESETS = [
  {label:"直近12か月", from:DEFAULT_FROM, to:DEFAULT_TO},
  {label:"直近1年", from:fmtDate(lastMs - 364*86400000), to:LAST},
  {label:"2025年度", from:"2025-04-01", to:"2026-03-31"},
  {label:"2024年度", from:"2024-04-01", to:"2025-03-31"},
  {label:"全期間", from:FIRST, to:LAST}
];
var presetsEl = document.getElementById("presets");
PRESETS.forEach(function(p){
  var b = document.createElement("button");
  b.type = "button"; b.textContent = p.label;
  b.title = jpDate(p.from) + "〜" + jpDate(p.to);
  b.dataset.from = p.from; b.dataset.to = p.to;
  b.addEventListener("click", function(){
    state.from = p.from; state.to = p.to;
    fromEl.value = p.from; toEl.value = p.to;
    render();
  });
  presetsEl.appendChild(b);
});

var areasEl = document.getElementById("areas");
var checkboxes = AREAS.map(function(name, i){
  var label = document.createElement("label");
  label.className = "area-chip";
  var cb = document.createElement("input");
  cb.type = "checkbox"; cb.value = i;
  cb.checked = state.areas.indexOf(i) >= 0;
  cb.addEventListener("change", function(){
    state.areas = checkboxes.filter(function(c){return c.checked;})
      .map(function(c){return +c.value;});
    render();
  });
  var dot = document.createElement("span");
  dot.className = "dot"; dot.style.background = COLORS[i];
  label.appendChild(cb); label.appendChild(dot);
  label.appendChild(document.createTextNode(dispName(i)));
  areasEl.appendChild(label);
  return cb;
});
document.getElementById("select-all").addEventListener("click", function(){
  checkboxes.forEach(function(c){c.checked=true;});
  state.areas = AREAS.map(function(_,i){return i;});
  render();
});
document.getElementById("select-none").addEventListener("click", function(){
  checkboxes.forEach(function(c){c.checked=false;});
  state.areas = [];
  render();
});

function onDateChange(){
  // 空欄・不正値は直前の状態に戻す（入力欄と集計値が食い違わないように）
  var f = clampDate(validDate(fromEl.value, state.from));
  var t = clampDate(validDate(toEl.value, state.to));
  if(f > t){ var tmp=f; f=t; t=tmp; }
  state.from = f; state.to = t;
  fromEl.value = f; toEl.value = t;
  render();
}
fromEl.addEventListener("change", onDateChange);
toEl.addEventListener("change", onDateChange);

// ---- aggregation ----
function rowsInRange(){
  // days are sorted; binary search bounds
  var days = DATA.days, lo = 0, hi = days.length;
  while(lo < hi){ var mid=(lo+hi)>>1; if(days[mid][0] < state.from) lo=mid+1; else hi=mid; }
  var start = lo; hi = days.length;
  while(lo < hi){ var mid2=(lo+hi)>>1; if(days[mid2][0] <= state.to) lo=mid2+1; else hi=mid2; }
  return days.slice(start, lo);
}

function syncUrl(){
  var q = new URLSearchParams();
  q.set("from", state.from); q.set("to", state.to);
  q.set("areas", state.areas.length ?
    state.areas.map(function(i){return AREAS[i];}).join(",") : "none");
  try{ history.replaceState(null, "", "?" + q.toString()); }catch(e){}
}

function render(){
  syncUrl();
  Array.prototype.forEach.call(presetsEl.children, function(b){
    var on = b.dataset.from===state.from && b.dataset.to===state.to;
    b.classList.toggle("active", on);
    b.setAttribute("aria-pressed", on ? "true" : "false");
  });
  var rows = rowsInRange();
  var ndays = rows.length;
  document.getElementById("summary-period").textContent =
    jpDate(state.from) + " 〜 " + jpDate(state.to);
  document.getElementById("summary-days").textContent =
    ndays + "日間・全" + num(ndays*48) + "コマ（1日48コマ）";

  var totals = state.areas.map(function(i){
    var c=0, v=0;
    for(var r=0;r<rows.length;r++){ c+=rows[r][1+i]; v+=rows[r][11+i]; }
    return {i:i, name:dispName(i), count:c, valid:v};
  }).sort(function(a,b){return b.count-a.count;});

  document.getElementById("area-label").innerHTML =
    "エリア（複数選択可）" + (state.areas.length ?
      ' <span class="area-count">' + state.areas.length + "件選択中</span>" : "");

  // compare strip (two or more areas)
  var cmp = document.getElementById("compare");
  if(totals.length>=2){
    var hi=totals[0], lo=totals[totals.length-1];
    if(hi.count===lo.count){
      cmp.innerHTML = totals.length===2 ?
        "<strong>" + esc(hi.name) + "</strong>と<strong>" + esc(lo.name) + "</strong>は同じコマ数です。" :
        "選択した" + totals.length + "エリアはすべて同じコマ数（<strong>" + num(hi.count) + "コマ</strong>）です。";
    } else if(totals.length===2){
      var ratio2 = lo.count>0 ? "（" + (hi.count/lo.count).toFixed(2) + "倍）" : "";
      cmp.innerHTML = "<strong>" + esc(hi.name) + "</strong>は<strong>" + esc(lo.name) +
        "</strong>より <strong>" + num(hi.count-lo.count) + "コマ</strong>多く、0.01円になっています" + ratio2 + "。";
    } else {
      var ratioN = lo.count>0 ? "（" + (hi.count/lo.count).toFixed(2) + "倍）" : "";
      cmp.innerHTML = "最多は<strong>" + esc(hi.name) + " " + num(hi.count) + "コマ</strong>、最少は<strong>" +
        esc(lo.name) + " " + num(lo.count) + "コマ</strong>で、差は <strong>" +
        num(hi.count-lo.count) + "コマ</strong>" + ratioN + "です。";
    }
    cmp.style.display = "block";
  } else {
    cmp.style.display = "none";
  }

  // results table
  var res = document.getElementById("results");
  if(!totals.length){
    res.innerHTML = '<p class="empty">エリアを1つ以上選んでください。</p>';
  } else {
    var max = Math.max.apply(null, totals.map(function(t){return t.count;})) || 1;
    res.innerHTML = totals.map(function(t){
      var hours = t.count/2;
      var hoursStr = (hours % 1 === 0 ? num(hours) : hours.toLocaleString("ja-JP",{minimumFractionDigits:1,maximumFractionDigits:1}));
      var pct = t.valid ? (t.count/t.valid*100).toFixed(2) : "—";
      var perDay = ndays ? (t.count/ndays).toFixed(2) : "—";
      return '<div class="row">' +
        '<span class="area-name"><span class="dot" style="background:'+COLORS[t.i]+'"></span>'+esc(t.name)+'</span>' +
        '<span class="count">'+num(t.count)+'<small>コマ</small></span>' +
        '<span class="bar"><i style="width:'+(t.count/max*100).toFixed(1)+'%;background:'+COLORS[t.i]+'"></i></span>' +
        '<span class="stats">' +
          '<span><span class="k">時間換算</span><span class="v">'+hoursStr+'時間</span></span>' +
          '<span><span class="k">割合</span><span class="v">'+pct+'%</span></span>' +
          '<span><span class="k">1日平均</span><span class="v">'+perDay+'コマ</span></span>' +
          '<span><span class="k">有効コマ数</span><span class="v">'+num(t.valid)+'</span></span>' +
        '</span></div>';
    }).join("");
  }

  renderChart(rows);
}

function renderChart(rows){
  var yearly = state.to > addYears(state.from, 3);
  document.getElementById("chart-title").textContent =
    (yearly ? "年別" : "月別") + "推移（0.01円コマ数）";
  document.getElementById("legend").innerHTML = state.areas.map(function(i){
    return '<span><span class="dot" style="background:'+COLORS[i]+'"></span>'+esc(dispName(i))+'</span>';
  }).join("");
  var chartEl = document.getElementById("chart");
  var readout = document.getElementById("chart-readout");
  if(!state.areas.length || !rows.length){
    chartEl.innerHTML = '<p class="empty">表示するデータがありません。</p>';
    readout.textContent = "";
    return;
  }
  // buckets
  var buckets = [], byKey = {};
  rows.forEach(function(r){
    var key = yearly ? r[0].slice(0,4) : r[0].slice(0,7);
    var b = byKey[key];
    if(!b){ b = {key:key, vals:{}}; byKey[key]=b; buckets.push(b); }
    state.areas.forEach(function(i){ b.vals[i] = (b.vals[i]||0) + r[1+i]; });
  });
  var maxV = 0;
  buckets.forEach(function(b){ state.areas.forEach(function(i){
    if(b.vals[i] > maxV) maxV = b.vals[i]; }); });
  // nice ceiling: 4分割の目盛りが整数で等間隔になる上限を選ぶ
  var ceil = 4;
  for(var scale = 1; ceil < maxV; scale *= 10){
    var cand = [4,8,12,16,20,24,32,40,48,60,80,100,120,160,200,240,320,400,480,600,800]
      .map(function(n){ return n * scale; })
      .filter(function(n){ return n >= maxV; });
    if(cand.length) ceil = cand[0];
  }

  // draw at the container's real width so axis text stays legible on phones
  var W = Math.max(300, Math.min(960, chartEl.clientWidth || 960));
  lastChartW = W;
  var H = W < 560 ? 300 : 340, padL = 46, padR = 10, padT = 14, padB = 44;
  var plotW = W - padL - padR, plotH = H - padT - padB;
  var groupW = plotW / buckets.length;
  var n = state.areas.length;
  // too many series for grouped bars: one panel per area, shared scale
  if(n > 1 && (groupW*0.78)/n < 6.5){
    renderMultiples(buckets, ceil, yearly, chartEl, readout);
    return;
  }
  var barW = Math.max(1.5, Math.min(26, (groupW*0.78)/n));
  var groupInner = barW * n;
  var labelEvery = Math.max(1, Math.ceil(buckets.length / Math.max(4, Math.floor(W/64))));

  var s = '<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="'+(yearly?"年別":"月別")+'の0.01円コマ数グラフ">';
  // gridlines
  for(var g=0; g<=4; g++){
    var val = ceil * g / 4;
    var y = padT + plotH - plotH * g / 4;
    s += '<line x1="'+padL+'" y1="'+y+'" x2="'+(W-padR)+'" y2="'+y+'" stroke="var(--line)" stroke-width="1"/>';
    s += '<text x="'+(padL-8)+'" y="'+(y+4)+'" text-anchor="end" font-size="12" fill="var(--sub)">'+num(Math.round(val))+'</text>';
  }
  buckets.forEach(function(b, bi){
    var gx = padL + groupW*bi + (groupW-groupInner)/2;
    state.areas.forEach(function(i, ai){
      var v = b.vals[i] || 0;
      var h = plotH * v / ceil;
      var x = gx + barW*ai, y = padT + plotH - h;
      var label = bucketLabel(b.key, yearly);
      s += '<rect class="bar-rect" data-bucket="'+bi+'" x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+
        '" width="'+Math.max(1,barW-1).toFixed(1)+'" height="'+Math.max(0,h).toFixed(1)+
        '" rx="1.5" fill="'+COLORS[i]+'"><title>'+label+" "+esc(dispName(i))+"："+num(v)+"コマ</title></rect>";
    });
    if(bi % labelEvery === 0){
      var cx = padL + groupW*bi + groupW/2;
      s += '<text x="'+cx.toFixed(1)+'" y="'+(H-padB+20)+'" text-anchor="middle" font-size="11.5" fill="var(--sub)">'+
        bucketShort(b.key, yearly)+'</text>';
    }
  });
  s += "</svg>";
  chartEl.innerHTML = s;

  attachReadout(chartEl, readout, buckets, yearly);
}

var lastChartW = 0;
function attachReadout(chartEl, readout, buckets, yearly){
  function showReadout(bi){
    var b = buckets[bi];
    readout.innerHTML = '<span class="ro-item"><strong>' + bucketLabel(b.key, yearly) + "</strong></span>" +
      state.areas.map(function(i){
        return '<span class="ro-item">' + esc(dispName(i)) + " " + num(b.vals[i]||0) + "コマ</span>";
      }).join("");
  }
  showReadout(buckets.length - 1);
  Array.prototype.forEach.call(chartEl.querySelectorAll(".bar-rect"), function(rect){
    var bi = +rect.dataset.bucket;
    rect.addEventListener("pointerenter", function(){ showReadout(bi); });
    rect.addEventListener("click", function(){ showReadout(bi); });
  });
}

// one small panel per area (common y-scale) when grouped bars would be too thin
function renderMultiples(buckets, ceil, yearly, chartEl, readout){
  var cols = (chartEl.clientWidth || 960) >= 760 ? 2 : 1;
  var panelW = Math.max(280, Math.floor(((chartEl.clientWidth || 960) - (cols-1)*20) / cols));
  var H = 168, padL = 40, padR = 6, padT = 8, padB = 30;
  var plotW = panelW - padL - padR, plotH = H - padT - padB;
  var slotW = plotW / buckets.length;
  var barW = Math.max(1, Math.min(30, slotW*0.72));
  var labelEvery = Math.max(1, Math.ceil(buckets.length / Math.max(4, Math.floor(panelW/64))));
  var html = '<div class="multiples">' + state.areas.map(function(i){
    var total = 0;
    buckets.forEach(function(b){ total += b.vals[i] || 0; });
    var s = '<div class="multiple"><div class="multiple-head">' +
      '<span class="m-name"><span class="dot" style="background:'+COLORS[i]+'"></span>'+esc(dispName(i))+'</span>' +
      '<span class="m-total">計 ' + num(total) + 'コマ</span></div>';
    s += '<svg viewBox="0 0 '+panelW+' '+H+'" role="img" aria-label="'+esc(dispName(i))+'の'+(yearly?"年別":"月別")+'0.01円コマ数">';
    [0, 0.5, 1].forEach(function(f){
      var y = padT + plotH - plotH*f;
      s += '<line x1="'+padL+'" y1="'+y+'" x2="'+(panelW-padR)+'" y2="'+y+'" stroke="var(--line)" stroke-width="1"/>';
      s += '<text x="'+(padL-6)+'" y="'+(y+4)+'" text-anchor="end" font-size="11" fill="var(--sub)">'+num(Math.round(ceil*f))+'</text>';
    });
    buckets.forEach(function(b, bi){
      var v = b.vals[i] || 0;
      var h = plotH * v / ceil;
      var x = padL + slotW*bi + (slotW-barW)/2, y = padT + plotH - h;
      s += '<rect class="bar-rect" data-bucket="'+bi+'" x="'+x.toFixed(1)+'" y="'+y.toFixed(1)+
        '" width="'+barW.toFixed(1)+'" height="'+Math.max(0,h).toFixed(1)+
        '" rx="1.5" fill="'+COLORS[i]+'"><title>'+bucketLabel(b.key, yearly)+" "+esc(dispName(i))+"："+num(v)+"コマ</title></rect>";
      if(bi % labelEvery === 0){
        s += '<text x="'+(padL + slotW*bi + slotW/2).toFixed(1)+'" y="'+(H-padB+18)+
          '" text-anchor="middle" font-size="11" fill="var(--sub)">'+bucketShort(b.key, yearly)+'</text>';
      }
    });
    return s + "</svg></div>";
  }).join("") + "</div>";
  chartEl.innerHTML = html;
  attachReadout(chartEl, readout, buckets, yearly);
}
function bucketLabel(key, yearly){
  if(yearly) return key + "年";
  var p = key.split("-"); return p[0] + "年" + (+p[1]) + "月";
}
function bucketShort(key, yearly){
  if(yearly) return key;
  var p = key.split("-");
  return (+p[1] === 1) ? p[0] + "/1" : (+p[1]) + "月";
}

(function(){
  var gen = DATA.generated_at; // 2026-12-16T19:28:35+09:00
  var genStr = gen.slice(0,10).replace(/-/g,"/") + " " + gen.slice(11,16);
  document.getElementById("data-range").textContent =
    "データ範囲は受渡日" + jpDate(FIRST) + "〜" + jpDate(LAST) +
    "（生成時点の翌日受渡分を含む）。データ生成：" + genStr + "。";
})();

var resizeTimer = null;
window.addEventListener("resize", function(){
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(function(){
    var w = document.getElementById("chart").clientWidth || 0;
    if(Math.abs(w - lastChartW) > 40) render();
  }, 200);
});

render();
