/* 아이랑캠프 (Kids Camp) — 공용 스크립트 (외부 라이브러리 없음) */
(function () {
  'use strict';
  var root = document.body.getAttribute('data-root') || './';
  var FAV_KEY = 'kids-camp-favs-v1';

  function $(sel, el) { return (el || document).querySelector(sel); }
  function $all(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  /* ---------- 즐겨찾기 (localStorage) ---------- */
  function loadFavs() {
    try {
      var raw = window.localStorage.getItem(FAV_KEY);
      var obj = raw ? JSON.parse(raw) : {};
      return (obj && typeof obj === 'object') ? obj : {};
    } catch (e) { return {}; }
  }
  function saveFavs(favs) {
    try { window.localStorage.setItem(FAV_KEY, JSON.stringify(favs)); } catch (e) { /* 저장 불가 환경 무시 */ }
  }
  function isFav(slug) { return Object.prototype.hasOwnProperty.call(loadFavs(), slug); }
  function setFav(slug, name, url, on) {
    var favs = loadFavs();
    if (on) { favs[slug] = { n: name, u: url }; } else { delete favs[slug]; }
    saveFavs(favs);
    return favs;
  }
  function syncFavButtons() {
    $all('[data-fav]').forEach(function (b) {
      var on = isFav(b.getAttribute('data-fav'));
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
      b.innerHTML = on ? '★ 즐겨찾기됨' : '☆ 즐겨찾기';
    });
  }
  function renderHomeFavs() {
    var box = $('#fav-list');
    if (!box) return;
    var favs = loadFavs();
    var keys = Object.keys(favs);
    var cnt = $('#fav-count');
    if (cnt) cnt.textContent = keys.length ? (keys.length + '곳') : '';
    if (!keys.length) {
      box.innerHTML = '<p class="fav-empty">아직 즐겨찾기한 캠핑장이 없습니다. 캠핑장 카드나 상세 페이지의 <strong>☆ 즐겨찾기</strong> 버튼을 누르면 여기에 저장됩니다. (브라우저에만 저장되며 서버로 전송되지 않습니다)</p>';
      return;
    }
    keys.sort(function (a, b) { return (favs[a].n || '').localeCompare(favs[b].n || '', 'ko'); });
    box.innerHTML = '<ul class="link-list">' + keys.map(function (k) {
      var f = favs[k] || {};
      var u = root + 'camp/' + encodeURIComponent(k) + '.html';
      return '<li><a href="' + esc(u) + '">' + esc(f.n || k) + '</a></li>';
    }).join('') + '</ul>';
  }
  document.addEventListener('click', function (e) {
    var b = e.target && e.target.closest ? e.target.closest('[data-fav]') : null;
    if (!b) return;
    e.preventDefault();
    var slug = b.getAttribute('data-fav');
    var name = b.getAttribute('data-name') || slug;
    var url = b.getAttribute('data-url') || '';
    setFav(slug, name, url, !isFav(slug));
    syncFavButtons();
    renderHomeFavs();
  });
  syncFavButtons();
  renderHomeFavs();

  /* ---------- 헤더 검색 → 홈 검색으로 이동 ---------- */
  $all('form[data-search-form]').forEach(function (f) {
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var q = (f.querySelector('input[name="q"]').value || '').trim();
      window.location.href = root + 'index.html' + (q ? ('?q=' + encodeURIComponent(q)) : '');
    });
  });

  /* ---------- 홈 검색 (data/search-index.json 지연 로드) ---------- */
  var homeInput = $('#home-search');
  if (homeInput) {
    var homeList = $('#home-results');
    var homeStatus = $('#home-search-status');
    var indexData = null;
    var idxLoading = false;
    var idxPending = null;

    var loadIndex = function (cb) {
      if (indexData) { cb(); return; }
      idxPending = cb;
      if (idxLoading) return;
      idxLoading = true;
      if (homeStatus) homeStatus.textContent = '검색 색인을 불러오는 중…';
      fetch(root + 'data/search-index.json')
        .then(function (r) { return r.json(); })
        .then(function (j) { indexData = j.items || []; idxLoading = false; if (idxPending) idxPending(); })
        .catch(function () { idxLoading = false; if (homeStatus) homeStatus.textContent = '검색 색인을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.'; });
    };

    var runSearch = function () {
      if (!indexData) { loadIndex(runSearch); return; }
      var raw = (homeInput.value || '').trim();
      if (!raw) { homeList.innerHTML = ''; if (homeStatus) homeStatus.textContent = ''; return; }
      var tokens = raw.toLowerCase().split(/\s+/).filter(Boolean);
      var out = [];
      for (var i = 0; i < indexData.length && out.length < 40; i++) {
        var it = indexData[i]; /* [name, region, slug, types, addr, facilities] */
        var hay = (it[0] + ' ' + it[1] + ' ' + it[3] + ' ' + it[4] + ' ' + (it[5] || '')).toLowerCase();
        var ok = true;
        for (var t = 0; t < tokens.length; t++) { if (hay.indexOf(tokens[t]) === -1) { ok = false; break; } }
        if (ok) out.push(it);
      }
      if (homeStatus) homeStatus.textContent = out.length
        ? ('검색 결과 ' + out.length + '곳' + (out.length >= 40 ? ' 이상 (상위 40곳 표시)' : ''))
        : '검색 결과가 없습니다. 캠핑장 이름이나 지역명(예: 가평, 태안, 글램핑), 시설명(물놀이장, 놀이터)으로 검색해 보세요.';
      homeList.innerHTML = out.map(function (it) {
        return '<li><a href="' + root + 'camp/' + encodeURIComponent(it[2]) + '.html">' + esc(it[0]) + '</a>' +
          ' <span class="badge badge-type">' + esc(it[3] || '유형 미기재') + '</span>' +
          '<span class="s-meta">' + esc(it[1]) + ' · ' + esc(it[4] || '주소 미등재') + '</span></li>';
      }).join('');
    };

    homeInput.addEventListener('input', runSearch);
    homeInput.addEventListener('focus', function () { loadIndex(function () {}); });
    var params = new URLSearchParams(window.location.search);
    var q0 = params.get('q');
    if (q0) { homeInput.value = q0; loadIndex(runSearch); }
  }

  /* ---------- 지역(시군구) 목록 필터 ---------- */
  var listEl = $('#camp-list');
  if (listEl) {
    var cards = $all('.camp-card', listEl);
    var fq = $('#filter-q');
    var ftype = $('#filter-type');
    var fpet = $('#filter-pet');
    var faround = $('#filter-around');
    var fstat = $('#filter-status');
    var freset = $('#filter-reset');
    var emptyEl = $('#filter-empty');
    var facBoxes = $all('input[name="fac"]');

    var applyFilter = function () {
      var q = (fq && fq.value || '').trim().toLowerCase();
      var qtokens = q ? q.split(/\s+/).filter(Boolean) : [];
      var type = ftype ? ftype.value : '';
      var pet = fpet ? fpet.value : '';
      var around = faround ? faround.value : '';
      var reqFacs = facBoxes.filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
      var shown = 0;
      cards.forEach(function (c) {
        var ok = true;
        if (type === 'none') { ok = c.getAttribute('data-t') === 'none'; }
        else if (type && (' ' + c.getAttribute('data-t') + ' ').indexOf(' ' + type + ' ') === -1) ok = false;
        if (ok && pet) {
          var pv = c.getAttribute('data-pet') || '';
          if (pet === 'ok') { if (pv !== '가능' && pv !== '가능(소형견)') ok = false; }
          else if (pv !== pet) ok = false;
        }
        if (ok && around) { if ((c.getAttribute('data-ar') || '').split('|').indexOf(around) === -1) ok = false; }
        if (ok && reqFacs.length) {
          var cf = (c.getAttribute('data-f') || '').split('|');
          for (var i = 0; i < reqFacs.length; i++) { if (cf.indexOf(reqFacs[i]) === -1) { ok = false; break; } }
        }
        if (ok && qtokens.length) {
          var hay = c.getAttribute('data-q') || '';
          for (var j = 0; j < qtokens.length; j++) { if (hay.indexOf(qtokens[j]) === -1) { ok = false; break; } }
        }
        if (ok) { c.removeAttribute('hidden'); shown++; } else { c.setAttribute('hidden', ''); }
      });
      if (fstat) {
        fstat.textContent = (q || type || pet || around || reqFacs.length)
          ? ('전체 ' + cards.length.toLocaleString('ko-KR') + '곳 중 ' + shown.toLocaleString('ko-KR') + '곳 표시')
          : ('전체 ' + cards.length.toLocaleString('ko-KR') + '곳');
      }
      if (emptyEl) { if (shown) { emptyEl.setAttribute('hidden', ''); } else { emptyEl.removeAttribute('hidden'); } }
    };
    if (fq) fq.addEventListener('input', applyFilter);
    if (ftype) ftype.addEventListener('change', applyFilter);
    if (fpet) fpet.addEventListener('change', applyFilter);
    if (faround) faround.addEventListener('change', applyFilter);
    facBoxes.forEach(function (b) { b.addEventListener('change', applyFilter); });
    if (freset) {
      freset.addEventListener('click', function () {
        if (fq) fq.value = '';
        if (ftype) ftype.value = '';
        if (fpet) fpet.value = '';
        if (faround) faround.value = '';
        facBoxes.forEach(function (b) { b.checked = false; });
        applyFilter();
      });
    }
    applyFilter();
  }
})();
