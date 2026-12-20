/* AMR animated password show / hide - auto-enhances every password input */
(function () {
  var ICON = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">' +
    '<g class="pw-eye-shape">' +
      '<path class="pw-eye-outline" d="M2.3 12S6 5.7 12 5.7 21.7 12 21.7 12 18 18.3 12 18.3 2.3 12 2.3 12Z"/>' +
      '<circle class="pw-eye-pupil" cx="12" cy="12" r="3.1"/>' +
    '</g>' +
    '<path class="pw-eye-slash" d="M3.8 3.8 20.2 20.2"/>' +
  '</svg>';

  function enhance(input) {
    if (!input || input.dataset.pwEnhanced === '1') return;
    if (input.type !== 'password') return;
    if (input.closest('.pw-wrap')) return;
    if (!input.parentNode) return;

    input.dataset.pwEnhanced = '1';

    var wrap = document.createElement('div');
    wrap.className = 'pw-wrap';
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);

    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'pw-eye';
    btn.setAttribute('aria-label', 'Show password');
    btn.setAttribute('aria-pressed', 'false');
    btn.title = 'Show password';
    btn.innerHTML = ICON;
    wrap.appendChild(btn);

    function setShown(shown, animate) {
      var start = null, end = null;
      try { start = input.selectionStart; end = input.selectionEnd; } catch (e) {}

      wrap.classList.toggle('is-shown', shown);
      input.type = shown ? 'text' : 'password';
      btn.setAttribute('aria-pressed', String(shown));
      btn.setAttribute('aria-label', shown ? 'Hide password' : 'Show password');
      btn.title = shown ? 'Hide password' : 'Show password';

      try {
        input.focus({ preventScroll: true });
        if (start !== null && end !== null) input.setSelectionRange(start, end);
      } catch (e) {}

      if (!animate) return;
      wrap.classList.remove('pw-pulse');
      btn.classList.remove('pw-pop');
      void btn.offsetWidth;
      wrap.classList.add('pw-pulse');
      btn.classList.add('pw-pop');
    }

    wrap.addEventListener('animationend', function (e) {
      if (e.animationName === 'pwFieldPulse') wrap.classList.remove('pw-pulse');
    });
    btn.addEventListener('animationend', function (e) {
      if (e.animationName === 'pwRing') btn.classList.remove('pw-pop');
    });

    btn.addEventListener('click', function (e) {
      e.preventDefault();
      e.stopPropagation();
      setShown(input.type === 'password', true);
    });
  }

  function enhanceAll(root) {
    (root || document).querySelectorAll('input[type="password"]').forEach(enhance);
  }

  function init() {
    enhanceAll();
    if (!window.MutationObserver) return;
    var mo = new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        var nodes = muts[i].addedNodes;
        for (var j = 0; j < nodes.length; j++) {
          var n = nodes[j];
          if (!n || n.nodeType !== 1) continue;
          if (n.matches && n.matches('input[type="password"]')) enhance(n);
          if (n.querySelectorAll) n.querySelectorAll('input[type="password"]').forEach(enhance);
        }
      }
    });
    mo.observe(document.documentElement, { childList: true, subtree: true });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }

  window.AMRPasswordToggle = { enhance: enhance, enhanceAll: enhanceAll };
})();
