# Copyright (C)2026 by John A Kline <john@johnkline.com>
# Distributed under the terms of the GNU Public License (GPLv3)
# See LICENSE for your rights.
"""The two boards, run in a real browser.

check_templates.py proves the pages render; this proves they WORK.  Each
board is rendered the way check_templates.py renders it, loaded into
Chromium, and fed a loop-data.txt the test controls -- its readings, its
age (by the Date header, as a real server sends it), or a failure.  Nothing
reaches the network: the page, the skin's stylesheet and fonts, and the
loop data are all answered from here.

What it holds the boards to:

  - every reading shows what the loop data says, and the clock is the
    station's time in the language's 12 or 24 hour form
  - the readout board's top row is outside, feels like and dew point, set
    at the size for three; its bottom row is one line of figures, the
    clock the size of the figures beside it and on their baseline
  - the date under the clock is the station's, named in the page's
    language, the same on a tablet eleven hours behind UTC; the widest,
    Spanish, fits the narrowest screen; no date, or one that is not a
    date, leaves a blank that keeps the label's height
  - the data's age is read from current.dateTime.unix_epoch.raw, the one
    stamp the skin declares; an entry without it reads NO CLOCK
  - the status line: the data's age once it is max_age old (amber for the
    first minute, then red), the failure when a fetch fails (HTTP 404, BAD
    DATA, NO ENTRY, NO CONNECT), and EXPIRED TAP once the page expires --
    after which it fetches nothing until a tap starts it again; a page with
    the keep-alive password never expires
  - missing data: on the readout board every digit is a minus sign in the
    digit's own box, so a placeholder is exactly as wide as the reading it
    replaced, and the decimal point is dimmed -- the bar and the dimming
    measured in pixels against the digits that stood there; on the
    split-flap board, question marks with a blank flap for the decimal
    point
  - the readings are set in Bebas Neue, loaded from the skin, and the
    font has every character the status line and the wind directions use
    in every language
  - the split-flap lamps light for gusts, low and high pressure, rain, and
    the air quality level, and stay dark otherwise
  - both boards fit the screen -- every readout panel holds its cells, the
    split-flap board and its footer sit inside the window -- at 1280x800,
    1024x768, 1180x820 and 1366x1024, on a phone and a tablet held upright
    and a phone on its side, with metric readings and the widest language;
    the readout board fills the screen's height up to a 4:3 screen's, and
    on a taller one stops there, in the middle, everyday readings still
    at full size
  - the poll: each board learns the station's loop period and when its
    writes land, then fetches every record just after it is written and
    skips none; a station it cannot learn gets the plain poll; and through
    expiry, a hidden page, the back-forward cache, a lost callback, a
    clock step and a sleep it keeps exactly one fetch in flight or one
    timer pending, never both and never neither

Run with a Python that has Playwright, Cheetah and configobj, and
Chromium in Playwright's browser cache -- tools/pwenv, which is not
published:

  python3 -m venv tools/pwenv
  tools/pwenv/bin/pip install playwright CT3 configobj pillow weewx fonttools brotli   # playwright: match the browsers already cached
  tools/pwenv/bin/playwright install chromium
  PYTHONDONTWRITEBYTECODE=1 tools/pwenv/bin/python tests/browser_check.py
"""
import email.utils
import io
import json
import os
import sys
import time
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_templates as ct                              # noqa: E402
from playwright.sync_api import sync_playwright           # noqa: E402

SKIN = ct.SKIN
NOW = int(time.time())
SIZES = [(1280, 800), (1024, 768), (1180, 820), (1366, 1024)]
# A phone and a tablet held upright, and the phone on its side.
UPRIGHT = [(390, 844), (820, 1180)]
PHONE_SIDEWAYS = (844, 390)
TYPES = {'css': 'text/css', 'ttf': 'font/ttf', 'woff2': 'font/woff2', 'ico': 'image/x-icon',
         'png': 'image/png'}


def entry(**over):
    """One report's entry in loop-data.txt, US units."""
    # The date is a Wednesday in September, the widest a date runs in
    # English and in Spanish, the widest language.
    e = {'current.dateTime.unix_epoch.raw': NOW, 'current.dateTime.format("%H:%M:%S")': '16:07:17',
         'current.dateTime.format("%Y-%m-%d")': '2026-09-23',
         'current.outTemp.formatted': '78.4', 'current.dewpoint.formatted': '61.2',
         'current.appTemp.formatted': '79.9', 'current.outHumidity.formatted': '56',
         'day.outTemp.max.formatted': '81.0',
         'current.windSpeed.formatted': '4', 'current.windSpeed.raw': 4.0,
         'current.windDir.ordinal_compass': 'NNE',
         '10m.windGust.max.formatted': '9', '10m.windGust.max.raw': 9.0,
         'day.windGust.max.formatted': '14',
         'current.barometer.formatted': '29.912', 'current.barometer.raw': 29.912,
         'trend.barometer.code': -1,
         'day.rain.sum.formatted': '0.00', '24h.rain.sum.formatted': '0.00',
         'current.rainRate.formatted': '0.00', 'current.rainRate.raw': 0.0,
         'current.UV.formatted': '5.4', 'current.radiation.formatted': '612',
         'current.pm2_5_aqi.formatted': '42', 'current.pm2_5_aqi_color.raw': 0x00e400}
    e.update(over)
    return e


# The widest a US or metric station's readings run.
WIDE = entry(**{'current.outTemp.formatted': '-12.3', 'current.dewpoint.formatted': '-15.8',
                'current.appTemp.formatted': '-20.5', 'current.outHumidity.formatted': '100',
                'day.outTemp.max.formatted': '-11.9',
                'current.windSpeed.formatted': '112', 'current.windDir.ordinal_compass': 'ØNØ',
                '10m.windGust.max.formatted': '140', 'day.windGust.max.formatted': '152',
                'current.barometer.formatted': '1013.2', 'day.rain.sum.formatted': '123.4',
                '24h.rain.sum.formatted': '130.2', 'current.rainRate.formatted': '145.6',
                'current.UV.formatted': '11.8', 'current.radiation.formatted': '1012',
                'current.pm2_5_aqi.formatted': '158'})


# Wider than any real station sends: every reading two characters past its
# widest.  The fit is insurance -- real readings fit without it -- and this
# is the case that proves the insurance pays: without the fit, panels
# overflow.
EXTREME = entry(**{'current.outTemp.formatted': '-112.34', 'current.dewpoint.formatted': '-115.87',
                   'day.outTemp.max.formatted': '-110.12',
                   'current.barometer.formatted': '10132.55', 'day.rain.sum.formatted': '1234.56',
                   '24h.rain.sum.formatted': '1302.55', 'current.rainRate.formatted': '1456.66',
                   'current.windSpeed.formatted': '1122', '10m.windGust.max.formatted': '1400',
                   'day.windGust.max.formatted': '1520', 'current.appTemp.formatted': '-120.55',
                   'current.UV.formatted': '111.8', 'current.radiation.formatted': '10124'})


STAMP = 'current.dateTime.unix_epoch.raw'      # the entry's epoch stamp, in seconds


class Server:
    """What the page's fetches get.  Mutated between checks; the page picks
    the change up on its next poll."""
    def __init__(self, html):
        self.html = html
        self.set()
        self.polls = 0

    def set(self, mode='ok', age=1, e=None, status=200, frozen=False):
        self.mode, self.age, self.entry, self.status = mode, age, e or entry(), status
        self.frozen = frozen

    def handle(self, route, request):
        path = request.url.split('://', 1)[1].split('/', 1)[1].split('?')[0]
        if path in ('', 'board.html'):
            return route.fulfill(body=self.html.encode('utf-8'), content_type='text/html; charset=utf-8')
        if path == 'loop-data.txt':
            self.polls += 1
            if self.mode == 'abort':
                return route.abort()
            if self.mode == 'status':
                return route.fulfill(status=self.status, body='no')
            if self.mode == 'badjson':
                return route.fulfill(body='{not json', content_type='application/json')
            # Stamped now, as a live station's file is: a timestamp that
            # never moves is one the board rightly calls stale after
            # max_age, however young the Date header says it is.
            e = dict(self.entry)
            stamped = isinstance(e.get(STAMP), (int, float))
            if stamped and not self.frozen:
                e[STAMP] = int(time.time())
            body = {'OtherReport': {}} if self.mode == 'noentry' else {ct.REPORT_NAME: e}
            now = e[STAMP] if self.frozen and stamped else int(time.time())
            date = email.utils.formatdate(now + self.age, usegmt=True)
            return route.fulfill(body=json.dumps(body), headers={'Date': date,
                                                                 'Content-Type': 'application/json'})
        f = os.path.join(SKIN, path)
        if os.path.isfile(f):
            return route.fulfill(body=open(f, 'rb').read(),
                                 content_type=TYPES.get(f.rsplit('.', 1)[-1], 'application/octet-stream'))
        return route.fulfill(status=404, body='')


# Every error any page throws, for the check that is running: main()
# reports them as that check's failures.  A painter's error is caught, so
# the board keeps polling, and thrown again on its own, so it lands here.
PAGE_ERRORS = []


def new_page(browser, **kw):
    """A page that reports its errors to PAGE_ERRORS -- every page the
    suite opens is made here, so none of them can throw unseen."""
    page = browser.new_page(**kw)
    page.on('pageerror', lambda e: PAGE_ERRORS.append(str(e)))
    return page


def next_frame(page):
    page.evaluate('new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))')


def resize(page, size):
    """The window to size, and the board refitted to it: a board refits at
    the first resize and once more when the window has held its size, so
    this waits for that refit rather than the next frame."""
    if page.viewport_size != {'width': size[0], 'height': size[1]}:
        n = page.evaluate('resizeFits')
        page.set_viewport_size({'width': size[0], 'height': size[1]})
        page.wait_for_function('resizeFits > %d && resizeTimer === null' % n, timeout=3000)
    next_frame(page)


class Board:
    def __init__(self, browser, tmpl, size=(1280, 800), lang='en', missing=ct.ALL_PRESENT,
                 overrides=None, query='?page_update_pwd=testpwd', unit=None, timezone=None):
        extras = {'refresh_rate': '1'}
        extras.update(overrides or {})
        self.server = Server(ct.render(tmpl, missing, analytics=False, overrides=extras, lang=lang,
                                       unit=unit))
        self.page = new_page(browser, viewport={'width': size[0], 'height': size[1]},
                             **({'timezone_id': timezone} if timezone else {}))
        self.page.route('**/*', self.server.handle)
        self.page.goto('http://board.test/board.html' + query)
        self.page.evaluate('document.fonts.ready')

    def wait(self, js, timeout=6000):
        self.page.wait_for_function(js, timeout=timeout)

    def close(self):
        # A request held open on purpose (hang_analytics) is let go here
        # rather than left pending when the page goes.
        while HELD:
            try:
                HELD.pop().abort()
            except Exception:
                pass
        self.page.close()


# ---------------------------------------------------------------------------
# The readout board.

# A cell's text as the board shows it: a dimmed decimal point reads _, and
# the minus sign every dash is drawn as reads -.
RO_TEXT = """id => {
  const v = document.querySelector('#' + id + ' .ro-v');
  if (!v) return null;
  let s = '';
  for (const n of v.childNodes) {
    if (n.nodeType === 3) s += n.data;
    else if (n.classList.contains('ro-dp-off')) s += '_';
    else s += n.textContent.replace(/−/g, '-');
  }
  return s.trim();
}"""

# The bottom row's figures, each as its size and its baseline, in whole
# pixels: one line of figures has one of each.
RO_BASELINES = """(() => { const rows = document.querySelectorAll('.ro-row'), out = {};
  for (const n of rows[rows.length - 1].querySelectorAll('.ro-n')) {
    const probe = document.createElement('span');
    probe.style.cssText = 'display: inline-block; width: 0; height: 0; vertical-align: baseline';
    n.appendChild(probe);
    out[n.closest('.ro-c').id] = getComputedStyle(n).fontSize + ' ' + Math.round(probe.getBoundingClientRect().top);
    probe.remove();
  }
  return out; })()"""

# The readout board's top, its height, the window's height and the rem.
RO_PLACE = """(() => { const r = document.body.getBoundingClientRect();
  return [r.top, r.height, innerHeight, parseFloat(getComputedStyle(document.documentElement).fontSize)]; })()"""

# Each row's --fit, top to bottom.
FITS = "[...document.querySelectorAll('.ro-row')].map(r => r.style.getPropertyValue('--fit') || '1')"


def lit_pixels(img):
    """Pixels bright enough to be lettering (the panels are near black)."""
    im = img.convert('RGB')
    px = im.load()
    w, h = im.size
    return {(x, y) for y in range(h) for x in range(w) if max(px[x, y]) > 150}


def shot(page, box):
    return Image.open(io.BytesIO(page.screenshot(clip=box)))


def check_readout(browser):
    failures = []
    b = Board(browser, 'index.html.tmpl')
    t = lambda cid: b.page.evaluate(RO_TEXT, cid)
    b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.trim() === '78.4'")
    for cid, want in (('ro-t', '78.4'), ('ro-td', '61.2'), ('ro-w', '4 NNE'), ('ro-g', '9'),
                      ('ro-gd', '14'), ('ro-b', '29.912'), ('ro-rd', '0.00'), ('ro-rr', '0.00'),
                      ('ro-uv', '5.4'), ('ro-rad', '612'), ('ro-aqi', '42'), ('ro-rh', '56'),
                      ('ro-fl', '79.9'), ('ro-clk', '4:07:17 PM')):
        if t(cid) != want:
            failures.append('readout %s reads %r, expected %r' % (cid, t(cid), want))
    if b.page.evaluate("document.querySelector('#ro-aqi .ro-n').style.color") != 'rgb(0, 228, 0)':
        failures.append('the air quality reading is not in its level color')
    if b.page.evaluate("!!document.querySelector('#ro-b .ro-trend')") is not True:
        failures.append('the barometer has no trend arrow')
    # The arrow takes no height: were the barometer's cell taller for it,
    # the row would fit differently with the arrow than without.
    heights = b.page.evaluate("['#ro-b', '#ro-w'].map(c => document.querySelector(c + ' .ro-n').getBoundingClientRect().height)")
    if abs(heights[0] - heights[1]) > .5:
        failures.append('the barometer with its trend arrow is %.1f px tall, the wind beside it %.1f' % tuple(heights))
    # The readings are in Bebas Neue, fetched from the skin: a font the
    # stylesheet names at a path that is not there leaves the board in
    # whatever fallback the tablet has.
    b.page.evaluate('document.fonts.ready')
    faces = b.page.evaluate("[...document.fonts].filter(f => f.family.replace(/\"/g, '') === 'Bebas Neue')"
                            ".map(f => f.status)")
    if faces != ['loaded']:
        failures.append('Bebas Neue is %s, not loaded' % (faces or 'not declared'))
    if 'Bebas Neue' not in b.page.evaluate("getComputedStyle(document.querySelector('#ro-t .ro-n')).fontFamily"):
        failures.append('the readings are not set in Bebas Neue')
    # Three temperatures across the top, feels like between the other two,
    # each at the size for three.
    top = b.page.evaluate("[...document.querySelectorAll('#ro-temp .ro-c')].map(c => c.id)")
    if top != ['ro-t', 'ro-fl', 'ro-td']:
        failures.append('the top row is %s, not outside, feels like, dew point' % top)
    size = b.page.evaluate("""(() => { const n = document.querySelector('#ro-t .ro-n');
        return parseFloat(getComputedStyle(n).fontSize) / parseFloat(getComputedStyle(document.documentElement).fontSize)
               / Number(n.closest('.ro-row').style.getPropertyValue('--fit') || 1); })()""")
    if abs(size - 24.9) > .05:
        failures.append('three temperatures are set at %.1frem, not 24.9rem' % size)
    # The date under the clock, and the clock in line with the figures
    # beside it: the same size, on the same baseline.
    shown = b.page.evaluate("(document.getElementById('ro-date') || {}).textContent")
    if shown != 'Wednesday, September 23':
        failures.append('the date reads %r' % shown)
    line = b.page.evaluate(RO_BASELINES)
    if len(set(line.values())) != 1:
        failures.append('the bottom row is not one line of figures: %s' % line)
    fresh = ro_digits(b)

    # Aging, then old: the age on the status line, every reading dashes
    # with its decimal point dimmed.
    b.server.set(age=47)
    b.wait("document.getElementById('ro-clock').className.indexOf('ro-status-aging') >= 0")
    if t('ro-clk') != '47 S AGO':
        failures.append('47 s old reads %r' % t('ro-clk'))
    for cid, want in (('ro-t', '--_-'), ('ro-b', '--_---'), ('ro-w', '- ---'), ('ro-aqi', '--')):
        if t(cid) != want:
            failures.append('missing %s reads %r, expected %r' % (cid, t(cid), want))
    if b.page.evaluate("!!document.querySelector('#ro-b .ro-trend')"):
        failures.append('the trend arrow outlived the data')
    if b.page.evaluate("document.getElementById('ro-date').textContent") != '\u00a0':
        failures.append('the date outlived the data: %r'
                        % b.page.evaluate("document.getElementById('ro-date').textContent"))
    failures += ro_missing_pixels(b, fresh)
    b.server.set(age=420)
    b.wait("document.getElementById('ro-clock').className.indexOf('ro-status-old') >= 0")
    if t('ro-clk') != '7 M AGO':
        failures.append('7 minutes old reads %r' % t('ro-clk'))

    # Failures, each on the status line.
    for mode, status, want in (('status', 404, 'HTTP 404'), ('badjson', 200, 'BAD DATA'),
                               ('noentry', 200, 'NO ENTRY'), ('abort', 200, 'NO CONNECT')):
        b.server.set(mode=mode, status=status)
        b.wait("document.getElementById('ro-clock').className.indexOf('ro-status-error') >= 0"
               " && document.querySelector('#ro-clk .ro-v').textContent.replace(/\\s/g, '') === %s"
               % json.dumps(want.replace(' ', '')))
    # Back, and a minus sign is a minus in a digit's box too; a Danish
    # wind direction is the font's own letters.
    b.server.set(e=WIDE)
    b.wait("document.getElementById('ro-clock').className === 'ro-panel ro-status-live'")
    if b.page.evaluate("document.getElementById('ro-date').textContent") != 'Wednesday, September 23':
        failures.append('the date did not come back with the data: %r'
                        % b.page.evaluate("document.getElementById('ro-date').textContent"))
    if t('ro-t') != '-12.3':
        failures.append('-12.3 reads %r' % t('ro-t'))
    if t('ro-w') != '112 ØNØ':
        failures.append('a Danish wind direction reads %r' % t('ro-w'))
    # A station that reports no gusts shows the highest wind speed instead.
    gustless = entry(**{'10m.windSpeed.max.formatted': '11', 'day.windSpeed.max.formatted': '17'})
    del gustless['10m.windGust.max.formatted']
    del gustless['day.windGust.max.formatted']
    b.server.set(e=gustless)
    b.wait("document.querySelector('#ro-g .ro-v').textContent.trim() === '11'")
    if t('ro-gd') != '17':
        failures.append('with no gusts reported, today reads %r, not the top speed 17' % t('ro-gd'))
    # Not-a-number is missing: WeeWX writes N/A for a value it lacks, and a
    # trend code that is not a number draws no arrow.
    b.server.set(e=entry(**{'current.outTemp.formatted': 'N/A', 'current.barometer.formatted': '29.912',
                            'trend.barometer.code': 'x'}))
    b.wait("(%s)('ro-t') === '--_-'" % RO_TEXT)
    if b.page.evaluate("!!document.querySelector('#ro-b .ro-trend')"):
        failures.append('a trend code that is not a number drew an arrow')
    # Calm by the speed as SHOWN: a raw 0.00009 shows as 0, and a direction
    # beside it would claim a wind that is not there.
    b.server.set(e=entry(**{'current.windSpeed.formatted': '0', 'current.windSpeed.raw': 9.1e-05}))
    b.wait("document.querySelector('#ro-w .ro-v').textContent.trim().charAt(0) === '0'")
    if t('ro-w') != '0':
        failures.append('a wind that shows 0 reads %r: a direction beside a calm' % t('ro-w'))
    b.close()
    return failures


def ro_crops(b, cid, cls):
    """Each .cls box in a cell, as tall as the cell's own block (.ro-n), so
    a crop takes in the whole glyph and nothing of the label beneath or the
    row below: an inline box runs to the font's full ascent and descent,
    far past the figures."""
    n = b.page.query_selector('#%s .ro-n' % cid).bounding_box()
    crops = []
    for d in b.page.query_selector_all('#%s .%s' % (cid, cls)):
        r = d.bounding_box()
        crops.append({'x': r['x'], 'y': n['y'], 'width': r['width'], 'height': n['height']})
    return crops


def ro_ink(b, box):
    """The lit pixels in a crop, in page coordinates."""
    return {(x + box['x'], y + box['y']) for x, y in lit_pixels(shot(b.page, box))}


def ro_digits(b):
    """The temperature and the barometer as they stand: each figure's
    width, and each digit's lit pixels."""
    out = {}
    for cid in ('ro-t', 'ro-b'):
        width = b.page.evaluate("document.querySelector('#%s .ro-v').getBoundingClientRect().width" % cid)
        out[cid] = (width, [ro_ink(b, box) for box in ro_crops(b, cid, 'ro-d')])
    return out


def ro_missing_pixels(b, fresh):
    """The placeholders, measured against the readings they replaced: each
    exactly as wide, each missing digit a bar across the middle of where
    the digit stood, and each decimal point dimmed -- there to see, but
    never lit.  In page coordinates, and each crop taken afresh, so a
    figure that had moved would be measured where it now is."""
    failures = []
    for cid, (width, digits) in sorted(fresh.items()):
        now = b.page.evaluate("document.querySelector('#%s .ro-v').getBoundingClientRect().width" % cid)
        if abs(now - width) > .5:
            failures.append('missing %s is %.1f px wide, the reading was %.1f' % (cid, now, width))
        crops = ro_crops(b, cid, 'ro-d')
        if len(crops) != len(digits):
            failures.append('missing %s has %d digits, the reading had %d' % (cid, len(crops), len(digits)))
        for box, full in zip(crops, digits):
            bar = ro_ink(b, box)
            if not full or not bar:
                failures.append('%s: a digit or its dash lit nothing' % cid)
                continue
            top = min(y for x, y in full)
            height = max(y for x, y in full) - top
            ys = [y for x, y in bar]
            xs = [x for x, y in bar]
            if max(ys) - min(ys) > height * .2:
                failures.append('%s: a missing digit is %d px tall where the digit was %d: not a bar'
                                % (cid, max(ys) - min(ys), height))
            elif not .35 <= ((max(ys) + min(ys)) / 2 - top) / height <= .65:
                failures.append('%s: a missing digit is not across the middle of the digit' % cid)
            if max(xs) - min(xs) < box['width'] * .5:
                failures.append('%s: a missing digit spans %d px of its %d px box'
                                % (cid, max(xs) - min(xs), box['width']))
    dps = ro_crops(b, 'ro-t', 'ro-dp-off') + ro_crops(b, 'ro-b', 'ro-dp-off')
    if len(dps) != 2:
        failures.append('%d dimmed decimal points, expected 2' % len(dps))
    for box in dps:
        im = shot(b.page, box).convert('RGB')
        brightest = max(max(im.getpixel((x, y))) for x in range(im.width) for y in range(im.height))
        if brightest > 150:
            failures.append('a decimal point is lit with no data')
        elif brightest < 30:
            failures.append('a decimal point is dark with no data, not dimmed')
    return failures


def check_readout_widths(browser):
    """Letters are not all one width.  A wind direction as long as the last
    one but wider (WWW after NNN) makes the board fit again rather than run
    past its panel, and a narrower one (III) leaves the cell as wide as it
    was, so the gusts beside it stay where they are.  Dutch at 1024x768
    with readings too wide for the design: the wind row is already full.
    And the same holds through the refits a browser without document.fonts
    makes on its timer."""
    failures = []
    w = "document.querySelector('#ro-w .ro-n').getBoundingClientRect().width"
    b = Board(browser, 'index.html.tmpl', size=(1024, 768), lang='nl')
    widths = []
    for d in ('NNN', 'WWW', 'III'):
        b.server.set(e=entry(**dict(EXTREME, **{'current.windDir.ordinal_compass': d})))
        b.wait("document.querySelector('#ro-w .ro-v') && document.querySelector('#ro-w .ro-v').textContent.indexOf('%s') >= 0" % d)
        next_frame(b.page)
        for p in b.page.evaluate(RO_FIT):
            failures.append('the wind direction %s: %s overflows' % (d, p))
        widths.append(b.page.evaluate(w))
    if widths[1] <= widths[0]:
        failures.append('WWW is no wider than NNN (%.1f, %.1f px): this checks nothing' % tuple(widths[:2]))
    if widths[2] < widths[1] - .5:
        failures.append('the wind cell narrowed from %.1f to %.1f px for III' % (widths[1], widths[2]))
    b.close()
    # Without document.fonts, and with a hung analytics script holding
    # window load back, the board fits again every two seconds for a
    # minute, not knowing when its fonts arrive.  It notices the figures'
    # font at the first tick after it lands, and measures every cell again
    # then, once; the ticks after that must not narrow a cell.  So: wait
    # until the arrival has been noticed, then WWW, then III, and two ticks
    # later the cell is still as wide as WWW made it.
    b = Board.__new__(Board)
    b.server = Server(ct.render('index.html.tmpl', analytics=True, overrides={'refresh_rate': '1'}))
    b.page = new_page(browser, viewport={'width': 1280, 'height': 800})
    b.page.add_init_script(NO_FONT_API)
    b.page.route('**/*', hang_analytics(b.server.handle))
    # The page's clock is the test's: each two-second tick is run on demand.
    b.page.clock.install()
    b.page.goto('http://board.test/board.html?page_update_pwd=testpwd', wait_until='domcontentloaded')

    def tick():
        n = b.page.evaluate('roTries')
        b.page.clock.run_for(2000)
        b.wait('roTries > %d' % n)
    tick()
    b.wait("roProbed === roProbe()")
    for d in ('WWW', 'III'):
        b.server.set(e=entry(**{'current.windDir.ordinal_compass': d}))
        b.page.clock.run_for(1000)                 # the next poll
        b.wait("document.querySelector('#ro-w .ro-v') && document.querySelector('#ro-w .ro-v').textContent.indexOf('%s') >= 0" % d)
    wide = b.page.evaluate(w)
    tick()
    tick()
    if b.page.evaluate(w) < wide - .5:
        failures.append('without document.fonts, a refit on its timer narrowed the wind cell from'
                        ' %.1f to %.1f px' % (wide, b.page.evaluate(w)))
    b.close()
    return failures


def check_readout_no_font(browser):
    """Bebas Neue never arrives -- not yet synced to the web server, or
    blocked: the figures fall back to a wider face, and each digit's box
    widens to hold its digit rather than letting it run into the next.
    Its load rejects, and the board handles that: nothing throws."""
    failures = []
    b = Board.__new__(Board)
    b.server = Server(ct.render('index.html.tmpl', analytics=False, overrides={'refresh_rate': '1'}))
    b.page = new_page(browser, viewport={'width': 1280, 'height': 800})

    def route(r, request):
        if request.url.endswith('bebasneue.woff2'):
            return r.fulfill(status=404, body='')
        return b.server.handle(r, request)
    b.page.route('**/*', route)
    b.page.goto('http://board.test/board.html?page_update_pwd=testpwd')
    b.wait("document.querySelector('#ro-b .ro-v') && document.querySelector('#ro-b .ro-v').textContent.trim() === '29.912'")
    spill = b.page.evaluate("[...document.querySelectorAll('.ro-d')].filter(d => d.scrollWidth > d.clientWidth)"
                            ".map(d => d.closest('.ro-c').id)")
    if spill:
        failures.append('with no Bebas Neue, digits spill out of their boxes in %s' % sorted(set(spill)))
    for p in b.page.evaluate(RO_FIT):
        failures.append('with no Bebas Neue, %s overflows' % p)
    b.close()
    return failures


def check_font_covers(browser):
    """Every character the readout board sets in Bebas Neue, in every
    language, is in the font: the status words, the wind directions, the
    clock's AM and PM, the digits, the decimal point, the colon and the
    minus sign.  A character it lacks would be drawn in whatever face the
    tablet falls back to.  (Read from the font itself: a browser shows no
    sign of a fallback it made.)"""
    from fontTools.ttLib import TTFont
    cmap = TTFont(os.path.join(SKIN, 'fonts', 'bebasneue', 'bebasneue.woff2')).getBestCmap()
    need = set('0123456789.:/− AMP')
    for lang in ct.LANGS:
        conf = ct.lang_texts(lang)
        for key in ct.STATUS:
            need |= set(conf['Texts'].get(key, '').replace('{n}', '').upper())
        need |= set(''.join(conf['Units']['Ordinates']['directions'][:16]).upper())
    missing = sorted(ch for ch in need if ord(ch) not in cmap)
    if missing:
        return ['Bebas Neue has no %s' % ', '.join('%r (U+%04X)' % (ch, ord(ch)) for ch in missing)]
    return []


def check_frozen_file(browser):
    """A file whose timestamp has stopped moving goes stale even though
    every response calls it young: the board counts how long the timestamp
    has sat unchanged, and that alone passes max_age (3 s here)."""
    failures = []
    b = Board(browser, 'index.html.tmpl', overrides={'max_age': '3'})
    b.server.set(e=entry(**{'current.dateTime.unix_epoch.raw': int(time.time())}), frozen=True)
    b.wait("document.getElementById('ro-clock').className === 'ro-panel ro-status-live'")
    b.wait("document.getElementById('ro-clock').className.indexOf('ro-status-aging') >= 0", timeout=8000)
    if b.page.evaluate(RO_TEXT, 'ro-t') != '--_-':
        failures.append('a frozen file left the temperature up: %r' % b.page.evaluate(RO_TEXT, 'ro-t'))
    b.close()
    return failures


LIVE = "document.getElementById('ro-clock').className === 'ro-panel ro-status-live'"
NO_CLOCK = "document.querySelector('#ro-clk .ro-v') && document.querySelector('#ro-clk .ro-v').textContent.indexOf('NO CLOCK') >= 0"


def check_clock_pin(browser):
    """The data's age comes from current.dateTime.unix_epoch.raw, the one
    stamp the skin declares, which its unit segment pins to seconds
    whatever the report's group_time.  An entry without it, such as the
    one LoopData writes from a declaration that predates 5.3 until weewxd
    restarts, reads NO CLOCK; the bare current.dateTime.raw is not read."""
    failures = []
    b = Board(browser, 'index.html.tmpl')
    b.wait(LIVE)                                    # the pinned key: entry()'s default
    old = entry()
    old['current.dateTime.raw'] = old.pop(STAMP)    # a 5.2 declaration's entry
    b.server.set(e=old)
    b.wait(NO_CLOCK)
    if b.page.evaluate(RO_TEXT, 'ro-t') != '--_-':
        failures.append('without the stamp the temperature stayed up: %r' % b.page.evaluate(RO_TEXT, 'ro-t'))
    b.close()
    return failures


def check_readout_expiry(browser):
    """Without the password the page expires, says so, fetches nothing
    more, and a tap starts it again.  (expiration_time is in hours: 0.0006
    is about two seconds.)"""
    failures = []
    b = Board(browser, 'index.html.tmpl', overrides={'expiration_time': '0.0006'}, query='')
    b.wait("document.getElementById('ro-clock').className.indexOf('ro-status-expired') >= 0")
    if b.page.evaluate(RO_TEXT, 'ro-clk') != 'EXPIRED TAP':
        failures.append('an expired page reads %r' % b.page.evaluate(RO_TEXT, 'ro-clk'))
    polls = b.server.polls
    b.page.wait_for_timeout(2500)          # proving the ABSENCE of polls
    if b.server.polls != polls:
        failures.append('an expired page went on fetching: %d polls' % (b.server.polls - polls))
    b.page.mouse.click(300, 300)
    b.wait("document.getElementById('ro-clock').className === 'ro-panel ro-status-live'")
    b.close()
    # With the password it does not expire.
    b = Board(browser, 'index.html.tmpl', overrides={'expiration_time': '0.0006'})
    b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.trim() === '78.4'")
    b.page.wait_for_timeout(2600)          # proving the ABSENCE of expiry
    if 'expired' in b.page.evaluate("document.getElementById('ro-clock').className"):
        failures.append('a page with the keep-alive password expired')
    b.close()
    return failures


RO_FIT = """() => {
  const bad = [];
  for (const p of document.querySelectorAll('.ro-panel')) {
    const P = p.getBoundingClientRect();
    for (const c of p.querySelectorAll('.ro-n, .ro-l')) {
      const r = c.getBoundingClientRect();
      if (r.left < P.left - 1 || r.right > P.right + 1 || r.top < P.top - 1 || r.bottom > P.bottom + 1)
        bad.push(p.id);
    }
  }
  // A panel that cannot hold its cells may simply grow past the window's
  // edge, where nothing scrolls to show it: hold every panel, and the
  // footer, inside the window too.
  for (const e of document.querySelectorAll('.ro-panel, .ro-foot, .ro-title')) {
    const r = e.getBoundingClientRect();
    if (r.left < -1 || r.right > innerWidth + 1 || r.top < -1 || r.bottom > innerHeight + 1)
      bad.push((e.id || 'the footer') + ' leaves the window');
  }
  const title = document.querySelector('.ro-title');
  if (title && title.scrollHeight > title.clientHeight * 1.08)
    bad.push('the title is squeezed to ' + title.clientHeight + 'px of its ' + title.scrollHeight);
  if (document.documentElement.scrollWidth > innerWidth || document.documentElement.scrollHeight > innerHeight)
    bad.push('the page scrolls');
  return [...new Set(bad)];
}"""

# For each readout row the fit has shrunk: whether it is the LARGEST step that
# fits.  The row is set one step (0.01) larger and measured: a row that
# still fits there was shrunk further than it needed to be.  Measured here,
# independently of the page's own arithmetic.
RO_TIGHT = """() => {
  const need = row => {
    let most = 0;
    for (const p of row.querySelectorAll('.ro-panel')) {
      const cs = getComputedStyle(p);
      const iw = p.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
      const ih = p.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom);
      const cells = [...p.querySelectorAll('.ro-c')];
      let w = 0, h = 0;
      for (const c of cells) { const r = c.getBoundingClientRect(); w += r.width; h = Math.max(h, r.height); }
      w += Math.max(0, cells.length - 1) * parseFloat(cs.columnGap);
      most = Math.max(most, w / iw, h / ih);
    }
    return most;
  };
  const out = [];
  for (const row of document.querySelectorAll('.ro-row')) {
    const fit = row.style.getPropertyValue('--fit');
    if (!fit || fit === '1') continue;
    const at = need(row);
    row.style.setProperty('--fit', String(Math.round(Number(fit) * 100 + 1) / 100));
    const above = need(row);
    row.style.setProperty('--fit', fit);
    out.push([Number(fit), at, above]);
  }
  return out;
}"""

FLAP_FIT = """() => {
  const b = document.getElementById('flap-board').getBoundingClientRect();
  const f = document.getElementById('flap-foot').getBoundingClientRect();
  const t = document.getElementById('flap-title').getBoundingClientRect();
  const bad = [];
  if (b.left < 0 || b.right > innerWidth || t.top < 0 || f.bottom > innerHeight) bad.push('the board leaves the window');
  if (t.bottom > b.top + 1) bad.push('the title runs into the board');
  const te = document.getElementById('flap-title');
  // A squeezed title loses a good part of its height; a pixel or two of
  // difference is rounding.
  if (te.scrollHeight > te.clientHeight * 1.08) bad.push('the title is squeezed to ' + te.clientHeight + 'px of its ' + te.scrollHeight);
  if (document.documentElement.scrollWidth > innerWidth || document.documentElement.scrollHeight > innerHeight)
    bad.push('the page scrolls');
  return bad;
}"""


def check_long_title(browser):
    """A title far too long for one line is cut with an ellipsis; neither
    board is pushed off the screen by it."""
    failures = []
    long_title = 'The Weather Station at the End of the Very Long Road, Somewhere Rather Far Away'
    for tmpl, check, sel in (('index.html.tmpl', RO_FIT, '.ro-title'), ('splitflap.html.tmpl', FLAP_FIT, '#flap-title')):
        for size in ((1280, 800), (1024, 768)):
            b = Board(browser, tmpl, size=size, overrides={'title': long_title})
            b.page.evaluate('document.fonts.ready')
            b.page.wait_for_timeout(1500)
            for p in b.page.evaluate(check):
                failures.append('%s %dx%d, a long title: %s' % (tmpl, size[0], size[1], p))
            clipped = b.page.evaluate("(s => { const e = document.querySelector(s); return e.scrollWidth > e.clientWidth; })", sel)
            if not clipped:
                failures.append('%s %dx%d: the long title fit whole, so this checked nothing' % (tmpl, size[0], size[1]))
            b.close()
    return failures


# Run before a page's own scripts: a browser without the font loading API.
NO_FONT_API = "Object.defineProperty(document, 'fonts', {value: undefined, configurable: true});"


# Run before a page's own scripts: a browser without flex gap, which draws
# none between the readout panels' cells and reports it as "normal", which is
# not a number.
GAP_NORMAL = """(() => {
  document.addEventListener('DOMContentLoaded', () => {
    const st = document.createElement('style');
    st.textContent = '.ro-panel { gap: 0 !important; }';
    document.head.appendChild(st);
  });
  const real = window.getComputedStyle;
  window.getComputedStyle = function (el, pseudo) {
    const cs = real.call(window, el, pseudo);
    if (!el.classList || !el.classList.contains('ro-panel')) return cs;
    return new Proxy(cs, {get: (t, k) => k === 'columnGap' ? 'normal'
                                   : (typeof t[k] === 'function' ? t[k].bind(t) : t[k])});
  };
})();"""


HELD = []


def hang_analytics(handle):
    """A route handler that never answers the analytics script, as a
    tablet with no route out sees it: window load then never fires.  The
    request waits in HELD until Board.close lets it go."""
    def route(r, request):
        if 'googletagmanager' in request.url:
            HELD.append(r)
            return None
        return handle(r, request)
    return route


def check_flap_late_font(browser, font_api=True, hang=False):
    """A split-flap board whose row names are too long for the screen
    shrinks to fit -- and fits again once its font has loaded, which the
    first paint may come before.  The font is held back a second here, and
    one row name made absurdly long so the board has to shrink at all.
    Without document.fonts (font_api False) it fits again at window load,
    and with the analytics script hung (hang), so that window load never
    comes, on its timers."""
    failures = []
    texts = ct.lang_texts('en')
    texts['Texts']['BAROMETER'] = 'ATMOSPHERIC PRESSURE AT SEA LEVEL'
    real = ct.lang_texts
    ct.lang_texts = lambda lang: texts
    try:
        b = Board.__new__(Board)
        b.server = Server(ct.render('splitflap.html.tmpl', analytics=hang, overrides={'refresh_rate': '1'}))
    finally:
        ct.lang_texts = real
    plain = hang_analytics(b.server.handle) if hang else b.server.handle

    def late(route, request):
        if request.url.endswith('jost.woff2'):
            time.sleep(1.0)
        return plain(route, request)
    b.page = new_page(browser, viewport={'width': 1024, 'height': 768})
    if not font_api:
        b.page.add_init_script(NO_FONT_API)
    b.page.route('**/*', late)
    b.page.goto('http://board.test/board.html?page_update_pwd=testpwd',
                wait_until='domcontentloaded' if hang else 'load')
    if font_api:
        b.page.evaluate('document.fonts.ready')
    if hang:
        # The two-second timer, after the font's one-second hold.
        b.page.wait_for_timeout(2500)
    next_frame(b.page)
    for p in b.page.evaluate(FLAP_FIT):
        failures.append('a long row name, font late: %s' % p)
    full = b.page.evaluate("""(() => { const b = document.getElementById('flap-board').getBoundingClientRect(),
        f = document.getElementById('flap-foot').getBoundingClientRect();
        return Math.max(b.width * 1.02 / innerWidth, (b.height + f.height) * 1.04 / innerHeight); })()""")
    if full < 0.98:
        failures.append('with its font loaded late the board fills only %.3f of the screen:'
                        ' it was fitted to the fallback font and never again' % full)
    b.close()
    return failures


def check_readout_without_font_api(browser):
    """Without document.fonts the readout board still fits again once its
    fonts are in, at window load -- or on its timers, when a hung analytics
    script means window load never comes -- and ends at the fit a browser
    with the font API reaches.  The readings are too wide for the design,
    so the fit has rows to shrink."""
    failures = []
    want = None
    for font_api, hang in ((True, False), (False, False), (False, True)):
        b = Board.__new__(Board)
        b.server = Server(ct.render('index.html.tmpl', analytics=hang, overrides={'refresh_rate': '1'}))
        b.server.set(e=EXTREME)
        b.page = new_page(browser, viewport={'width': 1024, 'height': 768})
        if not font_api:
            b.page.add_init_script(NO_FONT_API)
        b.page.route('**/*', hang_analytics(b.server.handle) if hang else b.server.handle)
        b.page.goto('http://board.test/board.html?page_update_pwd=testpwd',
                    wait_until='domcontentloaded' if hang else 'load')
        b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.indexOf('112.34') >= 0")
        if want is None:
            b.page.evaluate('document.fonts.ready')
            next_frame(b.page)
            want = b.page.evaluate(FITS)
            if all(f == '1' for f in want):
                failures.append('readings too wide for the design shrank no row: the test proves nothing')
        else:
            try:
                b.wait('JSON.stringify(%s) === %s' % (FITS, json.dumps(json.dumps(want, separators=(',', ':')))),
                       timeout=5000)
            except Exception:
                failures.append('without document.fonts%s the fit ends at %s, not %s'
                                % (' or window load' if hang else '', b.page.evaluate(FITS), want))
        b.close()
    return failures


def check_readout_late_font(browser):
    """Each of the readout board's fonts held back until the board has
    painted in a fallback: once it arrives the board fits again, and ends
    where a board that had its fonts from the start does.  Bebas Neue
    sets the readings and Jost the labels; the fit measures both, so each
    is held alone.  Dutch, whose labels run longest, and readings too wide
    for the design, so the fit has rows to shrink."""
    failures = []
    ref = Board(browser, 'index.html.tmpl', size=(1024, 768), lang='nl')
    ref.server.set(e=EXTREME)
    ref.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.indexOf('112.34') >= 0")
    next_frame(ref.page)
    want = ref.page.evaluate(FITS)
    ref.close()
    for font in ('bebasneue.woff2', 'jost.woff2'):
        held = []
        b = Board.__new__(Board)
        b.server = Server(ct.render('index.html.tmpl', analytics=False, lang='nl', overrides={'refresh_rate': '1'}))
        b.server.set(e=EXTREME)
        b.page = new_page(browser, viewport={'width': 1024, 'height': 768})

        def route(r, request, handle=b.server.handle, font=font):
            if request.url.endswith(font):
                held.append(r)
                return None
            return handle(r, request)
        b.page.route('**/*', route)
        b.page.goto('http://board.test/board.html?page_update_pwd=testpwd', wait_until='domcontentloaded')
        b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.indexOf('112.34') >= 0")
        next_frame(b.page)
        early = b.page.evaluate(FITS)
        if early == want:
            failures.append('with %s held the fallback fit the board just as the font does: the test'
                            ' proves nothing' % font)
        while held:
            b.server.handle(held[0], held.pop(0).request)
        try:
            b.wait('JSON.stringify(%s) === %s' % (FITS, json.dumps(json.dumps(want, separators=(',', ':')))),
                   timeout=3000)
        except Exception:
            failures.append('%s arriving late left the fit at %s, not %s' % (font, b.page.evaluate(FITS), want))
        b.close()
    return failures


def check_font_late_without_load(browser):
    """Without document.fonts, with the analytics script hung so window
    load never comes, and each board's font held back eight seconds: the
    readout board still ends fitted to Bebas Neue, and the split-flap
    board refits to Jost once it arrives.  Both pages load together and the
    fonts are released from here, so the wait is paid once."""
    failures = []
    ref = Board(browser, 'index.html.tmpl', size=(1024, 768))
    ref.server.set(e=EXTREME)
    ref.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.indexOf('112.34') >= 0")
    next_frame(ref.page)
    want = ref.page.evaluate(FITS)
    ref.close()
    held = []

    def holding(handle, font):
        def route(r, request):
            if request.url.endswith(font):
                held.append((r, handle))
                return None
            return handle(r, request)
        return hang_analytics(route)

    ro = Board.__new__(Board)
    ro.server = Server(ct.render('index.html.tmpl', analytics=True, overrides={'refresh_rate': '1'}))
    ro.server.set(e=EXTREME)
    ro.page = new_page(browser, viewport={'width': 1024, 'height': 768})
    ro.page.add_init_script(NO_FONT_API)
    ro.page.route('**/*', holding(ro.server.handle, 'bebasneue.woff2'))
    texts = ct.lang_texts('en')
    texts['Texts']['BAROMETER'] = 'ATMOSPHERIC PRESSURE AT SEA LEVEL'
    real = ct.lang_texts
    ct.lang_texts = lambda lang: texts
    try:
        flap = Board.__new__(Board)
        flap.server = Server(ct.render('splitflap.html.tmpl', analytics=True, overrides={'refresh_rate': '1'}))
    finally:
        ct.lang_texts = real
    flap.page = new_page(browser, viewport={'width': 1024, 'height': 768})
    flap.page.add_init_script(NO_FONT_API)
    flap.page.route('**/*', holding(flap.server.handle, 'jost.woff2'))
    start = time.time()
    for b in (ro, flap):
        b.page.goto('http://board.test/board.html?page_update_pwd=testpwd', wait_until='domcontentloaded')
    # Past the old six-second timer, with the fonts still held: the readout
    # board has only the fallback font to fit, which runs wider, so its fit
    # must differ, or this test is not testing anything.
    ro.page.wait_for_timeout(max(0, 7000 - (time.time() - start) * 1000))
    early = ro.page.evaluate(FITS)
    if early == want:
        failures.append('the fallback font fit the board just as Bebas Neue does: the test proves nothing')
    ro.page.wait_for_timeout(max(0, 8000 - (time.time() - start) * 1000))
    for r, handle in held:
        handle(r, r.request)
    try:
        ro.wait('JSON.stringify(%s) === %s' % (FITS, json.dumps(json.dumps(want, separators=(',', ':')))),
                timeout=4000)
    except Exception:
        failures.append('a font arriving after eight seconds left the fit at %s, not %s'
                        % (ro.page.evaluate(FITS), want))
    try:
        flap.wait("""(() => { const b = document.getElementById('flap-board').getBoundingClientRect(),
            f = document.getElementById('flap-foot').getBoundingClientRect();
            return Math.max(b.width * 1.02 / innerWidth, (b.height + f.height) * 1.04 / innerHeight) >= 0.98; })()""",
                  timeout=4000)
    except Exception:
        failures.append('a font arriving after eight seconds: the split-flap board was never refitted to it')
    for p in flap.page.evaluate(FLAP_FIT):
        failures.append('a font arriving after eight seconds: %s' % p)
    ro.close()
    flap.close()
    return failures


def check_readout_fit_gap_normal(browser):
    """A browser that reports the panels' gap as "normal" still fits: with
    readings too wide for the design, every panel holds and some row
    shrinks."""
    failures = []
    b = Board.__new__(Board)
    b.server = Server(ct.render('index.html.tmpl', analytics=False, overrides={'refresh_rate': '1'}))
    b.server.set(e=EXTREME)
    b.page = new_page(browser, viewport={'width': 1024, 'height': 768})
    b.page.add_init_script(GAP_NORMAL)
    b.page.route('**/*', b.server.handle)
    b.page.goto('http://board.test/board.html?page_update_pwd=testpwd')
    b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.indexOf('112.34') >= 0")
    next_frame(b.page)
    fits = b.page.evaluate("[...document.querySelectorAll('.ro-row')].map(r => r.style.getPropertyValue('--fit') || '1')")
    if all(f == '1' for f in fits):
        failures.append('with the gap reported as "normal" no row shrank: %s' % fits)
    for p in b.page.evaluate(RO_FIT):
        failures.append('with the gap reported as "normal": %s overflows' % p)
    b.close()
    return failures


def check_fit(browser):
    """Both boards, at every size, with the widest readings, in English and
    in the language with the longest words.  One page per board and
    language, resized: the fit reruns when the window changes size."""
    failures = []
    for lang in ('en', 'nl'):
        ro = Board(browser, 'index.html.tmpl', size=SIZES[0], lang=lang)
        ro.server.set(e=WIDE)
        ro.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.indexOf('12.3') >= 0")
        flap = Board(browser, 'splitflap.html.tmpl', size=SIZES[0], lang=lang)
        flap.wait("document.querySelector('#flap-temp .flap')")
        for size in SIZES + UPRIGHT + [PHONE_SIDEWAYS]:
            for b in (ro, flap):
                resize(b.page, size)
            for p in ro.page.evaluate(RO_FIT):
                failures.append('readout %s %dx%d: %s overflows' % (lang, size[0], size[1], p))
            # As tall as the screen, up to a 4:3 screen's 120rem; then that
            # tall and in the middle.
            top, height, inner, rem = ro.page.evaluate(RO_PLACE)
            want = min(inner, 120 * rem)
            if abs(height - want) > 1 or abs(top - (inner - want) / 2) > 1:
                failures.append('readout %s %dx%d: the board is %.0f px tall at %.0f px, not %.0f'
                                ' at %.0f' % (lang, size[0], size[1], height, top, want, (inner - want) / 2))
            for p in flap.page.evaluate(FLAP_FIT):
                failures.append('split-flap %s %dx%d: %s' % (lang, size[0], size[1], p))
        # The fit counts the cells and nothing else: a panel with room to
        # spare is not shrunk by its hidden heading.  At 1024x768, where the
        # title's line leaves height to spare, everyday readings keep every
        # row at its full size, and so they do held upright, where the
        # board is a 4:3 screen's height.  (At 16:10 the title's line comes
        # out of the temperature row: that is its cost.)
        ro.server.set()
        ro.wait("document.querySelector('#ro-t .ro-v').textContent.indexOf('78.4') >= 0")
        for size in UPRIGHT + [(1024, 768)]:
            resize(ro.page, size)
            if lang == 'en':
                fits = ro.page.evaluate(FITS)
                if any(f != '1' for f in fits):
                    failures.append('everyday English readings shrank a row at %dx%d: %s'
                                    % (size[0], size[1], fits))
        # The case that needs the fit: at 1024x768 every panel still holds.
        ro.server.set(e=EXTREME)
        ro.wait("document.querySelector('#ro-t .ro-v').textContent.indexOf('112.34') >= 0")
        resize(ro.page, (1024, 768))
        for p in ro.page.evaluate(RO_FIT):
            failures.append('readout %s, readings too wide for the design: %s overflows' % (lang, p))
        tight = ro.page.evaluate(RO_TIGHT)
        if not tight:
            failures.append('readout %s: readings too wide for the design shrank no row' % lang)
        for fit, at, above in tight:
            if at > 1.001:
                failures.append('readout %s: a row at %.2f is %.3f full, overflowing' % (lang, fit, at))
            if above <= 1.001:
                failures.append('readout %s: a row at %.2f would still fit a step larger (%.3f full'
                                ' there): the fit shrank it further than it needed' % (lang, fit, above))
        ro.close()
        flap.close()
    return failures


# ---------------------------------------------------------------------------
# The split-flap board.

FLAP_ROW = "id => [...document.querySelectorAll('#' + id + ' .flap')].map(f => (f.getAttribute('data-ch') || ' ').charAt(0) === '>' ? '^' : (f.getAttribute('data-ch') || ' ')).join('')"
FLAP_LAMP = "id => { const l = document.getElementById(id + '-lamp'); return l.classList.contains('flap-lit') ? l.style.getPropertyValue('--flap-lamp') : '' }"


def check_flap(browser):
    failures = []
    # A US-units station, like entry()'s readings: its lamps judge mph and
    # inHg.  (check_templates.py holds the metric conversion.)
    b = Board(browser, 'splitflap.html.tmpl', unit=ct.UnitUS())
    row = lambda rid: b.page.evaluate(FLAP_ROW, rid)
    lamp = lambda rid: b.page.evaluate(FLAP_LAMP, rid)
    b.wait("document.querySelector('#flap-temp .flap') && document.querySelector('#flap-temp .flap').getAttribute('data-ch') === '7'")
    for rid, want in (('flap-time', ' 4:07:17 PM '), ('flap-temp', '78.4°  HI 81'),
                      ('flap-dew', '61.2°  RH 56'), ('flap-wind', 'NNE   4  G 9'),
                      ('flap-baro', '29.912 ^    '), ('flap-rain', '0.00 0.00/HR'),
                      ('flap-air', ' 42 GOOD    ')):
        if row(rid) != want:
            failures.append('split-flap %s reads %r, expected %r' % (rid, row(rid), want))
    for rid in ('flap-time', 'flap-wind', 'flap-baro', 'flap-rain', 'flap-air'):
        if lamp(rid):
            failures.append('the %s lamp is lit on a quiet day' % rid)
    # A storm: every lamp that should light does.
    b.server.set(e=entry(**{'10m.windGust.max.formatted': '38', '10m.windGust.max.raw': 38.0,
                            'current.barometer.formatted': '29.612', 'current.barometer.raw': 29.612,
                            'current.rainRate.formatted': '0.42', 'current.rainRate.raw': 0.42,
                            'current.pm2_5_aqi.formatted': '51', 'current.pm2_5_aqi_color.raw': 0xffff00}))
    b.wait("document.getElementById('flap-rain-lamp').classList.contains('flap-lit')")
    for rid in ('flap-wind', 'flap-baro', 'flap-rain', 'flap-air'):
        if not lamp(rid):
            failures.append('the %s lamp stayed dark in a storm' % rid)
    # The air lamp lights at 51, the first figure past good, in the level's
    # color; 50 is still good and stayed dark on the quiet day above at 42.
    if lamp('flap-air') not in ('#ffff00', 'rgb(255,255,0)'):
        failures.append('an AQI of 51 lights the air lamp %r, not the level color' % lamp('flap-air'))
    b.server.set(e=entry(**{'current.barometer.formatted': '30.312', 'current.barometer.raw': 30.312}))
    b.wait("!document.getElementById('flap-rain-lamp').classList.contains('flap-lit')")
    if lamp('flap-baro') != '#3399ff':
        failures.append('high pressure lights %r, not blue' % lamp('flap-baro'))
    # 50 is still good: the air lamp goes dark again.
    b.server.set(e=entry(**{'current.pm2_5_aqi.formatted': '50'}))
    b.wait("(%s)('flap-air').indexOf(' 50 ') === 0" % FLAP_ROW)
    if lamp('flap-air'):
        failures.append('an AQI of 50, still good, lights the air lamp %r' % lamp('flap-air'))
    # Not-a-number is missing: an N/A high reads ??, and a trend code that
    # is not a number puts no arrow on the row.
    b.server.set(e=entry(**{'day.outTemp.max.formatted': 'N/A', 'trend.barometer.code': 'x'}))
    b.wait("[...document.querySelectorAll('#flap-temp .flap')].slice(-2).every(f => f.getAttribute('data-ch') === '?')")
    b.page.wait_for_timeout(700)           # the flaps finish turning
    if not row('flap-temp').endswith('HI ??'):
        failures.append('an N/A high reads %r' % row('flap-temp'))
    if '^' in row('flap-baro'):
        failures.append('a trend code that is not a number put an arrow on %r' % row('flap-baro'))
    # Old data: question marks, a blank flap where each decimal point was.
    b.server.set(age=47)
    b.wait("document.getElementById('flap-time-lamp').classList.contains('flap-lit')")
    b.page.wait_for_timeout(800)           # the flaps finish turning
    for rid, want in (('flap-time', '   47 S AGO '), ('flap-temp', '?? ?°  HI ??'),
                      ('flap-baro', '?? ???      '), ('flap-rain', '? ?? ? ??/HR')):
        if row(rid) != want:
            failures.append('old %s reads %r, expected %r' % (rid, row(rid), want))
    if lamp('flap-time') != '#f2a01f':
        failures.append('47 s old lights the time lamp %r, not amber' % lamp('flap-time'))
    # Calm and dry by what is SHOWN: a raw wind of 0.00009 shows as 0, a raw
    # rate of 0.0000001 as 0.00, and neither may claim wind or rain (a real
    # simulator's calm reads exactly so).
    b.server.set(e=entry(**{'current.windSpeed.formatted': '0', 'current.windSpeed.raw': 9.1e-05,
                            'current.rainRate.formatted': '0.00', 'current.rainRate.raw': 1e-07}))
    b.wait("document.getElementById('flap-wind').textContent.indexOf('C') >= 0"
           " || [...document.querySelectorAll('#flap-wind .flap')].some(f => f.getAttribute('data-ch') === 'C')")
    b.page.wait_for_timeout(700)           # the flaps finish turning
    if not row('flap-wind').startswith('CALM'):
        failures.append('a 0 wind reads %r, not CALM' % row('flap-wind'))
    if lamp('flap-rain'):
        failures.append('the rain lamp lit over a rate that shows 0.00')
    # No gusts reported: the gust flap shows the top wind speed, and it
    # lights the gust lamp like a gust would.
    gustless = entry(**{'10m.windSpeed.max.formatted': '45'})   # over 25 mph
    del gustless['10m.windGust.max.formatted']
    b.server.set(e=gustless)
    b.wait("document.getElementById('flap-wind-lamp').classList.contains('flap-lit')")
    b.page.wait_for_timeout(700)           # the flaps finish turning
    if not row('flap-wind').endswith('G 45'):
        failures.append('with no gusts reported the wind row reads %r' % row('flap-wind'))
    # A day's total too long to leave the rate room shows alone, never
    # running off the row with the rate's unit.
    b.server.set(e=entry(**{'day.rain.sum.formatted': '10234.56', 'current.rainRate.formatted': '1234.56'}))
    b.wait("[...document.querySelectorAll('#flap-rain .flap')].map(f => f.getAttribute('data-ch')).join('').indexOf('10234.56') === 0")
    b.page.wait_for_timeout(700)           # the flaps finish turning
    if row('flap-rain') != '10234.56    ':
        failures.append('a rain total with no room for the rate reads %r' % row('flap-rain'))
    b.server.set(mode='status', status=404)
    b.wait("document.getElementById('flap-time-lamp').style.getPropertyValue('--flap-lamp') === '#ff3b30'")
    b.close()
    return failures


def check_readout_date(browser):
    """The date under the clock is the station's, named in the page's
    language: Spanish, whose dates run widest, on the narrowest screen,
    fits; a tablet eleven hours behind UTC shows the station's date, not
    the day before, even in a browser that ignores the time zone option;
    and with no date, or one that is not a date, the label is a blank that
    keeps its height."""
    failures = []
    date = "document.getElementById('ro-date').textContent"
    b = Board(browser, 'index.html.tmpl', size=(1024, 768), lang='es', timezone='Pacific/Pago_Pago')
    b.wait("document.getElementById('ro-date').textContent.length > 1")
    if b.page.evaluate(date) != 'miércoles, 23 de septiembre':
        failures.append('the Spanish date on a tablet at UTC-11 reads %r' % b.page.evaluate(date))
    next_frame(b.page)
    for p in b.page.evaluate(RO_FIT):
        failures.append('with the widest Spanish date, %s overflows' % p)
    height = b.page.evaluate("document.getElementById('ro-date').getBoundingClientRect().height")
    # A browser that ignores toLocaleDateString's language and options
    # names the date in the tablet's own zone, eleven hours behind UTC here:
    # it must still be the station's day.
    b.page.evaluate("""() => { const plain = Date.prototype.toLocaleDateString;
        Date.prototype.toLocaleDateString = function () { return plain.call(this, 'en-US'); }; }""")
    b.server.set(e=entry(**{'current.dateTime.format("%Y-%m-%d")': '2026-09-24'}))
    b.wait("document.getElementById('ro-date').textContent.indexOf('2026') >= 0")
    if b.page.evaluate(date) != '9/24/2026':
        failures.append('a browser that ignores the time zone option names 2026-09-24 %r' % b.page.evaluate(date))
    for bad in ('', 'soon'):
        b.server.set(e=entry(**{'current.dateTime.format("%Y-%m-%d")': bad}))
        b.wait("document.getElementById('ro-date').textContent.length <= 1")
        if b.page.evaluate(date) != '\u00a0':
            failures.append('with the date %r the label reads %r, not a blank' % (bad, b.page.evaluate(date)))
        if abs(b.page.evaluate("document.getElementById('ro-date').getBoundingClientRect().height") - height) > .5:
            failures.append('with the date %r the label changes height' % bad)
    b.close()
    return failures


def check_languages(browser):
    """A 24 hour language shows the station's time as it came, and a Danish
    status line draws its letters."""
    failures = []
    b = Board(browser, 'index.html.tmpl', lang='da')
    b.wait("document.querySelector('#ro-clk .ro-v') && document.querySelector('#ro-clk .ro-v').textContent.trim() === '16:07:17'")
    b.server.set(age=47)
    b.wait("document.getElementById('ro-clock').className.indexOf('aging') >= 0")
    if b.page.evaluate(RO_TEXT, 'ro-clk') != '47 S SIDEN':
        failures.append('Danish 47 s old reads %r' % b.page.evaluate(RO_TEXT, 'ro-clk'))
    b.close()
    b = Board(browser, 'index.html.tmpl', overrides={'clock_format': '24'})
    b.wait("document.querySelector('#ro-clk .ro-v') && document.querySelector('#ro-clk .ro-v').textContent.trim() === '16:07:17'")
    b.close()
    return failures


def check_errors_reach_the_browser(browser):
    """A painter that throws leaves the board polling, and its error still
    reaches the browser.  And a font already in hand when the page is read
    -- its promise settles before the cells or the painter exist -- paints
    nothing early, so it throws nothing."""
    failures = []
    b = Board(browser, 'index.html.tmpl')
    b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.trim() === '78.4'")
    b.page.evaluate("() => { window.boardPaint = function () { throw new Error('planted painter fault'); }; }")
    # Two in a row: each poll paints, so the second proves the polling
    # went on after the first throw.
    for n in (1, 2):
        try:
            err = b.page.wait_for_event('pageerror', timeout=4000)
        except Exception:
            failures.append('a painter that threw left no error in the browser (poll %d after the fault)' % n)
            break
        if 'planted painter fault' not in str(err):
            failures.append('a painter that threw surfaced as %r' % str(err))
    b.close()
    PAGE_ERRORS[:] = [e for e in PAGE_ERRORS if 'planted painter fault' not in e]
    # The font settled before the page is read past readout.inc.  The
    # stub's own callback runs first and records when it ran: were that
    # not while the page is still loading, this would test nothing.
    b = Board.__new__(Board)
    b.server = Server(ct.render('index.html.tmpl', analytics=False, overrides={'refresh_rate': '1'}))
    b.page = new_page(browser, viewport={'width': 1280, 'height': 800})
    b.page.add_init_script("""document.fonts.load = function () {
        return Promise.resolve([]).then(r => { window.fontSettled = document.readyState; return r; }); };""")
    b.page.route('**/*', b.server.handle)
    b.page.goto('http://board.test/board.html?page_update_pwd=testpwd')
    b.wait("document.querySelector('#ro-t .ro-v') && document.querySelector('#ro-t .ro-v').textContent.trim() === '78.4'")
    if b.page.evaluate('window.fontSettled') != 'loading':
        failures.append('the stubbed font settled at readyState %r, not while loading: this tests nothing'
                        % b.page.evaluate('window.fontSettled'))
    b.close()
    return failures


def check_resize_coalesced(browser):
    """A burst of resizes -- a window's edge dragged -- refits each board
    at the first and once more after the last, not at every one."""
    failures = []
    burst = "() => { for (let i = 0; i < 50; i++) window.dispatchEvent(new Event('resize')); }"
    for tmpl, fit, counted in (('index.html.tmpl', 'roFit', 'true'),
                               ('splitflap.html.tmpl', 'flapFit', 'force === true')):
        b = Board(browser, tmpl)
        b.wait("document.querySelector('.ro-v, .flap[data-ch]')")
        b.page.evaluate('document.fonts.ready')
        b.page.evaluate("""(() => { window.fits = 0; const real = window.%s;
            window.%s = function (force) { if (%s) window.fits++; return real.apply(this, arguments); }; })()"""
                        % (fit, fit, counted))
        b.page.evaluate(burst)
        if b.page.evaluate('fits') != 1:
            failures.append('%s: 50 resizes refit it %d times at once, not 1' % (tmpl, b.page.evaluate('fits')))
        try:
            b.wait('resizeTimer === null && fits >= 2', timeout=2000)
        except Exception:
            failures.append('%s: after 50 resizes it never refit a second time (%d)' % (tmpl, b.page.evaluate('fits')))
        b.close()
    return failures


# ---------------------------------------------------------------------------
# The poll's schedule: learned from the station's writes, kept through every
# event a page meets.

# How long after its stamp each record is written, in ms: 120 writes in a
# row from an hour on an Advantage console, the slowest of the hour (2557)
# among them, used in turn.
WRITE_DELAYS = [488, 432, 1143, 1088, 904, 565, 1117, 1112, 1147, 625, 1152, 1159, 565, 693, 860,
                1200, 798, 614, 1262, 885, 1112, 495, 1094, 589, 868, 889, 999, 798, 1317, 891,
                841, 1096, 1470, 1039, 553, 1345, 1498, 1090, 601, 872, 2557, 1389, 654, 1230, 757,
                634, 552, 1302, 537, 697, 723, 546, 570, 553, 612, 621, 546, 622, 634, 620,
                619, 1317, 694, 482, 674, 713, 686, 560, 724, 765, 726, 728, 778, 765, 799,
                791, 1608, 802, 545, 857, 590, 842, 824, 886, 491, 872, 910, 556, 928, 544,
                918, 500, 1158, 820, 867, 670, 990, 755, 990, 698, 604, 597, 1029, 779, 824,
                472, 1122, 1490, 1151, 864, 1006, 555, 1119, 1443, 847, 812, 1198, 1167, 749, 870]

# The page's clock at load: 800 ms after an even-second stamp, a phase at
# which a fixed two-second poll skips about one record in four of these.
POLL_T0 = 1790000000800

# Run before the page's own scripts.  XMLHttpRequest is wrapped so the
# test sees the page's side of every loop-data.txt fetch: each send
# carries the page's performance.now() in a header (the station is dated
# by it, so a step of the wall clock moves the tablet and not the
# station), and the wrapper counts requests from send to their own
# loadend.  It can throw from one send, or withhold one request's events
# from the page (a lost callback) and deliver them later.  document.hidden
# is the test's to set.
POLL_WRAP = r"""(() => {
  const P = window.__poll = {inFlight: 0, maxInFlight: 0, sends: [], hidden: false,
                             withhold: false, held: [], throwNext: false};
  Object.defineProperty(Document.prototype, 'hidden', {configurable: true, get() { return P.hidden; }});
  Object.defineProperty(Document.prototype, 'visibilityState', {configurable: true,
    get() { return P.hidden ? 'hidden' : 'visible'; }});
  const X = window.XMLHttpRequest;
  class W extends X {
    open(m, u, a) { this.__loop = String(u).indexOf('loop-data.txt') >= 0; return super.open(m, u, a !== false); }
    send(b) {
      if (!this.__loop) return super.send(b);
      if (P.throwNext) { P.throwNext = false; throw new Error('the test: this send throws'); }
      const t = performance.now();
      this.setRequestHeader('X-Sent', String(t));
      P.sends.push(t);
      P.inFlight++;
      P.maxInFlight = Math.max(P.maxInFlight, P.inFlight);
      let done = false;
      this.addEventListener('loadend', () => { if (!done) { done = true; P.inFlight--; } });
      if (P.withhold) {
        P.withhold = false;
        P.held.push({xhr: this, load: this.onload, loadend: this.onloadend});
        this.onload = this.onerror = this.ontimeout = this.onloadend = null;
      }
      return super.send(b);
    }
  }
  window.XMLHttpRequest = W;
  P.deliver = () => { const w = P.held.shift(); w.load.call(w.xhr); w.loadend.call(w.xhr); };
})();"""

POLL_STATE = """() => ({tick: performance.now(), wall: Date.now(), started: started, expired: pageTimedOut,
  state: poll.state, suspended: poll.suspended, K: poll.K, due: poll.due, step: poll.step,
  freeWait: poll.freeWait, counts: Object.assign({}, poll.counts),
  cur: cur !== null, timer: timer !== null, timerMono: timerMono, timerAt: timerAt,
  inFlight: __poll.inFlight, maxInFlight: __poll.maxInFlight, sends: __poll.sends.length,
  withheld: __poll.held.length})"""


class PollRig:
    """The readout board at refresh_rate 2 under a PAUSED fake clock, against
    a station the test runs: a record every two seconds on the even second,
    each written WRITE_DELAYS after its stamp.  The clock is installed and
    paused before the page loads, and moved only by run(): to the page's
    next fetch timer, or at most cap ms, so each answer is handled on the
    tick its fetch was sent (run_for handles an answer only at the end of
    its window).  After every move the chain's invariant is checked: while
    the page is started and not expired, exactly one of a fetch in flight
    or the fetch timer."""
    def __init__(self, browser, overrides=None, query='?page_update_pwd=testpwd', init=''):
        extras = {'refresh_rate': '2'}
        extras.update(overrides or {})
        self.server = Server(ct.render('index.html.tmpl', analytics=False, overrides=extras))
        self.mode = 'ok'          # or 'abort', or 'hold' (the route keeps the request open)
        self.held = []
        self.served = []          # (station time, stamp) of each answer, in ms
        self.offset = 0           # the station's time less the page's ticks' origin
        self.stopped = None       # no record is written stamped after this
        self.shift = 0            # the console's clock set back this far: stamps sent less it
        self.broken = []
        self.base = None          # the page's wall clock less its ticks, read after load
        self.page = new_page(browser, viewport={'width': 1280, 'height': 800})
        self.page.add_init_script(POLL_WRAP + init)
        self.page.route('**/*', self.handle)
        # Playwright's Python clock takes seconds.
        self.page.clock.install(time=POLL_T0 / 1000)
        self.page.clock.pause_at(POLL_T0 / 1000)
        self.page.goto('http://board.test/board.html' + query, wait_until='domcontentloaded')
        # The paused clock still runs startUpdating's 0 ms timer while the
        # page loads, so its fetch can arrive before the clock is read: it
        # waits in held until then.
        self.base = self.page.evaluate('Date.now() - performance.now()')
        self.release()
        self.st = self.read()
        OPEN_RIGS.append(self)

    def latest(self, t):
        """The newest record written by station time t."""
        k = int(t // 2000)
        if self.stopped is not None:
            k = min(k, self.stopped // 2000)
        for j in range(k, k - 4, -1):
            stamp = j * 2000
            if self.stopped is not None and stamp > self.stopped:
                continue
            if stamp + WRITE_DELAYS[j % len(WRITE_DELAYS)] <= t:
                return stamp
        return (k - 4) * 2000

    def handle(self, route, request):
        if not request.url.split('?')[0].endswith('/loop-data.txt'):
            return self.server.handle(route, request)
        t = float(request.headers['x-sent']) + self.offset
        if self.base is None:
            self.held.append((route, t))
            return
        t += self.base
        if self.mode == 'abort':
            return route.abort()
        if self.mode == 'hold':
            self.held.append((route, t))
            return
        self.answer(route, t)

    def answer(self, route, t):
        stamp = self.latest(t)
        self.served.append((t, stamp))
        body = {ct.REPORT_NAME: entry(**{STAMP: (stamp - self.shift) // 1000})}
        route.fulfill(body=json.dumps(body), headers={'Date': email.utils.formatdate(t / 1000, usegmt=True),
                                                       'Content-Type': 'application/json'})

    def release(self):
        while self.held:
            route, t = self.held.pop(0)
            if t < POLL_T0 / 2:
                t += self.base        # held before the page's clock was read
            try:
                self.answer(route, t)
            except Exception:
                pass                # its request was aborted: nothing to answer

    def read(self):
        """The page's state, once every request the route has answered has
        reached the page."""
        for _ in range(1500):
            st = self.page.evaluate(POLL_STATE)
            if st['inFlight'] <= len(self.held):
                return st
            time.sleep(0.002)
        raise AssertionError('an answered request never reached the page')

    def check(self, st):
        if st['started'] and not st['expired'] and int(st['cur']) + int(st['timer']) != 1:
            self.broken.append('at %.0f ms, %s' % (st['tick'], 'a fetch in flight AND a timer'
                                                   if st['cur'] else 'neither a fetch nor a timer'))

    def run(self, ms, until=None, cap=500):
        """Move the page's clock ms, stopping early once until (javascript)
        holds; the state after."""
        st = self.read()
        end = st['tick'] + ms
        while st['tick'] < end and not (until and self.page.evaluate(until)):
            d = end - st['tick']
            if st['timer']:
                d = min(d, max(0, st['timerMono'] - st['tick']))
            self.page.clock.run_for(max(1, int(min(d, cap) + 0.999)))
            st = self.read()
            self.check(st)
        self.st = st
        return st

    def kick(self, js):
        """An outside event, then the state after it."""
        self.page.evaluate(js)
        st = self.read()
        self.check(st)
        return st

    def step_clock(self, ms):
        """The tablet's wall clock stepped by ms; its ticks, and the station,
        do not move."""
        self.page.clock.set_system_time((self.page.evaluate('Date.now()') + ms) / 1000)

    def skipped(self, lo, hi):
        """Records stamped from lo to hi that no answer showed."""
        shown = set(s for t, s in self.served)
        return [s for s in range(int(lo // 2000) * 2000 + 2000, int(hi), 2000)
                if s not in shown and (self.stopped is None or s <= self.stopped)]

    def close(self):
        if self in OPEN_RIGS:
            OPEN_RIGS.remove(self)
        self.release()
        self.page.close()


SYNCED = "poll.state === 'sync'"
OPEN_RIGS = []


def poll_scenario(failures, name, fn):
    """One scenario of a poll check: an error in it is its own failure, and
    any page it left open is closed, so the next scenario still runs."""
    try:
        fn()
    except Exception as e:
        failures.append('%s: %s: %s' % (name, type(e).__name__, str(e).split('\n')[0]))
    while OPEN_RIGS:
        OPEN_RIGS.pop().close()


VISIBLE = "__poll.hidden = false; document.dispatchEvent(new Event('visibilitychange'))"


def synced_rig(browser, settle=0, **kw):
    """A rig that has learned the station, and run settle ms more."""
    r = PollRig(browser, **kw)
    st = r.run(15000, until=SYNCED)
    if st['state'] != 'sync':
        raise AssertionError('not synced 15 s after load: %s' % st['state'])
    if settle:
        r.run(settle)
    return r


def check_poll_schedule(browser):
    """The board learns the station's period and when its writes land, then
    fetches each record just after it is written: none is skipped across
    two minutes that include the hour's slowest write, at a phase where the
    old fixed poll skips one in four.  A stopped station drops it back to
    learning and then to the old poll; a clock stepped back 1.9 s costs one
    record, once; a step forward of 5 s or back of an hour relearns and
    skips nothing; a network outage fires no guard; a tablet that sleeps
    with performance.now() stopped picks up where it was, K unmoved; and a
    console whose clock is set back an hour costs one relearn, not a loop
    of them."""
    failures = []

    def steady():
        r = PollRig(browser)
        st = r.run(15000, until=SYNCED)
        if st['state'] != 'sync':
            failures.append('not synced 15 s after load: %s' % st['state'])
        t0, sends0 = st['tick'], st['sends']
        st = r.run(120000)
        lo, hi = r.served[0][1], r.latest(r.base + st['tick']) - 4000
        miss = r.skipped(lo, hi)
        if miss:
            failures.append('%d of %d records skipped, the first stamped %d s after load'
                            % (len(miss), (hi - lo) // 2000, (miss[0] - POLL_T0) // 1000))
        rate = (st['sends'] - sends0) * 60000 / (st['tick'] - t0)
        if not 30 <= rate <= 40:
            failures.append('%.1f requests a minute once synced' % rate)
        if st['counts']['g1'] or st['counts']['g2'] or st['counts']['free']:
            failures.append('a guard fired on a steady station: %s' % st['counts'])
        if st['maxInFlight'] != 1:
            failures.append('%d requests in flight at once' % st['maxInFlight'])
        failures.extend(r.broken)
    poll_scenario(failures, 'a steady station', steady)

    def stopped():
        r = synced_rig(browser)
        r.stopped = r.latest(r.base + r.st['tick'])
        st = r.run(40000, until="poll.state === 'free'")
        if st['counts']['g1'] != 1 or st['state'] != 'free':
            failures.append('a stopped station: %s, %s, not G1 then FREE' % (st['state'], st['counts']))
        n = st['sends']
        st = r.run(10000)
        if not 4 <= st['sends'] - n <= 6:
            failures.append('FREE sent %d requests in 10 s, not one every two seconds' % (st['sends'] - n))
        failures.extend(r.broken)
    poll_scenario(failures, 'a stopped station', stopped)

    # Back 1.9 s: past what the rig's K (about 0.8 s) absorbs and short of
    # the two steps G2 needs, so the late rule's single lost record.
    # Forward 5 s and back an hour: one guard, a relearn, nothing lost.
    def stepped(jump):
        r = synced_rig(browser, 20000)
        lo, c0 = r.latest(r.base + r.st['tick']), r.st['counts']
        r.step_clock(jump)
        st = r.run(40000)
        miss = r.skipped(lo, r.latest(r.base + st['tick']) - 4000)
        c = st['counts']
        guards = c['g1'] + c['g2'] - c0['g1'] - c0['g2']
        if jump == -1900 and (len(miss) != 1 or c['late'] != 1 or guards):
            failures.append('the clock stepped back 1.9 s: %d skipped, %s; want one, by the late rule'
                            % (len(miss), c))
        if jump != -1900 and (miss or guards != 1 or st['state'] != 'sync'):
            failures.append('the clock stepped %+d s: %d skipped, %s, %s; want one guard, a relearn,'
                            ' none skipped' % (jump // 1000, len(miss), c, st['state']))
        failures.extend(r.broken)
    for jump in (-1900, 5000, -3600000):
        poll_scenario(failures, 'the clock stepped %+d ms' % jump, lambda: stepped(jump))

    def outage():
        r = synced_rig(browser, 20000)
        c0 = r.st['counts']
        r.mode = 'abort'
        r.run(5000)
        r.mode = 'ok'
        back = r.latest(r.base + r.st['tick'])
        st = r.run(30000)
        c = st['counts']
        if (c['g1'], c['g2'], c['late']) != (c0['g1'], c0['g2'], c0['late']) or st['state'] != 'sync':
            failures.append('a 5 s outage: %s -> %s, %s' % (c0, c, st['state']))
        miss = r.skipped(back + 2000, r.latest(r.base + st['tick']) - 4000)
        if miss:
            failures.append('after the outage, %d records skipped' % len(miss))
        failures.extend(r.broken)
    poll_scenario(failures, 'a 5 s outage', outage)

    # Ten minutes asleep with performance.now() stopped: the wall clock and
    # the station move on, the page's ticks do not.
    def sleep():
        r = synced_rig(browser, 20000)
        c0, k0 = r.st['counts'], r.st['K']
        r.step_clock(600000)
        r.offset += 600000
        back = r.latest(r.base + r.st['tick'] + r.offset)
        st = r.run(30000)
        c = st['counts']
        if (c['late'], c['g1'], c['g2']) != (c0['late'], c0['g1'], c0['g2']) or abs(st['K'] - k0) > 400:
            failures.append('a ten-minute sleep: %s -> %s, K %d -> %d' % (c0, c, k0, st['K']))
        miss = r.skipped(back, r.latest(r.base + st['tick'] + r.offset) - 4000)
        if miss:
            failures.append('after the sleep, %d records skipped' % len(miss))
        failures.extend(r.broken)
    poll_scenario(failures, 'a ten-minute sleep', sleep)

    # The console's clock set back an hour (a reset by hand, or another
    # console): its stamps drop an hour and go on from there.  A stall, one
    # relearn, and the schedule follows the new stamps -- not a loop of
    # relearns, each planning from the old, newer stamp.
    def set_back():
        r = synced_rig(browser, 20000)
        c0 = r.st['counts']
        r.shift = 3600000
        st = r.run(30000)
        n, t0 = st['sends'], st['tick']
        st = r.run(30000)
        c = st['counts']
        rate = (st['sends'] - n) * 60000 / (st['tick'] - t0)
        if c['learn'] - c0['learn'] != 1 or st['state'] != 'sync' or rate > 40:
            failures.append('the console set back an hour: %s -> %s, %s, %.1f requests a minute after'
                            % (c0, c, st['state'], rate))
        failures.extend(r.broken)
    poll_scenario(failures, "the console's clock set back an hour", set_back)
    return failures


def check_poll_lifecycle(browser):
    """The chain -- one fetch in flight or one timer pending, never both,
    never neither -- through every event a page meets: expiry with a fetch
    in flight and the tap after it, a tap before the due, kicks that must
    not fetch and kicks that must, a hidden page (learning waits for it to
    be shown, and counts no failure), a prerendered start, a page back from
    the back-forward cache, a lost callback whose answer turns up late, and
    a send that throws."""
    failures = []

    # Expiry (0.008 h, about 29 s) with a fetch held open: its answer,
    # arriving after, arms nothing, and nothing is fetched while expired,
    # visibilitychange or not; a tap starts it again.  The next expiry,
    # tapped at once and before the due: the chain goes on at the due, not
    # with a fetch now.
    def expiry():
        r = PollRig(browser, overrides={'expiration_time': '0.008'}, query='')
        r.run(27000)
        r.mode = 'hold'
        st = r.run(5000, until='pageTimedOut')
        if not st['expired'] or not r.held:
            failures.append('expiry did not land with a fetch held (%s, %d held)' % (st['expired'], len(r.held)))
        r.mode = 'ok'
        r.release()
        st = r.read()
        if st['timer'] or st['cur']:
            failures.append('an answer after expiry armed the chain (timer %s, fetch %s)'
                            % (st['timer'], st['cur']))
        n = st['sends']
        r.kick(VISIBLE)
        st = r.run(5000)
        if st['sends'] != n:
            failures.append('an expired page fetched %d times' % (st['sends'] - n))
        r.page.mouse.click(300, 300)
        st = r.run(15000)
        if st['sends'] == n or st['state'] != 'sync' or st['expired']:
            failures.append('after the tap: %d fetches, %s' % (st['sends'] - n, st['state']))
        st = r.run(40000, until='pageTimedOut')
        if not st['expired'] or st['state'] != 'sync':
            failures.append('the second expiry: %s, %s' % (st['expired'], st['state']))
        elif st['due'] <= st['wall']:
            failures.append('the second expiry came after the due: this checks nothing')
        else:
            r.page.mouse.click(300, 300)
            st = r.read()
            if not st['timer'] or abs(st['timerAt'] - st['due']) > 1:
                failures.append('a tap before the due armed %s ms from now, not the due (%d)'
                                % (st['timerAt'] - st['wall'] if st['timer'] else 'nothing',
                                   st['due'] - st['wall']))
        failures.extend(r.broken)
    poll_scenario(failures, 'expiry', expiry)

    # Kicks.  With a fetch in flight, or a timer for a due still ahead: no
    # fetch.  With the timer's time passed by the wall clock: one at once.
    def kicks():
        r = synced_rig(browser)
        r.mode = 'hold'
        r.run(3000, until='cur !== null')
        n = r.read()['sends']
        r.kick(VISIBLE)
        st = r.run(1)
        if st['sends'] != n:
            failures.append('a kick with a fetch in flight sent another')
        r.mode = 'ok'
        r.release()
        st = r.run(3000, until='timer !== null && timerAt > Date.now() + 300')
        n, at = st['sends'], st['timerAt']
        st = r.kick(VISIBLE)
        if st['sends'] != n or st['timerAt'] != at:
            failures.append('a kick before the due moved the timer or fetched')
        r.step_clock(2600)
        r.kick(VISIBLE)
        st = r.run(1)
        if st['sends'] != n + 1:
            failures.append('a kick with the timer overdue by the wall clock sent %d, not one'
                            % (st['sends'] - n))
        failures.extend(r.broken)
    poll_scenario(failures, 'kicks', kicks)

    # A station that never moves: LEARN, then FREE, where a kick fetches at
    # once.
    def never_moves():
        r = PollRig(browser)
        r.stopped = POLL_T0 - 10000
        st = r.run(30000, until="poll.state === 'free'")
        if st['state'] != 'free':
            failures.append('a station that never moves: %s, not FREE' % st['state'])
        st = r.run(500)
        n = st['sends']
        r.kick(VISIBLE)
        st = r.run(1)
        if st['sends'] != n + 1:
            failures.append('a kick in FREE sent %d, not one' % (st['sends'] - n))
        failures.extend(r.broken)
    poll_scenario(failures, 'a station that never moves', never_moves)

    # Hidden from the start, as a prerendered page is, with a pageshow
    # (which kicks) sent before startUpdating: no second request as the
    # page loads; learning waits, counting no failure, until the page is shown.
    def hidden():
        r = PollRig(browser, init="__poll.hidden = true; document.addEventListener('DOMContentLoaded',"
                                  " () => window.dispatchEvent(new PageTransitionEvent('pageshow')));")
        # startUpdating's own fetch, on its 0 ms timer, may or may not have
        # gone yet: never two.
        n = r.read()['sends']
        if n > 1:
            failures.append('%d requests as the page loaded, not startUpdating\'s one' % n)
        st = r.run(30000)
        if st['state'] != 'learn' or not st['suspended'] or st['counts']['free'] or st['freeWait'] != 60000:
            failures.append('hidden for 30 s: %s, suspended %s, %s, FREE wait %d'
                            % (st['state'], st['suspended'], st['counts'], st['freeWait']))
        n = st['sends']
        st = r.run(10000)
        if not 4 <= st['sends'] - n <= 6:
            failures.append('hidden, %d requests in 10 s, not one every two seconds' % (st['sends'] - n))
        r.kick(VISIBLE)
        st = r.run(15000, until=SYNCED)
        if st['state'] != 'sync':
            failures.append('shown, it did not sync in 15 s: %s' % st['state'])
        if st['maxInFlight'] != 1:
            failures.append('%d requests in flight at once' % st['maxInFlight'])
        failures.extend(r.broken)
    poll_scenario(failures, 'a hidden page', hidden)

    # Back from the back-forward cache with a fetch in flight: it is
    # abandoned and replaced, and its answer, released after, is ignored.
    def pageshow():
        r = synced_rig(browser)
        r.mode = 'hold'
        r.run(3000, until='cur !== null')
        n = r.read()['sends']
        r.mode = 'ok'
        r.kick("window.dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")
        st = r.run(1)
        if st['sends'] != n + 1:
            failures.append('pageshow from the cache sent %d, not one' % (st['sends'] - n))
        r.release()
        st = r.run(10000)
        if st['maxInFlight'] != 1 or st['state'] != 'sync':
            failures.append('after pageshow: %d in flight at once, %s' % (st['maxInFlight'], st['state']))
        failures.extend(r.broken)
    poll_scenario(failures, 'pageshow from the cache', pageshow)

    # A lost callback: one request's events never reach the page.  The
    # heartbeat abandons it 3.6 to 5.6 s after its send and the chain goes
    # on.  Then the replacement is held open and the lost answer delivered:
    # it is ignored, and no second request goes out in the 3 s after: long
    # enough for any timer a stray chain set (the next due still ahead, at
    # most a step) to fire, and short of the 3.6 s after which the
    # heartbeat rightly abandons the held replacement too.  (Short in real
    # time as well, against its real 1800 ms timeout.)
    def lost():
        r = synced_rig(browser)
        r.page.evaluate('__poll.withhold = true')
        r.run(3000, until='__poll.held.length === 1')
        t0 = r.page.evaluate('__poll.sends[__poll.sends.length - 1]')
        n = r.read()['sends']
        r.mode = 'hold'
        r.run(8000, until='__poll.sends.length > %d' % n)
        t1 = r.page.evaluate('__poll.sends[__poll.sends.length - 1]')
        if t1 == t0:
            failures.append('a lost callback was never replaced')
        elif not 3600 < t1 - t0 <= 5601:
            failures.append('a lost callback was replaced %.0f ms after its send, not 3.6 to 5.6 s' % (t1 - t0))
        n = r.read()['sends']
        r.page.evaluate('__poll.deliver()')
        st = r.run(3000)
        if st['sends'] != n or st['maxInFlight'] != 1:
            failures.append('the lost answer, delivered late, set off %d more requests (%d in flight at once)'
                            % (st['sends'] - n, st['maxInFlight']))
        r.mode = 'ok'
        r.release()
        st = r.run(10000)
        if st['state'] != 'sync':
            failures.append('after the lost callback: %s' % st['state'])
        failures.extend(r.broken)
    poll_scenario(failures, 'a lost callback', lost)

    def throws():
        r = synced_rig(browser)
        n = r.read()['sends']
        r.page.evaluate('__poll.throwNext = true')
        st = r.run(10000)
        if st['sends'] - n < 3 or st['state'] != 'sync':
            failures.append('after a send that threw: %d requests in 10 s, %s' % (st['sends'] - n, st['state']))
        failures.extend(r.broken)
    poll_scenario(failures, 'a send that throws', throws)
    return failures


def main():
    start = time.time()
    ok = True
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, fn in (('the readout board: readings, status line, missing data in pixels', check_readout),
                         ('the readout board: expiry, the tap, and the keep-alive password', check_readout_expiry),
                         ('a file that stops changing goes stale', check_frozen_file),
                         ('the age is read from the pinned clock key alone', check_clock_pin),
                         ('the split-flap board: rows, lamps, missing data, failures', check_flap),
                         ('the clock and status line in other languages', check_languages),
                         ('the date is the station\'s, in the page\'s language, and fits', check_readout_date),
                         ('Bebas Neue has every character the status line and wind use', check_font_covers),
                         ('the readout board fits again as each of its fonts arrives', check_readout_late_font),
                         ('a wider wind direction refits the board; a narrower one moves nothing', check_readout_widths),
                         ('with no Bebas Neue, each digit keeps to its own box', check_readout_no_font),
                         ('both boards fit every screen size, metric and in Dutch', check_fit),
                         ('the split-flap board refits once its font has loaded', check_flap_late_font),
                         ('without document.fonts, window load or not: the readout and split-flap refits',
                          lambda br: check_readout_without_font_api(br) + check_flap_late_font(br, font_api=False)
                          + check_flap_late_font(br, font_api=False, hang=True)),
                         ('the readout fit, in a browser that reports its gap as "normal"', check_readout_fit_gap_normal),
                         ('without document.fonts or window load, a font that arrives after eight seconds',
                          check_font_late_without_load),
                         ('a long title is cut short, and moves nothing off the screen', check_long_title),
                         ('a painter that throws is seen, and nothing paints before the page is read',
                          check_errors_reach_the_browser),
                         ('a burst of resizes refits each board twice, not at every one', check_resize_coalesced),
                         ('the poll learns the station and fetches each record just after its write',
                          check_poll_schedule),
                         ('the poll\'s chain holds through expiry, kicks, hiding, the cache, a lost callback',
                          check_poll_lifecycle)):
            t0 = time.time()
            del PAGE_ERRORS[:]
            try:
                failures = fn(browser)
            except Exception as e:
                failures = ['%s: %s' % (type(e).__name__, str(e).split('\n')[0])]
            failures += ['page error: %s' % e for e in PAGE_ERRORS]
            ok = ct.report('%s (%.1f s)' % (name, time.time() - t0), failures) and ok
        browser.close()
    print('%.1f s' % (time.time() - start))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
