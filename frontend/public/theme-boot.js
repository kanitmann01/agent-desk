// Applies the desk theme before the first paint, so a page never flashes
// the default theme first. Loaded as a plain blocking script in <head>
// (the CSP allows scripts from 'self' only, never inline). After paint it
// reads the optional private overlay the server offers from outside this
// tree (see DESIGN.md); when that file is absent the default theme stands.
(function () {
  var root = document.documentElement;
  var idPattern = /^[a-z0-9][a-z0-9-]{0,39}$/i;
  var tokenPattern = /^--[a-z0-9-]+$/i;
  var valuePattern = /^[^;{}<>]+$/;
  root.setAttribute('data-theme', 'unkey');
  root.setAttribute('data-scripted', '');
  try {
    root.classList.toggle('rail-collapsed',
      window.localStorage.getItem('agentdesk.railCollapsed') === '1');
  } catch (e) {
    // Storage unavailable: the expanded rail.
  }
  function apply(overlay) {
    if (!overlay || typeof overlay.id !== 'string' || !idPattern.test(overlay.id)) return;
    var tokens = overlay.tokens;
    if (tokens && typeof tokens === 'object') {
      var rules = [];
      Object.keys(tokens).forEach(function (name) {
        var value = tokens[name];
        if (tokenPattern.test(name) && typeof value === 'string'
            && valuePattern.test(value)) {
          rules.push(name + ':' + value + ';');
        }
      });
      if (rules.length) {
        var style = document.createElement('style');
        style.setAttribute('data-theme-overlay', '');
        style.textContent = ':root[data-theme="' + overlay.id + '"]{' + rules.join('') + '}';
        document.head.appendChild(style);
      }
    }
    root.setAttribute('data-theme', overlay.id);
    var meta = document.querySelector('meta[name="theme-color"]');
    var canvas = getComputedStyle(root).getPropertyValue('--canvas').trim();
    if (meta && canvas) meta.setAttribute('content', canvas);
  }
  fetch('/static/theme-overlay.json', {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' },
  }).then(function (response) {
    return response.ok ? response.json() : null;
  }).then(apply).catch(function () {
    // No overlay (or it is unreadable): the default theme stands.
  });
})();
