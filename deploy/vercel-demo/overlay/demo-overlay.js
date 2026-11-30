/* Review-deployment overlay. Injected into the built frontend by build_package.py; the product source is untouched.
 *  - Login page: one-click sign-in chips for the fictional demo users.
 *  - Every page: a small "Demo data" pill linking to the vision / built-so-far / roadmap pages.
 * The demo password below is for a database that holds only invented data. */
(function () {
  var PASSWORD = '__DEMO_PASSWORD__';
  var USERS = [
    ['anita', 'Anita Rao', 'QA Head'],
    ['meera', 'Meera Shah', 'QA Manager'],
    ['priya', 'Priya Nair', 'QA Executive'],
    ['rohan', 'Rohan Mehta', 'QC'],
    ['vikram', 'Vikram Desai', 'Production'],
    ['sneha', 'Sneha Iyer', 'Regulatory Affairs'],
    ['kiran', 'Kiran Patel', 'Warehouse'],
    ['rajesh', 'Rajesh Kapoor', 'Admin / Plant Head'],
    ['viewer', 'Guest Reviewer', 'Viewer (read-only)'],
  ];

  var css = document.createElement('style');
  css.textContent =
    '#dm-card{position:fixed;right:20px;bottom:20px;z-index:2147483000;width:340px;max-width:calc(100vw - 40px);' +
    'background:#141617;color:#ECE9E1;border:1px solid #33383B;border-radius:6px;box-shadow:0 12px 40px rgba(0,0,0,.45);' +
    'font:13px/1.4 "Inter Tight",system-ui,sans-serif}' +
    '#dm-card h4{margin:0;padding:10px 14px;border-bottom:1px solid #26292B;font:500 11px "JetBrains Mono",monospace;' +
    'letter-spacing:.12em;text-transform:uppercase;color:#7FF0C8;display:flex;justify-content:space-between}' +
    '#dm-card .dm-body{padding:10px 14px 12px}' +
    '#dm-card .dm-note{color:#9EA5A9;font-size:12px;margin:0 0 8px}' +
    '#dm-grid{display:grid;grid-template-columns:1fr 1fr;gap:6px}' +
    '#dm-grid button{all:unset;cursor:pointer;box-sizing:border-box;padding:6px 8px;border:1px solid #33383B;border-radius:4px;' +
    'background:#1C1F21;display:block}' +
    '#dm-grid button:hover{border-color:#12B886;background:#24282A}' +
    '#dm-grid b{display:block;font-weight:600;font-size:12.5px}' +
    '#dm-grid span{display:block;color:#9EA5A9;font-size:11px}' +
    '#dm-card a{color:#7FF0C8;text-decoration:none}#dm-card a:hover{text-decoration:underline}' +
    '#dm-pill{position:fixed;right:14px;bottom:12px;z-index:2147483000;background:#141617;color:#ECE9E1;border:1px solid #33383B;' +
    'border-radius:999px;padding:5px 12px;font:500 11px "JetBrains Mono",monospace;letter-spacing:.06em;opacity:.92;' +
    'display:flex;gap:10px;align-items:center}' +
    '#dm-pill i{width:7px;height:7px;border-radius:50%;background:#E0A93B;display:inline-block}' +
    '#dm-pill a{color:#7FF0C8;text-decoration:none}#dm-pill a:hover{text-decoration:underline}' +
    'html[data-theme="light"] #dm-card,html[data-theme="light"] #dm-pill{background:#FCF9F1;color:#2A2822;border-color:#D9CFB5}' +
    'html[data-theme="light"] #dm-grid button{background:#F5EFE0;border-color:#D9CFB5}' +
    'html[data-theme="light"] #dm-card a,html[data-theme="light"] #dm-pill a,html[data-theme="light"] #dm-card h4{color:#0B7A59}';
  document.head.appendChild(css);

  function setNative(input, value) {
    var setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
    setter.call(input, value);
    input.dispatchEvent(new Event('input', { bubbles: true }));
  }

  function signIn(username) {
    var u = document.querySelector('input[autocomplete="username"]');
    var p = document.querySelector('input[autocomplete="current-password"]');
    if (!u || !p) return;
    setNative(u, username);
    setNative(p, PASSWORD);
    setTimeout(function () {
      var btn = document.querySelector('button[type="submit"]');
      if (btn && !btn.disabled) btn.click();
    }, 250);
  }

  function loginCard() {
    var c = document.createElement('div');
    c.id = 'dm-card';
    c.innerHTML =
      '<h4 id="dm-head" style="cursor:pointer"><span>Demo sign-in</span><span id="dm-chev">fictional data</span></h4><div class="dm-body" id="dm-bodywrap">' +
      '<p class="dm-note">Pick a person. Each sees what their role allows. All records are invented for a fictional plant.</p>' +
      '<div id="dm-grid"></div>' +
      '<p class="dm-note" style="margin:10px 0 0"><a href="/vision/">Vision, what is built, and the six-week roadmap &rarr;</a></p></div>';
    var wrap = c.querySelector('#dm-bodywrap');
    var open = window.innerHeight >= 780;          // small windows: start collapsed so the form stays clear
    function paint() {
      wrap.style.display = open ? 'block' : 'none';
      c.querySelector('#dm-chev').textContent = open ? 'fictional data' : 'pick a person ▴';
    }
    c.querySelector('#dm-head').addEventListener('click', function () { open = !open; paint(); });
    paint();
    var grid = c.querySelector('#dm-grid');
    USERS.forEach(function (u) {
      var b = document.createElement('button');
      b.type = 'button';
      b.innerHTML = '<b>' + u[1] + '</b><span>' + u[2] + '</span>';
      b.addEventListener('click', function () { signIn(u[0]); });
      grid.appendChild(b);
    });
    return c;
  }

  function pill() {
    var p = document.createElement('div');
    p.id = 'dm-pill';
    p.innerHTML = '<i></i><span>DEMO · INVENTED DATA</span><a href="/vision/">Vision &amp; roadmap</a>';
    return p;
  }

  function sync() {
    var onLogin = location.pathname === '/login';
    var card = document.getElementById('dm-card');
    var pl = document.getElementById('dm-pill');
    if (onLogin) {
      if (pl) pl.remove();
      if (!card) document.body.appendChild(loginCard());
    } else {
      if (card) card.remove();
      if (!pl) document.body.appendChild(pill());
    }
  }
  setInterval(sync, 400);
  document.addEventListener('DOMContentLoaded', sync);
})();
