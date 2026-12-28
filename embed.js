/* Overround Sheet widget: paste this one line where you want the table.
   <script src="https://tomsey70.github.io/overround-sheet/embed.js" async></script> */
(function () {
  var base = (document.currentScript && document.currentScript.src || '').replace(/embed\.js.*$/, '');
  function render(data) {
    var el = document.getElementById('overround-widget') || document.body.appendChild(document.createElement('div'));
    el.id = 'overround-widget';
    var rows = (data.races || []).slice().sort(function (a, b) { return b.median_book_overround_pct - a.median_book_overround_pct; }).slice(0, 5);
    var h = '<div style="font:15px/1.45 system-ui,sans-serif;max-width:640px">' +
      '<b>Today\'s tightest and widest books</b> <span style="color:#666">(' + data.date + ', ' + (data.races || []).length + ' races)</span>' +
      '<table style="border-collapse:collapse;width:100%;margin:.4em 0">' +
      '<tr style="text-align:left"><th>Race</th><th>Runners</th><th>Median book</th><th>Best price</th></tr>';
    rows.forEach(function (r) {
      h += '<tr><td style="border-top:1px solid #ddd">' + r.meeting + ' ' + r.time + '</td>' +
        '<td style="border-top:1px solid #ddd">' + r.runners + '</td>' +
        '<td style="border-top:1px solid #ddd">' + r.median_book_overround_pct + '%</td>' +
        '<td style="border-top:1px solid #ddd">' + (r.best_overround_pct != null ? r.best_overround_pct + '%' : '&ndash;') + '</td></tr>';
    });
    h += '</table><a href="' + base + '">Full daily overround sheet</a>' +
      ' &middot; <a href="' + base + 'bookmakers.html">Bookmaker ranking</a>' +
      ' &middot; <a href="' + base + '">Free daily email</a></div>';
    el.innerHTML = h;
  }
  fetch(base + 'today.json?t=' + Date.now()).then(function (r) { return r.json(); }).then(render)
    .catch(function () {
      var el = document.getElementById('overround-widget');
      if (el) el.innerHTML = '<small>Overround Sheet: today\'s data not available yet.</small>';
    });
})();
