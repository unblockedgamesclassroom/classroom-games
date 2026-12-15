// Touch controls for the orange car (Player 1).
// The game listens on document.onkeydown / document.onkeyup with keyCode,
// so a touch-and-hold on a button feeds the same handler a synthetic
// key event object. Works with real keys too: W=87, A=65, S=83, D=68.
(function () {
  function keyDown(code) {
    if (typeof document.onkeydown === 'function') {
      document.onkeydown({ keyCode: code });
    }
  }
  function keyUp(code) {
    if (typeof document.onkeyup === 'function') {
      document.onkeyup({ keyCode: code });
    }
  }
  function bind(btn) {
    var code = parseInt(btn.getAttribute('data-key'), 10);
    var start = function (e) {
      e.preventDefault();
      keyDown(code);
      btn.classList.add('active');
    };
    var end = function (e) {
      e.preventDefault();
      keyUp(code);
      btn.classList.remove('active');
    };
    btn.addEventListener('touchstart', start, { passive: false });
    btn.addEventListener('touchend', end, { passive: false });
    btn.addEventListener('touchcancel', end, { passive: false });
    btn.addEventListener('mousedown', start);
    btn.addEventListener('mouseup', end);
    btn.addEventListener('mouseleave', end);
  }
  var buttons = document.querySelectorAll('.touch-btn');
  for (var i = 0; i < buttons.length; i++) bind(buttons[i]);
})();
