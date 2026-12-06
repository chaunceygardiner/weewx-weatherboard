---
title: Upgrading
layout: default
nav_order: 3
---

# Upgrading

[weewx-weatherboard manual](https://chaunceygardiner.github.io/weewx-weatherboard/) · [weewx-weatherboard on GitHub](https://github.com/chaunceygardiner/weewx-weatherboard) · [Report an issue](https://github.com/chaunceygardiner/weewx-weatherboard/issues)

---

Upgrading is the same command as installing — the installer replaces the
skin and leaves your settings alone:

```
weectl extension install weewx-weatherboard.zip
```

Restart WeeWX afterwards.  Full steps are on the
[Installation](installation.html) page.

Because your existing configuration is preserved, an upgrade can leave new
code reading an old `weewx.conf`.  Everything below is a case where that
matters.  Read the entries newer than the version you are coming from.

{: .note }
`weectl extension install` overwrites `skins/WeatherBoard/` on every
upgrade.  Customizations belong in the report's stanza in `weewx.conf`
(`[[[Extras]]]`, `[[[Texts]]]` and `[[[Units]]]` entries survive
upgrades); edits made directly to the shipped skin files do not.

## Upgrading to 5.4

Nothing needs changing or restarting; the pages take up the change at the
next report.  The boards now fetch each loop record just after LoopData
writes it, so none is skipped.  `refresh_rate` now means about how often a
new reading shows; a value that matches your station's loop rate needs no
change.

## Upgrading to 5.3

**Restart WeeWX after upgrading.**  The timestamp the boards age the data
by is now pinned to seconds: it is declared with a unit segment,
`current.dateTime.unix_epoch.raw`, and LoopData reads a report's fields
only when weewxd starts.  Until the restart the boards read `NO CLOCK`
and show every reading as missing.

The declaration it replaces, `current.dateTime.raw`, was bare.  A bare
`.raw` on a time field follows the report's `group_time`, so a report whose
`[[[Units]]] [[[[Groups]]]]` set `group_time` to `unix_epoch_ms` or
`unix_epoch_ns` handed the boards a count a thousand or a billion times
too large.  The age by the server's clock was lost with it: a file that
kept changing read as fresh however old the server said it was, and only
a file that stopped changing went to its age.

Nothing in `weewx.conf` needs changing.

## Upgrading to 5.2.2

**Restart WeeWX after upgrading.**  On a phone or tablet held upright,
the readout board now keeps its shape and sits in the middle of the
screen.  The new stylesheet is copied to the web server only on the first
report after weewxd starts (or by a report run by hand), so until then
the board stretches down the screen as before.

Nothing in `weewx.conf` needs changing.

## Upgrading to 5.2.1

**Restart WeeWX after upgrading.**  Each board now has its own icon, for
the browser tab and a tablet's home screen, in the skin's new `icons`
folder.  The icons are copied to the web server only on the first report
after weewxd starts (or by a report run by hand), so until then the
boards show no icon of their own.

Nothing in `weewx.conf` needs changing.  An upgrade leaves behind the one
icon both boards shared, `favicon.ico` and `apple-touch-icon-180x180.png`,
in `skins/WeatherBoard/` and in the board's web directory.  Delete them
whenever it suits you, or leave them; nothing reads them.  A board
already added to a tablet's home screen keeps the old icon until it is
removed and added again.

## Upgrading to 5.2

**Restart WeeWX after upgrading.**  The date under the readout board's
clock comes from a field LoopData reads only when weewxd starts, so it
stays blank until the restart.  Running a report by hand copies the new
stylesheet but does not start the date.

Nothing in `weewx.conf` needs changing, unless its stanza overrides the
skin's `clock` fields group: see
[The date under the clock is blank](troubleshooting.html#the-date-under-the-clock-is-blank).

## Upgrading to 5.1.1

**Restart WeeWX after upgrading.**  The readout board's readings are now
set in Bebas Neue, and the new stylesheet and font are copied to the web
server only on the first report after weewxd starts.  Until you restart,
the board is drawn with 5.1's stylesheet, in League Gothic.

Nothing in `weewx.conf` needs changing.  An upgrade leaves behind the
`fonts/leaguegothic` folder 5.1 installed, in `skins/WeatherBoard/` and in
the board's web directory.  Delete it whenever it suits you, or leave it;
nothing reads it.

## Upgrading to 5.1

**Restart WeeWX after upgrading.**  `index.html` is now the readout board,
set in League Gothic, and it needs 5.1's stylesheet and the new font.
Both are copied to the web server only on the first report after weewxd
starts, so until you restart, the new page is served with 5.0's
stylesheet and draws without its layout.

Nothing in `weewx.conf` needs changing.  An upgrade leaves behind two
things 5.0 installed and 5.1 does not use: the `fonts/lcdmono2ultra`
folder, in `skins/WeatherBoard/` and in the board's web directory, and
`skins/WeatherBoard/led.inc`.  Delete them whenever it suits you, or
leave them; nothing reads them.

## Upgrading to 5.0

**WeeWX 5.2 or later is now required**, and the installer refuses to run
on anything older.  A station staying on WeeWX 4, or on 5.0 or 5.1, can
stay on WeatherBoard 4.2, which goes on working with LoopData 7.

The board is new: a board of tall figures at `index.html` (the LED board
in 5.0, the readout board since 5.1), and a
split-flap departure board beside it at `splitflap.html`.  A tablet
already pointed at the board shows the readout board after the upgrade;
point it at
`splitflap.html` instead if you prefer that one.  See
[Reading the board](reading-the-board.html).

**Restart WeeWX after upgrading.**  The board reads different fields from
`loop-data.txt` than 4.2 did — the humidity, feels like and solar
radiation it now shows, the clock as digits, and every reading without
its unit — and LoopData reads a report's field list only when weewxd
starts.  Until the restart the new page shows most readings, and the
clock, as missing.  The new stylesheet and the
fonts reach the web server on the first report after the restart as well.

**Settings that are no longer read.**  Nothing breaks if they stay, and
each can be deleted from `[[[Extras]]]`:

* `subtitle` and `logo`: the boards have no title band.
* **`title` and `meta_title` are still read,** but the title is now one
  line across the top of the board, and it defaults to the station's
  location.  Earlier installers wrote an Acme Weather placeholder into
  both; a station still carrying it gets its location instead.  See
  [`title`](configuration.html#title).
* `clock_max_age`: the clock no longer outlives the readings.  At
  [`max_age`](configuration.html#max_age) it gives way to the data's age,
  at the moment the readings are shown as missing.

**Air quality, UV and solar radiation now show themselves.**  Each has a
setting, `show_aqi`, `show_uv` and `show_radiation`, defaulting to `auto`:
the reading shows when the station's current record carries it.
`show_purple` is still honored while `show_aqi` is `auto` — which matters
in one case.  A station configured under 4.0 or 4.1 was written
`show_purple = False` live; if that station has an air quality sensor,
the index now stays off until you delete that line or set
`show_aqi = true`.  See
[`show_uv`, `show_radiation`, `show_aqi`](configuration.html#show_uv-show_radiation-show_aqi).

**Missing data looks different.**  The readout board shows a dash for
each missing digit, the split-flap board shows question marks,
and the clock says how old the data is or names the failure — the codes
the live label used to show, `HTTP 404`, `BAD DATA`, `NO ENTRY`,
`BAD URL`, and `NO CONNECT` for a failure that has no code of its own.
See [When data goes missing](missing-data.html).

**An expired page reads `EXPIRED TAP`,** and a tap anywhere starts it
again, where 4.2 showed `Expired` and waited for a click on the clock.

**The clock is set by the board.**  It arrives as the station's time in
digits and is laid out 12 or 24 hour by the report's language, or by the
new [`clock_format`](configuration.html#clock_format).  The locale in
weewxd's environment no longer changes it, and a locale that put a
timezone in the time no longer runs it onto two lines.

**The board can be translated.**  Nothing changes unless you set the
report's `lang` — see [Languages](configuration.html#languages).  The
`[[[Labels]]]` a stanza may carry from an earlier release are no longer
read; the boards' wording is in the language files.

## Upgrading to 4.2

Nothing is required, and nothing on a working board changes.  One entry
here, and only because it is a case of new code reading an old
`weewx.conf`.

**If your `loop_data_file` is present but empty**, it now means the
default — `../loopdata/loop-data.txt`, what the skin itself ships — rather
than the page.  An empty setting used to make the board fetch its own HTML
and sit on `BAD DATA` for ever.

An expired board also now says `Expired` the moment it stops polling,
rather than at what would have been its next poll, and stops fetching
anything at all until it is clicked.  Neither needs anything from you.

## Upgrading to 4.1

**LoopData 7.0 or later is now required, and must be installed first.**
The installer checks for it and refuses to run if LoopData is absent, or
older — naming the version it found.  Restart WeeWX after installing,
as always; that restart matters more than it used to (below).

Since LoopData 7.0 a report declares the fields it needs in its own skin,
and LoopData writes them into `loop-data.txt` under the report's name, in
that report's own units and formats.  The board now does exactly that:
`skins/WeatherBoard/skin.conf` declares every field the page reads, and
the page takes the `WeatherBoardReport` entry out of the file rather than
the flat keys the station-wide `[LoopData] [[Include]] fields` line
produces.  The declaration ships with the skin, so there is nothing for
you to edit.

**Your `fields` line is left alone.**  4.0's installer added the board's
fields to `[LoopData] [[Include]] fields`; 4.1's does not touch that line
at all.  LoopData 7.0 deprecates it and warns at startup while it is
present, and a later LoopData release removes it, along with
`target_report`.  Do not edit it by hand in the meantime — other pages may
still read it — and do not worry about the warning: it is LoopData's to
resolve.

**The live numbers are now formatted by the WeatherBoard report itself.**
Before 7.0 LoopData rendered every field through the one report named by
its `target_report`, so the `[[[Units]]] [[[[StringFormats]]]]` entries
the installer has always put in the WeatherBoard stanza — `%.0f` for wind
speeds, `%.1f` for temperatures — applied only to the values the page
rendered at generation time, not to the ones that replaced them two
seconds later.  Now they apply to both, and so does the report's unit
system.  If your `target_report` rendered in the same units and formats
as the WeatherBoard report, nothing changes on screen; if it did not, the
board now shows its own — see
[Units and number formats](configuration.html#units-and-number-formats).

**The restart.**  LoopData reads each report's declaration when weewxd
starts.  The report engine reads the skin afresh every cycle, so after
installing 4.1 it builds the new page while the LoopData service inside
weewxd is still running on what it read at startup — and that page reads
`NO ENTRY`, with `restart WeeWX` in the corner, until you do.

## Upgrading to 4.0.1

Nothing is required of you.  One thing changes for a board whose
`expiration_time` is above about 596 hours: 4.0 silently wrapped such a
value (8760 came out near seventeen days), and 4.0.1 clamps it to 596
hours, so that board now runs longer between expiries, not shorter.

A board with no Google Analytics id configured no longer loads Google's tag
loader at all.  4.0 and earlier tested for the setting's presence, and the
installer ships it as an empty string, so every page load of an unconfigured
board fetched the loader with an empty id.  And a board that set an id but left
`analytics_host` at its shipped empty value never had analytics run at all
— its `gtag` call sat behind a host check against `""` — so if that is you,
analytics start with this release.

If you installed 4.0 with `show_purple` already on, its installer added
`current.pm2_5_1m_aqi.formatted` and `current.pm2_5_1m_aqi_color.raw` to
your `[LoopData] [[Include]] fields` line.  The board now reads only the
AQI of the `pm2_5` observation the WeeWX database carries — not whatever
else a sensor's driver adds to the loop packet — so it no longer asks for
that one-minute pair.  On most stations nothing changes on screen; on one
whose driver supplies the pair, the AQI shown is `pm2_5`'s rather than the
one-minute average's.  Your `fields` line keeps the two entries — the
installer only ever adds — so delete them whenever it suits you, or leave
them; LoopData ignores names nothing reads.

Two settings behave differently at the edges.  A `page_update_pwd` with a
lone `%` in it no longer stops the page when put on the URL as typed, and
an empty `page_update_pwd` now means the default rather than "no
password" — 4.0 let every visitor's absent password match an empty one, so
no page ever expired.

## Upgrading to 4.0

**WeeWX 4.6 or later is now required.**  WeeWX 4.5 and earlier are no longer
supported, and the installer refuses to run on them.

**LoopData 6.0 or later is now required.**  The clock in the lower right
corner is no longer formatted by the browser; it is a string LoopData
renders with your report's own WeeWX formatter, which is a 6.0 feature.

**One new field is needed in `weewx.conf`:**

```
current.dateTime.format("%X")
```

4.0's installer adds it to `[LoopData] [[Include]] fields` for you, along
with any other field the board reads that your fields line happens to be
missing, so the ordinary upgrade needs no hand-editing.  (From 4.1 the
skin declares its fields instead and the line is left alone — see
[above](#upgrading-to-41).)  If your fields line does not have it — you
edited the line afterwards, or LoopData was not installed when the board
was — the corner reads `??:??:??` until it does.

Also new in 4.0, needing nothing from you:

* The clock ages out — `??:??:??` in blue, where it used to show that
  record's timestamp indefinitely — on its own `clock_max_age` Extra, two
  minutes by default.
* The readings' staleness threshold is the `max_age` Extra rather than a
  hardcoded ten seconds, and the live label changes at that same threshold,
  where its `LIVE` tier used to be a separate six seconds.
* The label reports the age in scale — seconds for the first minute, then
  minutes, hours and days — instead of counting seconds forever, and says
  `??` rather than `NaNs ago` when a record carries no usable timestamp.
* `show_purple` is read as a boolean rather than compared against two
  particular spellings of it.
* The readings age out while the fetch is failing, too, instead of holding
  their last values in the ordinary red for as long as the outage lasts.
* A malformed `loop_data_file` reads `BAD URL` rather than failing silently.
* A value that is not a number in `refresh_rate`, `expiration_time`,
  `max_age` or `clock_max_age` falls back to that setting's default instead
  of stopping the updater outright.

The clock change is worth having on a wall display: that clock used to be
rendered from the tablet's own clock, timezone and locale.  A tablet in
another timezone, or with its clock simply set wrong, showed a confident
time that had nothing to do with when the reading was taken.  It now shows
the station's time.  (Since 5.0 the board lays that time out itself —
see [the clock](reading-the-board.html#the-clock).)

## Upgrading to 3.3

The defaults for `title` and `logo` changed, and a generic logo image now
ships with the skin.  An existing `weewx.conf` keeps whatever it already
has — WeeWX adds missing settings but never overwrites present ones — so
nothing changes for you unless you want it to.  To pick up the new look,
edit `[[[Extras]]]` by hand:

```
title = Acme Weather WeatherBoard&trade;
logo = weatherboard_logo.png
```

## Upgrading to 3.2

No configuration change.  Staleness moved off the browser's clock and onto
the server's, which is what makes a tablet with a wrong clock show a
correct board.  If your `loop_data_file` points at a *different* host, that
host must send `Access-Control-Expose-Headers: Date` for the stronger check
to work; without it the board falls back on how long the record has sat
unchanged.  See [When data goes missing](missing-data.html).

## Upgrading to 3.0

1. WeatherBoard 3.0 reads more fields from `loop-data.txt` than 2.x did.
   Since 4.0 the install takes care of them — 4.0's installer added them to
   the `fields` line, and 4.1 declares them in the skin — so installing 4.0
   or later fixes this for you.
2. The default `loop_data_file` became `loop-data.txt`, relative to the
   report's `HTML_ROOT`.  If your `loop-data.txt` lives elsewhere, set
   `loop_data_file` in `[[[Extras]]]`.  (That default moved again in 4.2,
   to `../loopdata/loop-data.txt` — see above.)
3. `contact_email` and `contact.inc` were removed.
