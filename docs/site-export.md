# Site export

A site that shows walkbike-routes studies (bike-safety-ca's public site,
say) reads a small export that each run can write, and nothing else from the
run's folder. This page is the format. A site should refuse a `version` it
does not know.

```bash
uv run --locked walkbike-routes site-export --out output/<study>
```

To write the maps and report again too, `walkbike-routes report --site --out
output/<study>` does both from one scoring of the routes.
Either command reuses the figures saved in `.render-cache/` by an earlier
one while the code and the run are unchanged (the scored lists while all but the
report's display-only modules are unchanged); `--fresh` works them out again.
`--jobs N` sets how many destinations are worked out at once (up to eight by
default; 1 for one process): the files are the same either way.

The command writes `site/` inside the run's folder:

```text
output/<study>/site/
  site.json       what the study is, its priority places, its credits, and its files
  map.html        every destination on one map (or the only one)
  <id>.html       each destination's own map, by its id in the config
  methods/        the plain-language methods pages, as Markdown
  using-the-maps.md   the guide to using the maps, as Markdown
  images/guide/   the guide's pictures
```

A destination's own map is the run folder's `<id>/map.html` with the crash
layers left out. Its file is `<id>.html`, except for an id that, ignoring
case, is `map` or `index`: its map is `destination.<id>.html` instead, so it
can never replace the joint map or a folder's index page. (An id has no dots,
so no other id can take that name.) Read the names from `files` rather than
building them from ids.

The maps link to each other by these names. Each has a **Destination** menu
that opens the joint map or another destination's map, so publish a study's
maps together in one folder under the names in `files`. A site that renames
them must change the addresses to match: they are the `href` values of
`pages` in each map's data block (the page's own entry has none). The
joint map's links to each destination, in its pop-ups and its side panel,
are built from the same addresses. A study of one destination has no menu.

The menu opens the next map on the same view, which it passes after the
`#` of the address, and **Copy link** copies the page's own
address with the view in it. So keep whatever follows the `#` when
redirecting or rewriting a map's address. Its parts, separated by commas:
the mode in a word (`biking`, `walking` or `driving`), latitude, longitude,
zoom, the run (mode, route model and longest trip counted), a
place to open, and the layers that are on, joined by hyphens (`none` for
none). A link with fewer parts still opens, and so does an older one, which
starts at the latitude. The word alone (`#walking`), or with a position
(`#walking,37.38000,-122.11000,15`), opens that mode as the study opens it,
at its chosen longest trip. Where the word and the run differ, the run is
used.

## Publishing is opt-in

A study is exported only if its config says so:

```yaml
site:
  publish: true        # without it, site-export refuses
  city: Example City   # the place a site files the study under
  crash_layers: true   # optional: keep the run's crash layers on the maps
```

Set `publish` only once you have checked that every source may be shared
(see "Before you share" in [adapting.md](adapting.md#7-before-you-share)):
a local layer's license, and that nothing in it is private. Give each local
layer a `credit` so that the credits name whose data it is:

```yaml
local_layers:
  - kind: sidewalks
    file: ../data/raw/city/sidewalks.shp
    credit: City of Example
```

## What is left out

- **Crash layers, unless the study allows them.** The risky
  intersections, the stand-out corners (more crashes than similar corners) and the recorded
  bike crashes that the
  run's own maps can draw come from crash records, so the exported maps
  leave them out. See
  [crash layers](#crash-layers) to keep them.
- **Homes and routes.** Every home point is in `homes.parquet` and
  `routes.parquet`; neither is exported. The map shows homes only as 150 m
  squares, as the run's own maps do.
- **The report.** Its links point at the run's other maps, so version 1 does
  not export it. A site should read `files` and not assume a report.

## `site.json`, version 1

```json
{
  "version": 1,
  "study": "Example schools",
  "city": "Example City",
  "built": "2026-11-30",
  "draft": true,
  "synthetic": false,
  "destinations": [
    {"id": "high", "name": "Example High School", "kind": "school", "nearest": "high"}
  ],
  "priority": [
    {
      "mode": "bike",
      "tag": "S1",
      "where": "Main Street: 1st Street to 3rd Street",
      "why": "high traffic stress for cycling (level 3 of 4: suits confident adults) (+3); ...",
      "people": 114,
      "at": [37.0001, -122.0001],
      "points": 3.0,
      "signal_helps": 0,
      "reason": "Priority: 3 traffic danger points, and about 114 people use it."
    }
  ],
  "changes": [
    {
      "mode": "walk",
      "change": "sidewalk",
      "rank": 1,
      "where": "Main Street",
      "people_helped": 20,
      "minutes_saved": 80.0,
      "miles": 0.37,
      "minutes_per_mile": 214.6
    }
  ],
  "crash_layers": [],
  "credits": ["Streets: © OpenStreetMap contributors (ODbL)", "..."],
  "map_name": "Example High School",
  "files": {
    "map": "map.html",
    "destinations": {"high": "high.html"},
    "methods": {
      "index": {"file": "methods/index.md", "title": "How the route maps are made"},
      "routes": {"file": "methods/routes.md", "title": "How the routes are worked out"},
      "...": {}
    },
    "guide": {
      "file": "using-the-maps.md",
      "title": "How to use the route maps",
      "images": ["images/guide/barriers.png", "..."]
    }
  }
}
```

- `version`: the format's version. A change that would break a reader
  raises it.
- `study`: the config's `study`. `city`: its `site.city`, or null.
- `built`: the date the run was made (UTC). `draft`: always true for now.
  The figures have not been checked on the ground. `synthetic`: true for
  made-up inputs such as the demo town; never present those as a real place.
- `destinations`: each destination's `id` and `name`. `kind` is its
  `category` in the config (school, downtown, library, and so on), or null.
  `nearest` is its nearest group in the config, or null. Each home goes to
  only one destination of a group, so in one mode their trips can be added up
  without counting anyone twice. Trips to other destinations, or in the other
  mode, may be the same people.
- `changes`: the listed signals, crosswalks, sidewalks and bike lanes, every
  destination added up, with the route-cost minutes each saves in all and how
  many people it helps: those it saves half a route-cost minute or more, or a
  quarter for a signal, crosswalk or bike lane; a run saved without that figure counts everyone
  whose route gets cheaper
  (`people_helped`; `signal_helps` under `priority` counts the same). `change` is `signal`, `crosswalk`, `sidewalk`
  or `bike_lane`, each ranked on its own. A walking signal or crosswalk that only crosses an
  uncounted turning road assumed to be quiet is left out. Sidewalks and bike lanes are ranked
  by `minutes_per_mile`, where a street under a quarter mile counts as a
  quarter; `miles` and `minutes_per_mile` are null for the other two.
- `priority`: the places where routes meet traffic danger that are marked
  priority,
  under each mode's first route model, walking first, then cycling, each
  worst first. With several destinations these are the joint lists, every
  destination's routes added up. To show the worst places, split the list
  by `mode` and take the first few of each. The maps open with each mode's
  first three streets and first three crossings: the first three whose `tag`
  starts with `S`, and the first three with `C`. Taking the first entries of the
  whole list shows only walking. Don't merge the two modes into one
  ranking either: their numbers are on different scales, and cycling's are
  usually larger. Each has:
  - `mode`: `walk` or `bike`.
  - `tag`: its label on the map, `S` for a street or `C` for a crossing.
  - `where`: the street or crossing.
  - `why`: its traffic danger factors in words, each with its points. The words
    are made at export from the factors the run saved, so a run scored before a
    change of wording reads as a new one would.
  - `people`: how many people's routes use it, rounded. These are potential
    trips, not counts; say so wherever the number is shown.
  - `at`: latitude and longitude of a point on it, or null.
- `crash_layers`: the crash layers the maps draw: any of `"forecast"`
  (the risky intersections, from the crash model), `"recorded"` (recorded
  bike crashes) and `"unusual"` (the stand-out corners, with more crashes than similar corners),
  or none. Added within version 1; a missing key means none, and a reader
  should pass over a name it does not know.
- `credits`: every data source, from the run's manifest, then a line saying
  the data is used as provided, without warranty. Show all of them with
  anything taken from the export.
- `map_name`: the name the map at `files.map` calls itself in its heading
  and Destination menu, for a site's links and breadcrumbs to it. For the
  joint map it is "All" and the destinations' kind, such as "All schools",
  or "All destinations" when they are of more than one kind or none is
  given; for a study of one destination, that destination's name. Added
  within version 1; a reader of an older export can fall back on its own.
- `files`: the files the site may copy, by role, relative to `site/`. A
  site copies only these; an earlier export's files may still be in the
  folder.
  - `map`: the joint map, every destination on one page (or the only one).
  - `destinations`: each destination's own map, keyed by its `id` in
    `destinations`. Added within version 1, so an export written before it
    has only `map`; a reader should treat a missing key as no pages.
  - `methods`: the plain-language methods pages, keyed `index`, `routes`,
    `risk`, `barriers` and `data`. Each has its `file` and its `title`, the
    page's `#` heading. Added within version 1; a missing key means no
    pages. See [the methods pages](#the-methods-pages).
  - `guide`: the guide to using the maps: its `file`, its `title` and its
    `images`, every picture it shows. Added within version 1; a missing key
    means no guide. See [the guide](#the-guide).

## The methods pages

`methods/<key>.md` are copies of `docs/methods/`, the same for every study:
how the route maps are made, in plain language, with worked examples. They
are Markdown, not HTML, for a site to render in its own style, with
Python-Markdown's `tables` and `sane_lists` extensions or any renderer that
reads tables. Each page has one `#` heading, its title, and no raw HTML.
Every link is an absolute address, so links between the pages go to the
copies in this repository; a site that publishes them may rewrite those
addresses to its own copies (`.../docs/methods/<key>.md` to the page made
from `methods/<key>.md`).

## Crash layers

A run whose private config names the crash model's file (`crash_forecast`)
or crash records draws them on its own maps as layers: "Risky
intersections", "Recorded bike crashes" and, when the crash model marks
them, "Stand-out intersections". They are bike crashes, so the map shows
them in **Biking** alone. An export leaves
them out unless the study's config sets
`site.crash_layers: true`. Set it only when those records may be shown to
the public at the detail the map gives: each recorded crash's place, year,
severity and the rider's age group, and each risky intersection's expected
bike crashes per 10 years and recorded crashes, with what a corner like it would usually have for the
stand-out corners.

With it, every exported map keeps the layers the run has, `crash_layers`
in `site.json` names them, and each one's credit joins `credits` and the
map's own list of sources, followed by the two sources of the police
records the layers are made from (TIMS and CCRS). A run with no crash layers exports none, whatever
the setting.

The setting is read from the run, so it must be in the config when the
study runs. For a run finished before the setting existed, give the same
permission when exporting:

```bash
walkbike-routes site-export --out output/<study> --crash-layers
```

## The guide

`using-the-maps.md` is `docs/using-the-maps.md`, the same for every study:
how to read a map and its lists, illustrated from the made-up demo town.
Like the methods pages it is Markdown with one `#` heading, tables and no
raw HTML. Its pictures are the files under `images`, which it shows by
those same relative addresses, so copy them beside the page in the same
layout or rewrite the addresses. Every other link is an absolute address
under `.../docs/`, most of them to the methods pages, which a site may
point at its own copies in the same way.

Every map links to the guide as "How to use this map", in its row of
controls and in its side panel, at
`https://github.com/geoff-davis/walkbike-routes/blob/main/docs/using-the-maps.md`
(`docs.guide` in the map's data block). A site that publishes the guide
changes that address to its own page.

A list in the side panel also links to its own section of the guide, as
the same address followed by `#2-where-routes-meet-traffic-danger` or `#4-barriers`:
the first is an anchor written above its heading, which has a longer name
now, and the second is what GitHub and Python-Markdown's `toc` extension give
that heading. A site that renders the guide should keep both ids, or the links open the top of the page. The lists' links to the
methods (`docs.risk` and `docs.barriers` in the data block) have no
fragment.

Under "How this map is made", the route model's text is followed by
"List of assumptions", a link to `docs/assumptions.md` in this repository
(`docs.assumptions`). It is not exported, so a site leaves that address as
it is. What a map shows names no code module or file path, and calls the
source of its crash layers "the crash model", credited as "the crash model
on bikesafetyca.org".

## The maps

`map.html` and each destination's map are built the same way. Each is a single page that works on its own. Its data and its code are in separate
blocks: `<script id="map-data">` holds everything that differs between maps,
and `<script id="map-code">` is the same in every map built by one version of
walkbike-routes. A site may move the code block (and the `<style>` block)
into shared, cached files. Build with `--offline` to put the map library
inside the page too; without it, the page loads Leaflet from a CDN.

The map's credits are data too: `CREDITS`, every line from the run's
manifest, and `CREDIT_LINE`, the one-line form shown on the map
(OpenStreetMap first when the run used it, as every real study does, then
the short name of each other source used). The map's "All sources" link opens
the side panel's "Sources" list, and a printed page shows every line. A site that restyles the map should keep the
OpenStreetMap credit visible on it.

### The font

Every map asks for the site's font, Public Sans, at
`/fonts/public-sans-latin.woff2` on whatever site serves the page (one
`@font-face` rule in the page's `<style>`, weights 400 to 700). A site that
serves that file gets the font; anywhere else, and for a map opened from
disk, the page uses the device's own interface font. The font is never
inside the page.

### The site bar

Every map, in the run's folder and in `site/`, opens its `<body>` with an
empty slot for a site's own navigation, such as a breadcrumb:

```html
<body>
<div id="site-bar"></div>
```

- Empty, as walkbike-routes writes it, it is hidden and takes no room
  (`#site-bar:empty{display:none}`). Even a space or a line break between
  the tags makes it not empty, so leave nothing there when it should stay
  empty.
- A site fills it when it copies the page, by inserting its own HTML between
  the tags. The map gives the bar no style beyond a full-width block, so the
  site styles what it puts there.
- The page is a column: the bar, then the header (the title with the draft
  notice as a badge beside it, and a row of controls, two on a phone) and the map, which
  takes whatever height is left. A bar of any height, one line or
  several, pushes the header and the map down and shrinks the map; nothing
  is covered and the page does not scroll. A phone's screen is the same, with
  the lists in a sheet over the foot of the map.
- If the bar's height changes after the page loads (a script fills it, or it
  wraps when the window narrows), the map sizes itself again.
- A printed page leaves the bar out.

### Links to a crash map

A site with its own map of recorded crashes can have the route maps link to
it. It puts a block of links in the site bar, as JSON:

```html
<div id="site-bar">
  ... the site's own navigation ...
  <script type="application/json" id="host-links">
  {"crash_map": {
    "area": "/city/crashes/",
    "place": "/city/crashes/#{lat},{lng},{zoom}",
    "label": "the city's crash map",
    "covers": [[37.35, -122.12], [37.43, -122.03]]
  }}
  </script>
</div>
```

- `area` (required) opens the crash map on its whole area. `label` names
  it in the link text.
- `place` (optional) opens it on one place: `{lat}`, `{lng}` and `{zoom}`
  are filled in. A crossing opens on its point at zoom 18; a street opens on
  its stretch, at zoom 13 to 17.
- `{mode}` (optional), in `area` or `place`, is filled in with `biking` or
  `walking`, the way of getting there on show (`biking` when that is
  driving), for a crash map whose addresses start with that word:
  `"/city/crashes/#{mode}"` and `"/city/crashes/#{mode},{lat},{lng},{zoom}"`.
  Addresses without it are used as they are.
- `covers` (optional) is the south-west and north-east corners of the area
  the crash map covers. A place not wholly inside it links to `area`
  instead, saying that it is outside the crash map's area.
- `popups` (optional) is the address of a pop-up file the site writes from
  its crash map, read against the route map's own address, for example
  `"../crash-map-popups.json"`. See below.
- `popups_by_mode` (optional) names one such file for each way of getting
  there: `{"biking": "...", "walking": "..."}`. Leave out a way with no crash
  map. `popups` alone is read as the biking file.
- `covers_by_mode` (optional) is `covers` for each way, where they differ.
- `lists` (optional) is the address of a small file of stand-out and risky
  intersections, read when the map opens. See
  [below](#listed-intersections-beside-priority-places).
- Each pop-up of a place on **Priority places** gets a
  link, and the side panel gets one to `area`: below the lists on a wide
  screen, and by the summary on a phone, where the raised sheet opens. Each one says
  that the crashes are police records, a different source from the map's
  modeled potential trips, and that no crash on record does not make a place
  safe.
- The links open in the same tab. The route map's address holds its view
  and the open place, so the browser's Back button returns to it.
- With no block, an address that is not a string, a `javascript:` or `data:`
  address, or JSON that does not read, the map shows no such links. The
  route project names no crash map of its own.

#### The crash map's own pop-ups

With `popups_by_mode` or `popups`, the map fetches the file for the way of
getting there on show, the first time a crash layer (risky intersections,
stand-out corners or recorded crashes) is on in it. If it reads and has
`"format": 1`, the three crash layers are drawn from it in place of the
study's own, so the route map shows the same
corners and crashes as the crash map, in its words. bike-safety-ca writes
the file (`site/route_popups.py` there, and `plans/route-map-popups.md`
for the whole format). In short:

```json
{"format": 1, "link_words": "See this on the crash map",
 "years": "2015–2024", "per": "per 10 years",
 "severities": ["fatal", "serious injury", "other visible injury",
                "complaint of pain", "no injury recorded"],
 "standout": [{"at": [37.0, -122.0], "kind": "standout", "tier": "very",
               "x": 2.5, "head": "...", "title": "...", "tag": null,
               "lines": ["..."], "link": "crash-map.html?view=unusual&corner=..."}],
 "risky": [{"at": [37.02, -122.02], "rank": 1, "e": 4.2, "...": "..."}],
 "crashes": [{"at": [37.0, -122.0], "n": 2, "worst": "serious injury",
              "table": [[2, "car turning left"]], "more": [], "...": "..."}]}
```

- Marks look as they do on the crash map. Stand-out corners are purple
  circles sized by `x`, dark for a `tier` of `very` and light for `likely`
  and `few` (too few crashes to be sure). A `kind` of `changed` (a changed
  corner still being watched) is a gray dashed ring.
- Risky intersections are circles sized and shaded by `e`, the expected
  crashes `per` the stated span; one with a `rank` is outlined.
- Recorded crashes are dots sized by `n` and colored by `worst`. The five
  names above have colors; any other name is drawn in a neutral white.
- With recorded crashes on, stand-out corners are double rings, and only
  risky intersections with a `rank` are drawn, as square frames.
- Each pop-up is `head`, `title`, `tag`, each of `lines` (words, or
  `{"lead", "text"}` with the lead in bold), `table` and `more`, all shown
  as text, then `link_words` as a link to `link`, read against the file's
  own address. A link that is not a web address is left out. It opens in
  the same tab.
- The key takes its years, `per` and largest values from the file. The two
  ways of getting there keep separate scales.
- With `popups_by_mode`, the boxes show in **Biking** and **Walking**, even
  where the study has no crash layers of its own: the records are the site's
  to show. **Driving** has none.
- An entry without a place is skipped. A file that cannot be used is one with
  no address, a fetch that fails (as it does for a map opened from disk in
  most browsers), a file that does not read, or another `format`. In
  **Biking** the study's own crash layers are then shown, where it has them.
  In **Walking** nothing is drawn, never bike crashes, and a line under the
  boxes says so.

#### Listed intersections beside priority places

With `lists`, each priority place beside a stand-out or risky intersection says
so, in its row and its pop-up, for the way of getting there on show:

```json
{"format": 1,
 "biking": {"years": "2015–2024",
            "standout": [{"at": [37.0, -122.0], "title": "Elm Street / Main Street",
                          "n": 9, "few": false, "page": "corner/elm-main/"}],
            "risky": [{"at": [37.0, -122.0], "title": "Elm Street / Main Street",
                       "rank": 1, "n": 9, "page": null}]},
 "walking": {"years": "2015–2024", "standout": [], "risky": []}}
```

- `n` is the crashes on record there, and `few` marks too few to be sure.
  `page` links to the corner's own page, read against this file's address.
  Use `null` where it has none.
- `rank` is the place on the city's risky list. An entry of `risky` without
  one is left out.
- An intersection on both lists has the same `at` in each. It is named once,
  as "stand-out and risky", with the stand-out entry's figures.
- A crossing names the nearest corner within 30 m. A street counts every
  corner within 30 m of its line, each once. Its pop-up names them and says
  which list each is on.
- The line says how many crashes are on record. A note says what each list is,
  and that they are not used in the map's routes or lists.
- If the file does not come or does not read, the line is left out.
