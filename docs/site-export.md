# Site export

A site that shows walkbike-routes studies (bike-safety-ca's public site,
say) reads a small export that each run can write, and nothing else from the
run's folder. This page is the format. A site should refuse a `version` it
does not know.

```bash
uv run --locked walkbike-routes site-export --out output/<study>
```

The command writes `site/` inside the run's folder:

```text
output/<study>/site/
  site.json   what the study is, its priority places, its credits, and its files
  map.html    every destination on one map (or the only one)
```

## Publishing is opt-in

A study is exported only if its config says so:

```yaml
site:
  publish: true        # without it, site-export refuses
  city: Example City   # the place a site files the study under
```

Set `publish` only once you have checked that every source may be shared
(see "Before you share" in [adapting.md](adapting.md#7-before-you-share)):
a local layer's licence, and that nothing in it is private. Give each local
layer a `credit` so that the credits name whose data it is:

```yaml
local_layers:
  - kind: sidewalks
    file: ../data/raw/city/sidewalks.shp
    credit: City of Example
```

## What is left out

- **Crash layers.** The crash forecast and recorded crashes that the run's
  own maps can draw come from crash records. The exported map leaves them out.
  A site can link its own crash map instead.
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
    {"id": "high", "name": "Example High School", "kind": "school"}
  ],
  "priority": [
    {
      "mode": "bike",
      "tag": "S1",
      "where": "Main Street: 1st Street to 3rd Street",
      "why": "high traffic stress for cycling (level 3 of 4) (+3); ...",
      "people": 114,
      "at": [37.0001, -122.0001]
    }
  ],
  "credits": ["Streets: © OpenStreetMap contributors (ODbL)", "..."],
  "files": {"map": "map.html"}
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
- `priority`: the places where routes meet risk that are marked priority,
  under each mode's first route model, walking first, then cycling, each
  worst first. With several destinations these are the joint lists, every
  destination's routes added up. To show the worst places, split the list
  by `mode` and take the first few of each. Taking the first entries of the
  whole list shows only walking. Don't merge the two modes into one
  ranking either: their numbers are on different scales, and cycling's are
  usually larger. Each has:
  - `mode`: `walk` or `bike`.
  - `tag`: its label on the map, `S` for a street or `C` for a crossing.
  - `where`: the street or crossing.
  - `why`: its risk factors in words, each with its points.
  - `people`: how many people's routes use it, rounded. These are potential
    trips, not counts; say so wherever the number is shown.
  - `at`: latitude and longitude of a point on it, or null.
- `credits`: every data source, from the run's manifest, then a line saying
  the data is used as provided, without warranty. Show all of them with
  anything taken from the export.
- `files`: the files the site may copy, by role, relative to `site/`. A
  site copies only these.

## `map.html`

A single page that works on its own. Its data and its code are in separate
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
