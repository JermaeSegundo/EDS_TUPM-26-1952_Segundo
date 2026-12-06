// Small progressive-enhancement helpers. Every page still works without JavaScript.
(function () {
  // Show / hide password
  document.querySelectorAll('[data-reveal]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var input = document.getElementById(btn.getAttribute('data-reveal'));
      if (!input) return;
      var show = input.type === 'password';
      input.type = show ? 'text' : 'password';
      btn.textContent = show ? 'Hide' : 'Show';
    });
  });

  // Dismiss flash messages
  document.querySelectorAll('[data-dismiss]').forEach(function (btn) {
    btn.addEventListener('click', function () { btn.parentElement.remove(); });
  });

  // Busy overlay while the analysis pipeline runs (it takes several seconds)
  document.querySelectorAll('form[data-busy]').forEach(function (form) {
    form.addEventListener('submit', function () {
      var overlay = document.getElementById('busy-overlay');
      if (overlay) overlay.classList.add('on');
      var button = form.querySelector('button[type=submit]');
      if (button) { button.disabled = true; }
    });
  });
})();
