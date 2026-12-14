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
  label();
})();
