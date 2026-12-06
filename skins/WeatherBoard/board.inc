## Copyright (C)2020-2026 by John A Kline (john@johnkline.com)
## Distributed under the terms of the GNU Public License (GPLv3)
## See LICENSE for your rights.
##
## board.inc -- everything the two boards share: the settings the page
## runs on, the loop-data poll, the age of the data, the failures, the
## page's expiry and the status line.  A page includes it at the top of its
## body: the #set global names below (wb_uv, wb_rad, wb_aqi, wb_feels) are
## what its markup tests to leave out a panel, and the page then defines
## the painter this calls, boardPaint(result, fresh, status) -- the one
## thing the two boards do differently.  Nothing runs before
## DOMContentLoaded, by which time the painter exists.
##
## THE STATUS LINE.  Neither board has a LIVE label; the clock is the
## status line, and the painter is handed what it should say:
##   live     the station's time, while the data is max_age seconds old or
##            younger
##   aging    the data's age ("47 S AGO") for its first minute past max_age
##   old      the age after that
##   error    what went wrong fetching: HTTP 404, BAD DATA, NO ENTRY,
##            BAD URL, NO CONNECT (a timeout or a network error, which
##            carry no code of their own)
##   expired  the page stopped polling after expiration_time hours; a tap
##            anywhere starts it again
##   waiting  no data has arrived yet
## Once the data is max_age seconds old, by ANY of those routes, every
## reading is painted as missing: fresh is false.
#errorCatcher Echo
#include "jsstr.inc"
#from weeutil.weeutil import to_bool
##
## An optional reading: auto shows it when the station's current record
## carries it at report time; anything to_bool reads forces it.  A value
## to_bool cannot read counts as auto rather than stopping the report.
#def wb_show($raw, $present)
#try
#if str($raw).strip().lower() == 'auto'
#return bool($present)
#end if
#return bool($to_bool($raw))
#except
#return bool($present)
#end try
#end def
#set global $wb_uv = $wb_show($Extras.get('show_uv', 'auto'), $current.UV.has_data)
#set global $wb_rad = $wb_show($Extras.get('show_radiation', 'auto'), $current.radiation.has_data)
## show_purple, from earlier releases, answers for show_aqi while show_aqi
## is auto.  Auto needs both the sensor's pm2_5 and the index the board
## actually shows, which an extension computes from it: pm2_5 alone would
## put up a panel that never had a number to show.
#set global $wb_aqi_raw = $Extras.get('show_aqi', 'auto')
#if str($wb_aqi_raw).strip().lower() == 'auto' and 'show_purple' in $Extras
#set global $wb_aqi_raw = $Extras.show_purple
#end if
#set global $wb_aqi = $wb_show($wb_aqi_raw, $current.pm2_5.has_data and $current.pm2_5_aqi.has_data)
#set global $wb_feels = bool($current.appTemp.has_data)
## The clock: 12 or 24 hour from clock_format, else from the language.
#set global $wb_clock = $gettext("%-I:%M:%S %p")
#set global $wb_cf = str($Extras.get('clock_format', '')).strip()
#if $wb_cf == '12'
#set global $wb_clock = "%-I:%M:%S %p"
#elif $wb_cf == '24'
#set global $wb_clock = "%H:%M:%S"
#end if
#set $wb_js = {True: 'true', False: 'false'}
<script>
  // Settings, as the report was generated.
  var WB = {
    report: $jsstr($REPORT_NAME),
    url: $jsstr($Extras.get('loop_data_file', '') or '../loopdata/loop-data.txt'),
    pwd: $jsstr($Extras.get('page_update_pwd', '') or 'foobar'),
    refreshRate: $jsstr($Extras.get('refresh_rate', '')),
    expirationTime: $jsstr($Extras.get('expiration_time', '')),
    maxAge: $jsstr($Extras.get('max_age', '')),
    clockFormat: $jsstr($wb_clock),
    show: { uv: $wb_js[$wb_uv], radiation: $wb_js[$wb_rad], aqi: $wb_js[$wb_aqi], feels: $wb_js[$wb_feels] },
    // The status words, in the report's language.  {n} is the number.
    text: {
      agoS: $jsstr($gettext("{n} S AGO")),
      agoM: $jsstr($gettext("{n} M AGO")),
      agoH: $jsstr($gettext("{n} H AGO")),
      agoD: $jsstr($gettext("{n} D AGO")),
      noConnect: $jsstr($gettext("NO CONNECT")),
      expired: $jsstr($gettext("EXPIRED TAP")),
      waiting: $jsstr($gettext("WAITING"))
    }
  };

  // A numeric setting, or its default when the setting is empty, not a
  // number, or not above zero -- a typo in weewx.conf must not stop the
  // board.
  function numExtra(raw, dflt) {
    if (typeof raw !== "string" || raw.trim() === "") {
      return dflt;
    }
    var n = Number(raw);
    return (isFinite(n) && n > 0) ? n : dflt;
  }
  // setTimeout and setInterval treat a delay past 2^31-1 ms as zero, which
  // turns a huge expiration_time into an immediate expiry.
  function clampDelay(ms) {
    return Math.min(ms, 2147483647);
  }
  var refresh_rate = numExtra(WB.refreshRate, 2);
  var expiration_time = numExtra(WB.expirationTime, 4);
  var max_age = numExtra(WB.maxAge, 10);

  var pageTimedOut = false;
  var errorCode = null;       // the failure the last poll ended in, if it failed
  var lastResult = null;      // the last good entry from loop-data.txt
  var lastGoodAge = 0;        // its age when it arrived, by the server's clock
  var lastSuccessAt = performance.now();
  var lastDateTime;           // its epoch stamp, to notice a file that stopped changing
  var lastChangeAt = performance.now();
  var cacheBuster = Date.now();
  var expiryTimer = null;
  var started = false;        // startUpdating has run: the page and its painter exist

  function getUrlParam(paramName) {
    var name = paramName.replace(/(\[|\])/g, '\\$1');
    var results = new RegExp('[\\?&]' + name + '=([^&#]*)').exec(window.location.href);
    if (results === null) {
      return '';
    }
    try {
      return decodeURIComponent(results[1]);
    } catch (e) {
      return results[1];
    }
  }
  // Cache-Control is not a CORS-safelisted request header: sent across
  // origins it draws a preflight a plain file server refuses.
  function sameOrigin(url) {
    try {
      return new URL(url, window.location.href).origin === window.location.origin;
    } catch (e) {
      return false;
    }
  }
  function isJsonObject(value) {
    return value !== null && typeof value === 'object' && !Array.isArray(value);
  }
  // Whether the entry carries a field with something in it.
  function hasValue(r, key) {
    return r.hasOwnProperty(key) && r[key] !== null && r[key] !== '';
  }
  // s, padded with spaces on the left to w characters.
  function padLeft(s, w) {
    s = String(s);
    while (s.length < w) {
      s = ' ' + s;
    }
    return s;
  }
  // The ten-minute and today's gusts, or on a station whose driver
  // reports no gusts, the highest wind speed over the same period -- which
  // is what a gust there would have been.
  function gustField(r, span) {
    var gust = span + '.windGust.max.formatted', speed = span + '.windSpeed.max.formatted';
    return hasValue(r, gust) ? gust : speed;
  }
  // A reading, as the painters take it: the field's text when the data is
  // fresh and the field holds a NUMBER, else null, which each board paints
  // as missing.  WeeWX writes N/A for a value it does not have; that is
  // missing, and must never reach a board as though it were a reading.
  function numericReading(r, key, fresh) {
    if (!fresh || !r.hasOwnProperty(key) || r[key] === null) {
      return null;
    }
    var text = String(r[key]).trim();
    return (text !== '' && isFinite(Number(text))) ? text : null;
  }
  // The barometer's trend code as a whole number from -4 to 4, or null
  // when there is none that is a number.
  function trendCode(r) {
    var code = r['trend.barometer.code'];
    if (code === null || code === undefined || code === '' || !isFinite(Number(code))) {
      return null;
    }
    return Math.max(-4, Math.min(4, Math.round(Number(code))));
  }
  // The trend drawn: one arrow whose angle is its pace -- flat for steady,
  // 22.5 degrees more per step, straight up or down at +/-4.  Both boards
  // draw it, the readout board beside its figure and the split-flap board
  // on a flap of its own; cls is the class each styles it by.
  function trendSvg(code, cls) {
    return '<svg class="' + cls + '" viewBox="-11 -11 22 22" aria-hidden="true">'
        + '<g transform="rotate(' + (-code * 22.5) + ')" fill="none" stroke="currentColor"'
        + ' stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">'
        + '<path d="M-8 0H7M1.5-5.5L7 0L1.5 5.5"/></g></svg>';
  }
  function decodeRgb(i) {
    return 'rgb(' + (i >> 16) + ',' + ((i & 0xFF00) >> 8) + ',' + (i & 0xFF) + ')';
  }

  // How old the data on the board is, in seconds: its age when it arrived
  // plus the time since.  NaN when the entry carries no usable timestamp.
  function dataAge() {
    if (lastResult === null) {
      return Infinity;
    }
    return lastGoodAge + (performance.now() - lastSuccessAt) / 1000;
  }
  // "47 S AGO": one unit, floored, in the report's language.
  function ageWords(age) {
    var n, t;
    if (age >= 86400) { n = Math.floor(age / 86400); t = WB.text.agoD; }
    else if (age >= 3600) { n = Math.floor(age / 3600); t = WB.text.agoH; }
    else if (age >= 60) { n = Math.floor(age / 60); t = WB.text.agoM; }
    else { n = Math.floor(age); t = WB.text.agoS; }
    return t.replace('{n}', n);
  }
  // The station's time, "16:07:17" from loopdata, laid out as the clock
  // format asks.  The format's own letters are the only ones that reach
  // the board: %-I %I %H %M %S and %p (AM or PM, always in those letters).
  function clockText(hms) {
    var m = /^(\d{1,2}):(\d{2}):(\d{2})$/.exec(hms || '');
    if (!m) {
      return null;
    }
    var h = Number(m[1]), h12 = (h % 12) || 12;
    return WB.clockFormat.replace(/%(-?)([IHMSp])/g, function (all, dash, k) {
      if (k === 'I') { return dash ? String(h12) : ('0' + h12).slice(-2); }
      if (k === 'H') { return ('0' + h).slice(-2); }
      if (k === 'M') { return m[2]; }
      if (k === 'S') { return m[3]; }
      return h < 12 ? 'AM' : 'PM';
    });
  }
  function boardStatus() {
    var age = dataAge();
    if (pageTimedOut) {
      return { kind: 'expired', text: WB.text.expired };
    }
    if (errorCode !== null) {
      return { kind: 'error', text: errorCode };
    }
    if (lastResult === null) {
      return { kind: 'waiting', text: WB.text.waiting };
    }
    if (isNaN(age)) {
      return { kind: 'error', text: 'NO CLOCK' };
    }
    if (age >= max_age) {
      return { kind: age < 60 ? 'aging' : 'old', text: ageWords(age) };
    }
    return { kind: 'live', text: clockText(lastResult['current.dateTime.format("%H:%M:%S")']) };
  }
  // Nothing is painted before startUpdating: a font that is already
  // cached can call for a paint while the page is still being read, before
  // its cells or its painter exist.  A painter that throws must not stop
  // the polling, so the error is caught -- and thrown again on its own,
  // so it still reaches the browser as an error rather than a line in the
  // console nobody reads.
  function repaint() {
    if (!started) {
      return;
    }
    var age = dataAge();
    var fresh = lastResult !== null && age < max_age;
    try {
      boardPaint(lastResult === null ? {} : lastResult, fresh, boardStatus());
    } catch (e) {
      setTimeout(function () { throw e; }, 0);
    }
  }

  // THE WINDOW CHANGING SIZE.  Dragging a window's edge fires a resize
  // every frame, and a refit lays the page out many times over.  So a
  // board refits at the first resize, and again once the window has held
  // its size for a tenth of a second -- not at every step between.  A page
  // hands its refit to onResized.  resizeFits counts the refits, for the
  // tests.
  var resizeFns = [];
  var resizeTimer = null;
  var resizeAgain = false;
  var resizeFits = 0;
  function onResized(fn) {
    resizeFns.push(fn);
  }
  function runResized() {
    resizeFits++;
    for (var i = 0; i < resizeFns.length; i++) {
      resizeFns[i]();
    }
  }
  window.addEventListener('resize', function () {
    if (resizeTimer === null) {
      runResized();
    } else {
      clearTimeout(resizeTimer);
      resizeAgain = true;
    }
    resizeTimer = setTimeout(function () {
      resizeTimer = null;
      if (resizeAgain) {
        resizeAgain = false;
        runResized();
      }
    }, 100);
  });

  // THE PAGE'S EXPIRY.  Without the keep-alive password on its URL the
  // page stops fetching after expiration_time hours and says so; a tap
  // anywhere starts it again.  It keeps repainting, so the readings still
  // turn to dashes as the data it last had grows old.
  function expirePage() {
    pageTimedOut = true;
    clearTimeout(timer);
    timer = null;
    if (poll.state === 'learn') {
      suspendLearn();
    }
    repaint();
  }
  function setPageExpirationTimer() {
    var pwd = getUrlParam('page_update_pwd');
    if (pwd === '') {
      pwd = getUrlParam('pageUpdate');
    }
    clearTimeout(expiryTimer);
    if (pwd !== WB.pwd) {
      expiryTimer = setTimeout(expirePage, clampDelay(1000 * 60 * 60 * expiration_time));
    }
  }
  document.addEventListener('click', function () {
    if (!pageTimedOut) {
      return;
    }
    pageTimedOut = false;
    errorCode = null;
    setPageExpirationTimer();
    repaint();
    kick();
  });

  function markFailed(code) {
    errorCode = code || WB.text.noConnect;
    console.log('loop data fetch failed: ' + errorCode);
    repaint();
  }

  // THE POLL'S SCHEDULE.  The console stamps a loop record every period
  // and loopdata writes each one some time after its stamp: half a second
  // to two and a half on a busy station.  A poll at a fixed phase skips a
  // record whenever one fetch lands just before a write and the next just
  // after the one after it.  So the board learns the period P and an
  // offset K, and fetches each record K after its stamp, by this tablet's
  // clock: K takes in the tablet's clock error, the write's delay and the
  // network, none of which the page can know apart.
  //
  //   LEARN  a fetch every R ms.  A newer stamp from a fetch sent within
  //          R + 100 ms of the one before is a bracketed write; after
  //          LEARN_N of them, P is the smallest gap between the stamps seen
  //          (every gap a whole number of P), K is the smallest sent - stamp,
  //          and the board goes to SYNC.  Not regular, or no LEARN_N within
  //          LEARN_MAX: FREE.  A hidden page's timers are held to about one a
  //          second, so no pair can bracket: while hidden or expired LEARN is
  //          SUSPENDED, fetching as FREE does and counting nothing, and it
  //          starts afresh when the page is shown again or the tap comes.
  //   SYNC   the record the board expects is expect = newest + step; its
  //          fetch, THE SCHEDULED FETCH, goes at due = expect + K.  Found
  //          (a hit): K moves earlier by dHit, or, when the record found is
  //          newer than expected, by the difference.  Not found (a repeat):
  //          K moves later by dMiss, and the board asks again every R ms.
  //          That settles with nine scheduled fetches in ten finding their
  //          record.  Only the scheduled fetch moves K, and only when its
  //          timer fired on time by both clocks.
  //   FREE   the old poll, every refresh_rate seconds; LEARN again after
  //          FREE_WAIT, doubled after each LEARN that fails.
  //   G1     a repeat answered more than two steps past the due (a stopped
  //          station, or the tablet's clock stepped forward): LEARN.
  //   G2     a wait computed as more than two steps (the clock stepped
  //          back), or a record arriving a step past its own due by a
  //          chain of on-time answers (stepped forward): LEARN.
  //
  // THE CHAIN.  While the page is started and not expired there is
  // exactly one of: a fetch in flight (cur) or the fetch timer pending
  // (timer).  fire() is the only place a request is sent; an answer counts
  // only if its fetch is still cur; restore() puts the chain back when a
  // callback was lost; kick() does that and fetches now when a returning
  // page's timer is overdue.  The heartbeat, the interval the old poll ran
  // on, only repaints an expired page and calls restore().
  var R = 250;                // ms between fetches while learning or retrying
  var ON_TIME = 100;          // ms a timer may fire early or late and still count
  var LEARN_N = 5;
  var LEARN_MAX = 20000;
  var FREE_WAIT = 60000;
  var FREE_WAIT_MAX = 1800000;
  var D_HIT = 10;             // K's steps: with D_MISS = 9 * D_HIT, nine in ten hit
  var D_MISS = 90;
  var FETCH_TIMEOUT = 1800;
  var refreshMs = refresh_rate * 1000;
  var freeMs = Math.max(refresh_rate, 1) * 1000;
  var poll = {
    state: 'learn', suspended: false, P: null, step: null, K: null,
    newest: null, expect: null, due: null, clean: false,
    burst: [], stamps: [], prev: null, learnStart: 0,
    freeWait: FREE_WAIT, freeUntil: 0,
    counts: { learn: 0, free: 0, hit: 0, miss: 0, late: 0, g1: 0, g2: 0 }
  };
  var cur = null;             // the fetch in flight
  var timer = null;           // the fetch timer
  var timerAt = 0;            // when it is set for, by the wall clock
  var timerWall = 0, timerMono = 0, timerScheduled = false, timerRepair = false;

  // newest is learned afresh from what the burst sees.  Were it kept, a
  // stamp from before the station's clock was set back would put every due
  // ahead of the station, and G2 would send the board back here again and
  // again, for as long as the clock took to catch up.
  function toLearn(mono) {
    poll.state = 'learn';
    poll.counts.learn++;
    poll.suspended = document.hidden === true;
    poll.newest = null;
    clearBurst(mono);
  }
  function clearBurst(mono) {
    poll.burst = [];
    poll.stamps = [];
    poll.prev = null;
    poll.learnStart = mono;
  }
  function suspendLearn() {
    poll.suspended = true;
    clearBurst(performance.now());
  }
  function toFree(mono) {
    poll.state = 'free';
    poll.counts.free++;
    poll.freeUntil = mono + poll.freeWait;
    poll.freeWait = Math.min(poll.freeWait * 2, FREE_WAIT_MAX);
  }
  // Every SYNC path sends through here: a wait of more than two steps
  // means the model is broken (G2).  A fetch is the scheduled one only if
  // its due is still ahead.
  function schedule(t, now, mono, scheduled) {
    if (t - now > 2 * poll.step) {
      poll.counts.g2++;
      toLearn(mono);
      return { at: now, scheduled: false };
    }
    return { at: Math.max(t, now), scheduled: scheduled && t > now };
  }
  function toSync(now, mono) {
    poll.state = 'sync';
    poll.freeWait = FREE_WAIT;
    poll.expect = poll.newest + poll.step;
    poll.due = poll.expect + poll.K;
    poll.clean = true;
    return schedule(poll.due, now, mono, true);
  }
  // The next send after f's answer: stamp is the record's stamp in ms, or
  // null for any answer that gave none.
  function nextFetch(f, stamp) {
    var now = Date.now(), mono = performance.now();
    var since = mono - f.sentMono;
    if (poll.state === 'free') {
      if (mono >= poll.freeUntil) {
        toLearn(mono);
        return { at: now, scheduled: false };
      }
      return { at: now + Math.max(0, freeMs - since), scheduled: false };
    }
    if (poll.state === 'learn') {
      if (!poll.suspended && document.hidden === true) {
        suspendLearn();
      }
      if (poll.suspended) {
        return { at: now + Math.max(0, freeMs - since), scheduled: false };
      }
      if (stamp !== null) {
        if (poll.newest === null || stamp > poll.newest) {
          poll.newest = stamp;
        }
        if (poll.stamps.length === 0 || stamp > poll.stamps[poll.stamps.length - 1]) {
          poll.stamps.push(stamp);
        }
        if (poll.prev !== null && stamp > poll.prev.stamp && f.sentMono - poll.prev.sentMono <= R + 100) {
          poll.burst.push(f.sentWall - stamp);
        }
        poll.prev = { stamp: stamp, sentMono: f.sentMono };
      } else {
        poll.prev = null;               // an error breaks the pair
      }
      if (poll.burst.length >= LEARN_N) {
        var P = Infinity, i, regular = true;
        for (i = 1; i < poll.stamps.length; i++) {
          P = Math.min(P, poll.stamps[i] - poll.stamps[i - 1]);
        }
        for (i = 1; i < poll.stamps.length; i++) {
          if ((poll.stamps[i] - poll.stamps[i - 1]) % P !== 0) {
            regular = false;
          }
        }
        if (regular && P >= 1000 && P <= 60000) {
          poll.P = P;
          poll.step = P * Math.max(1, Math.round(refreshMs / P));
          // The smallest: a K too early costs retries while the misses
          // walk it up; a K too late skips records, and a slow write
          // caught in the burst would start the schedule a period late.
          poll.K = Math.min.apply(null, poll.burst);
          return toSync(now, mono);
        }
        toFree(mono);
        return { at: now + Math.max(0, freeMs - since), scheduled: false };
      }
      if (mono - poll.learnStart > LEARN_MAX) {
        toFree(mono);
        return { at: now + Math.max(0, freeMs - since), scheduled: false };
      }
      return { at: now + Math.max(0, R - since), scheduled: false };
    }
    // SYNC.  The chain for expect is clean while every fetch for it was
    // answered, on time and sent by the schedule.
    if (stamp === null || !f.onTime || f.repair) {
      poll.clean = false;
    }
    if (stamp === null) {
      // expect and due stand; the next due still ahead, counted.
      var k = now >= poll.due ? Math.floor((now - poll.due) / poll.step) + 1 : 0;
      return schedule(poll.due + k * poll.step, now, mono, false);
    }
    if (stamp >= poll.expect) {
      if (f.scheduled && f.onTime) {
        poll.counts.hit++;
        if (stamp > poll.expect) {
          // The schedule runs late by the difference.
          poll.K -= stamp - poll.expect;
          poll.counts.late++;
        } else {
          poll.K -= D_HIT;
        }
      } else if (poll.clean && now - (stamp + poll.K) > poll.step) {
        // G2: a step past the record's own due, by a clean chain.
        poll.counts.g2++;
        toLearn(mono);
        return { at: now, scheduled: false };
      }
      poll.newest = stamp;
      poll.expect = stamp + poll.step;
      poll.due = poll.expect + poll.K;
      poll.clean = true;
      return schedule(poll.due, now, mono, true);
    }
    if (f.scheduled && f.onTime) {
      poll.K += D_MISS;
      poll.counts.miss++;
    }
    if (now > poll.due + 2 * poll.step) {
      // G1: still not written two steps past its due.
      poll.counts.g1++;
      toLearn(mono);
      return { at: now, scheduled: false };
    }
    return { at: now + R, scheduled: false };
  }

  function arm(at, scheduled, repair) {
    clearTimeout(timer);
    var now = Date.now(), delay = Math.max(0, at - now);
    timerAt = at;
    timerWall = now + delay;
    timerMono = performance.now() + delay;
    timerScheduled = scheduled;
    timerRepair = repair;
    timer = setTimeout(fire, clampDelay(delay));
  }
  // An answer counts only while its fetch is cur: one abandoned by
  // restore() or pageshow may still answer, and must not.
  function finish(f) {
    if (cur !== f) {
      return;
    }
    cur = null;
    if (pageTimedOut) {
      return;
    }
    var next = nextFetch(f, f.stamp);
    arm(next.at, next.scheduled, false);
  }
  function abandon() {
    var f = cur;
    cur = null;
    if (f !== null) {
      try {
        f.xhr.abort();
      } catch (e) {
        console.log(e);
      }
    }
  }
  // The chain's repair, after any outside event.  A fetch in flight twice
  // its timeout has lost its callback.
  function restore() {
    if (!started || pageTimedOut || timer !== null) {
      return;
    }
    if (cur !== null) {
      if (performance.now() - cur.sentMono <= 2 * FETCH_TIMEOUT) {
        return;
      }
      abandon();
    }
    var now = Date.now(), next = { at: now };
    if (poll.state === 'sync' && poll.due > now) {
      next = schedule(poll.due, now, performance.now(), false);
    }
    arm(next.at, false, true);
  }
  function kick() {
    if (!started || pageTimedOut) {
      return;
    }
    var restarted = false;
    if (poll.state === 'learn' && poll.suspended && document.hidden !== true) {
      poll.suspended = false;
      clearBurst(performance.now());
      restarted = true;
    }
    restore();
    if (timer !== null && (timerAt <= Date.now() || poll.state === 'free' || restarted)) {
      arm(Date.now(), false, true);
    }
  }

  function fire() {
    timer = null;
    var wall = Date.now(), mono = performance.now();
    var f = {
      xhr: new XMLHttpRequest(), stamp: null,
      sentWall: wall, sentMono: mono,
      scheduled: timerScheduled, repair: timerRepair,
      onTime: Math.abs(mono - timerMono) <= ON_TIME && Math.abs(wall - timerWall) <= ON_TIME
    };
    var xhttp = f.xhr;
    cur = f;
    // Under the default two-second poll, so a hung request fails before
    // the next is due.
    xhttp.timeout = FETCH_TIMEOUT;
    xhttp.onload = function() {
      if (cur !== f || pageTimedOut) {
        return;
      }
      if (this.status < 200 || this.status >= 300) {
        markFailed("HTTP " + this.status);
        return;
      }
      var result;
      try {
        var file = JSON.parse(this.responseText);
        if (!isJsonObject(file)) {
          throw new Error('loop_data_file is json, but not a json object');
        }
        result = file[WB.report];
      } catch (e) {
        console.log(e);
        markFailed("BAD DATA");
        return;
      }
      // A file with no entry for this report: loopdata has not read this
      // report's field list, which it does only when weewxd starts.
      if (!isJsonObject(result)) {
        markFailed("NO ENTRY");
        return;
      }
      errorCode = null;
      // The stamp is declared pinned to seconds (current.dateTime.unix_epoch.raw):
      // a bare .raw on a time field follows the report's group_time, and
      // the age math below must not move with it.
      var dateTime = result["current.dateTime.unix_epoch.raw"];
      if (dateTime !== lastDateTime) {
        lastDateTime = dateTime;
        lastChangeAt = performance.now();
      }
      // The age by the SERVER's clock (its Date header, plus the Age an
      // intermediate cache adds), so a tablet whose own clock is wrong
      // still judges the data right.  How long the file's timestamp has
      // sat unchanged backs that up: it can only understate the age, and
      // it is all there is when no Date header can be read.
      var age = null;
      var serverNow = Date.parse(this.getResponseHeader("Date"));
      if (!isNaN(serverNow)) {
        var cacheAge = Number(this.getResponseHeader("Age"));
        if (isFinite(cacheAge) && cacheAge > 0) {
          serverNow += cacheAge * 1000;
        }
        age = serverNow / 1000 - dateTime;
      }
      var elapsed = (performance.now() - lastChangeAt) / 1000;
      age = (age === null || isNaN(age)) ? elapsed : Math.max(age, elapsed);
      if (age < 0) {
        age = 0;
      }
      if (dateTime === null || dateTime === '' || isNaN(Number(dateTime))) {
        age = NaN;
      } else {
        f.stamp = Math.round(Number(dateTime) * 1000);
      }
      lastResult = result;
      lastGoodAge = age;
      lastSuccessAt = performance.now();
      repaint();
    };
    xhttp.onerror = function() { if (cur === f && !pageTimedOut) { markFailed(); } };
    xhttp.ontimeout = function() { if (cur === f && !pageTimedOut) { markFailed(); } };
    // After load, error, timeout and abort alike: the one place an answer
    // moves the schedule.
    xhttp.onloadend = function() { finish(f); };
    try {
      var url = WB.url;
      url += (url.indexOf('?') === -1 ? '?' : '&') + '_=' + (cacheBuster++);
      xhttp.open("GET", url, true);
      if (sameOrigin(url)) {
        xhttp.setRequestHeader("Cache-Control", "no-cache");
      }
      xhttp.send();
    } catch (e) {
      console.log(e);
      if (!pageTimedOut) {
        markFailed("BAD URL");
      }
      finish(f);
    }
  }

  // The heartbeat: the age keeps counting on an expired page, and a lost
  // callback is found within a beat or two of twice the timeout.
  function heartbeat() {
    if (pageTimedOut) {
      repaint();
    } else {
      restore();
    }
  }
  document.addEventListener('visibilitychange', function () {
    if (document.hidden === true) {
      if (poll.state === 'learn') {
        suspendLearn();
      }
    } else {
      kick();
    }
  });
  // From the back-forward cache, a request frozen with the page may never
  // answer.
  window.addEventListener('pageshow', function (e) {
    if (e.persisted && started) {
      abandon();
    }
    kick();
  });

  // Armed at DOMContentLoaded, not window load: the load event waits for
  // every subresource, and an analytics script that never finishes
  // loading on a tablet with no route out would hold the board blank.
  function startUpdating() {
    started = true;
    setPageExpirationTimer();
    repaint();
    setInterval(heartbeat, clampDelay(freeMs));
    toLearn(performance.now());
    arm(Date.now(), false, false);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', startUpdating);
  } else {
    startUpdating();
  }
</script>
