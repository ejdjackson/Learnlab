/* Learn Lab side menu. Wide screens: "Hide menu" shrinks it to icons (remembered in a cookie, not
 * localStorage, so it isn't synced as progress). Narrow screens: the round button opens it over the page. */
(function () {
  var root = document.documentElement, nav = document.getElementById('ll-nav');
  if (!nav) return;
  var toggle = nav.querySelector('.ll-nav-toggle'), openBtn = document.querySelector('.ll-nav-open'),
      backdrop = document.querySelector('.ll-nav-backdrop');
  function label() {
    var min = root.classList.contains('ll-nav-min');
    toggle.setAttribute('aria-expanded', min ? 'false' : 'true');
    toggle.title = min ? 'Show menu' : 'Hide menu';
    toggle.querySelector('.ll-nav-txt').textContent = min ? 'Show menu' : 'Hide menu';
  }
  toggle.addEventListener('click', function () {
    var min = root.classList.toggle('ll-nav-min');
    document.cookie = 'll_nav=' + (min ? 'min' : 'full') + ';path=/;max-age=31536000;samesite=lax';
    label();
  });
  function show(on) {
    root.classList.toggle('ll-nav-show', on);
    openBtn.setAttribute('aria-expanded', on ? 'true' : 'false');
    backdrop.hidden = !on;
    if (on) { var a = nav.querySelector('[aria-current]') || nav.querySelector('a'); if (a) a.focus(); }
    else openBtn.focus();
  }
  openBtn.addEventListener('click', function () { show(true); });
  backdrop.addEventListener('click', function () { show(false); });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && root.classList.contains('ll-nav-show')) show(false);
  });
  nav.addEventListener('click', function (e) {   // jumping within the page: close the slide-in menu
    if (root.classList.contains('ll-nav-show') && e.target.closest('a[href^="#"]')) show(false);
  });
  // ---- collapsible hierarchy: remember which branches were opened in this tab
  var OPEN_KEY = 'll-nav-open';   // sessionStorage, so it is never synced as progress
  function saved() { try { return JSON.parse(sessionStorage.getItem(OPEN_KEY) || '{}'); } catch (e) { return {}; } }
  var state = saved();
  Array.prototype.forEach.call(nav.querySelectorAll('details.ll-tree[data-key]'), function (d) {
    var k = d.getAttribute('data-key');
    if (k !== 'lab' && k in state && !d.querySelector('[aria-current]')) d.open = state[k];
    d.addEventListener('toggle', function () {
      var s = saved(); s[k] = d.open;
      try { sessionStorage.setItem(OPEN_KEY, JSON.stringify(s)); } catch (e) {}
    });
  });
  // icons-only menu: a subject icon opens the full menu at that subject
  nav.addEventListener('click', function (e) {
    var sum = e.target.closest('.ll-subj > summary');
    if (!sum || !root.classList.contains('ll-nav-min') || window.innerWidth < 1024) return;
    e.preventDefault();
    toggle.click();
    sum.parentNode.open = true;
  });
  // keep the current page in view inside the menu
  var here = nav.querySelector('.ll-leaf[aria-current]');
  if (here) {
    var r = here.getBoundingClientRect(), n = nav.getBoundingClientRect();
    if (r.bottom > n.bottom - 80) nav.scrollTop += r.top - n.top - n.height / 3;
  }
  // inside a Lab: highlight the section being read
  var secLinks = nav.querySelectorAll('.ll-sec');
  if (secLinks.length && 'IntersectionObserver' in window) {
    var byId = {}, targets = [];
    Array.prototype.forEach.call(secLinks, function (a) {
      var t = document.getElementById(a.getAttribute('data-sec'));
      if (t) { byId[t.id] = a; targets.push(t); }
    });
    var visible = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { visible[en.target.id] = en.isIntersecting; });
      var first = null;
      for (var i = 0; i < targets.length; i++) if (visible[targets[i].id]) { first = targets[i].id; break; }
      if (!first) return;
      Array.prototype.forEach.call(secLinks, function (a) { a.classList.toggle('ll-on', a === byId[first]); });
    }, { rootMargin: '-15% 0px -60% 0px' });
    targets.forEach(function (t) { io.observe(t); });
  }
  label();
})();
