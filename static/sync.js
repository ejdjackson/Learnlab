/* Learn Lab progress sync. Injected into every page before the page's own scripts.
 * 1. Puts the signed-in learner's saved progress into localStorage, so the Lab's own
 *    engine (and the guide's progress donuts) read it as if it had always been there.
 * 2. Watches localStorage writes and sends them to the server (debounced).
 * 3. Remembers quick-check answers (which the Labs don't store themselves) and replays them.
 * 4. Allows the bottom-left bar to be dismissed (invisible) while popping back up for important alerts.
 */
(function () {
  var LL = window.__LL || {}, ls = window.localStorage, proto = Storage.prototype;
  var rawSet = proto.setItem, rawRemove = proto.removeItem, rawClear = proto.clear;
  var USER_KEY = 'll-user';
  var HIDE_KEY = 'll-bar-hidden';
  var skip = function (k) { return !k || k === USER_KEY || /-test$/.test(k); };

  // ---- 0. dismissible floating bar
  function isDismissed() { try { return sessionStorage.getItem(HIDE_KEY) === '1'; } catch (e) { return false; } }
  function setDismissed(v) { try { if (v) sessionStorage.setItem(HIDE_KEY, '1'); else sessionStorage.removeItem(HIDE_KEY); } catch (e) {} }
  var hideTimer = null, alertActive = false;
  function getBar() { return document.getElementById('ll-bar'); }
  function applyBarVisibility() {
    var bar = getBar(); if (!bar) return;
    if (isDismissed() && !alertActive) bar.classList.add('ll-hidden');
    else bar.classList.remove('ll-hidden');
  }
  function wireBar() {
    var bar = getBar(); if (!bar) return;
    var btn = document.getElementById('ll-close');
    if (btn && !btn.dataset.wired) {
      btn.dataset.wired = '1';
      btn.addEventListener('click', function () {
        clearTimeout(hideTimer); alertActive = false;
        setDismissed(true);
        bar.classList.remove('ll-alert');
        bar.classList.add('ll-hidden');
      });
    }
    var logoutForm = bar.querySelector('.ll-logout-form');
    if (logoutForm && !logoutForm.dataset.wired) {
      logoutForm.dataset.wired = '1';
      logoutForm.addEventListener('submit', function () { setDismissed(false); });
    }
    applyBarVisibility();
  }

  // ---- 1. hydrate
  try {
    if (ls.getItem(USER_KEY) !== String(LL.user)) { rawClear.call(ls); rawSet.call(ls, USER_KEY, String(LL.user)); }
    var server = LL.progress || {}, toPush = {};
    for (var i = 0; i < ls.length; i++) {       // anything saved here but never reached the server
      var k = ls.key(i);
      if (!skip(k) && !(k in server)) toPush[k] = ls.getItem(k);
    }
    Object.keys(server).forEach(function (k) { rawSet.call(ls, k, server[k]); });
  } catch (e) { toPush = {}; }

  // ---- 2. sync writes
  var pending = { set: toPush, del: {} }, timer = null, status = null;
  function show(txt, bad, important) {
    status = status || document.getElementById('ll-status');
    var bar = getBar();
    if (status) { status.innerHTML = txt; status.className = bad ? 'll-bad' : ''; }
    if (!bar) return;
    clearTimeout(hideTimer);
    if (bad || important) {
      alertActive = true;
      bar.classList.remove('ll-hidden');
      bar.classList.add('ll-alert');
      if (!bad && isDismissed()) {
        hideTimer = setTimeout(function () { alertActive = false; bar.classList.remove('ll-alert'); applyBarVisibility(); }, 3500);
      }
    } else if (alertActive) {
      // Recovered from an alert: briefly confirm save, then tuck away again if dismissed
      bar.classList.remove('ll-alert');
      if (isDismissed()) {
        hideTimer = setTimeout(function () { alertActive = false; applyBarVisibility(); }, 2500);
      } else {
        alertActive = false;
      }
    }
  }
  window.addEventListener('ll-notify', function (e) {
    var d = (e && e.detail) || {};
    if (d.text) show(d.text, !!d.bad, d.important !== false);
  });
  window.addEventListener('offline', function () {
    show('⚠️ You are offline — progress will save when back online.', true, true);
  });
  window.addEventListener('online', function () {
    if (alertActive) { show('✓ Back online — syncing progress…', false, true); flush(false); }
  });

  function flush(keepalive) {
    clearTimeout(timer); timer = null;
    var body = { set: pending.set, del: Object.keys(pending.del) };
    if (!Object.keys(body.set).length && !body.del.length) return;
    pending = { set: {}, del: {} };
    fetch('/api/progress', {
      method: 'POST', credentials: 'same-origin', keepalive: !!keepalive,
      headers: { 'Content-Type': 'application/json', 'X-LearnLab': '1' }, body: JSON.stringify(body)
    }).then(function (r) {
      if (r.status === 401) { show('Signed out. <a href="/login">Sign in again</a> to keep saving.', true, true); return; }
      if (!r.ok) throw new Error(r.status);
      show('✓ Progress saved ' + new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));
    }).catch(function () {   // put it back and try later
      Object.keys(body.set).forEach(function (k) { if (!(k in pending.set)) pending.set[k] = body.set[k]; });
      body.del.forEach(function (k) { pending.del[k] = 1; });
      show('⚠️ Could not reach the server. Retrying…', true, true);
      if (!timer) timer = setTimeout(flush, 8000);
    });
  }
  function queue() { if (!timer) timer = setTimeout(flush, 800); }
  proto.setItem = function (k, v) {
    rawSet.call(this, k, v);
    if (this === ls && !skip(k)) { pending.set[k] = String(v); delete pending.del[k]; queue(); }
  };
  proto.removeItem = function (k) {
    rawRemove.call(this, k);
    if (this === ls && !skip(k)) { pending.del[k] = 1; delete pending.set[k]; queue(); }
  };
  window.addEventListener('pagehide', function () { flush(true); });
  document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') flush(true); });
  if (Object.keys(toPush).length) queue();

  // ---- 3. quick checks (quiz rows: .scen-item with .seg buttons; correct row gets data-done=1)
  var QKEY = 'll-quiz:' + (LL.page || location.pathname);
  function quizState() { try { return JSON.parse(ls.getItem(QKEY) || '{}'); } catch (e) { return {}; } }
  function rows() { return Array.prototype.slice.call(document.querySelectorAll('.scen-item')); }
  var replaying = false;
  document.addEventListener('click', function (e) {          // bubbling: runs after the quiz's own handler
    if (replaying) return;
    var b = e.target.closest && e.target.closest('.scen-item .seg button');
    if (!b) return;
    var row = b.closest('.scen-item');
    if (row.dataset.done === '1' && b.classList.contains('good')) {
      var s = quizState(), i = rows().indexOf(row), k = Array.prototype.indexOf.call(b.parentNode.children, b);
      if (i >= 0 && s[i] !== k) { s[i] = k; ls.setItem(QKEY, JSON.stringify(s)); }
    }
  });
  document.addEventListener('click', function (e) {          // capture: before Reset re-renders the rows
    var r = e.target.closest && e.target.closest('[data-reset]');
    if (!r) return;
    var box = r.closest('.row') && r.closest('.row').parentElement;
    if (!box) return;
    var all = rows(), s = quizState(), changed = false;
    Array.prototype.forEach.call(box.querySelectorAll('.scen-item'), function (row) {
      var i = all.indexOf(row); if (i in s) { delete s[i]; changed = true; }
    });
    if (changed) ls.setItem(QKEY, JSON.stringify(s));
  }, true);

  // ---- 4. Maths "Check yourself" typed answers (.pq inputs, #qzmark / #qzclr)
  var PKEY = 'll-pq:' + (LL.page || location.pathname);
  function pqState() { try { return JSON.parse(ls.getItem(PKEY) || '{}'); } catch (e) { return {}; } }
  var pqTimer = null;
  function savePq(marked) {
    var s = pqState(), v = {};
    Array.prototype.forEach.call(document.querySelectorAll('.pq input[id]'), function (i) { if (i.value) v[i.id] = i.value; });
    s.v = v; if (marked !== undefined) s.marked = marked;
    ls.setItem(PKEY, JSON.stringify(s));
  }
  document.addEventListener('input', function (e) {
    if (replaying || !e.target.matches || !e.target.matches('.pq input[id]')) return;
    clearTimeout(pqTimer); pqTimer = setTimeout(function () { savePq(); }, 400);
  });
  document.addEventListener('click', function (e) {
    if (replaying || !e.target.closest) return;
    if (e.target.closest('#qzmark')) savePq(1);
    else if (e.target.closest('#qzclr')) setTimeout(function () { savePq(0); }, 0);
  });

  function replay() {
    wireBar();
    var s = quizState(), all = rows();
    replaying = true;
    try {
      Object.keys(s).forEach(function (i) {
        var row = all[+i], b = row && row.querySelectorAll('.seg button')[s[i]];
        if (b && row.dataset.done !== '1') b.click();
      });
      var p = pqState();
      if (p.v) Object.keys(p.v).forEach(function (id) {
        var inp = document.getElementById(id);
        if (inp && !inp.value) { inp.value = p.v[id]; inp.dispatchEvent(new Event('input', { bubbles: true })); }
      });
      var mk = document.getElementById('qzmark');
      if (p.marked && mk) mk.click();
    } finally { replaying = false; }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { wireBar(); setTimeout(replay, 0); });
  else { wireBar(); setTimeout(replay, 0); }
})();
