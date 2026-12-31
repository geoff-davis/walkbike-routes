# walkbike-routes

> **Draft:** still being checked; treat every figure as provisional.
> Settings, file formats and outputs may change without notice.

**For a school, a downtown or any other destination, walkbike-routes asks
three questions. Which streets would people walk and cycle on to get there?
Where do those routes run into traffic today? And where would a change open
up new routes?**

It answers them from free public data, anywhere in the US. It is meant for
the people who decide where safety work goes: Safe Routes to School teams,
parent groups, city transportation staff and advocates. Instead of a hunch or
a complaint log, they get a map and a ranked list they can check street by
street.

## What it shows

### Where trips would go

![Cycling to Claremont High School: wider, darker green lines show more teenagers' routes; tan shading shows the ride time from each area, darkest where it is shortest](docs/images/claremont-trips.png)

Every home within reach is routed to the destination over the street network.
The routes come from models fitted to real walkers' and cyclists' GPS traces,
which trade distance off against busy streets, crossings and hills. Nearer
homes count more, as they do in the National Household Travel Survey. The
thick lines are the streets that matter most for getting there. The shading
shows how long the trip takes from each area.

<a id="where-routes-meet-traffic-danger"></a>

### Priority places: where routes meet traffic danger

![Cycling to both Claremont schools: priority streets in dark ink and streets to watch in amber over green trip lines, with the top street's popup explaining its points](docs/images/claremont-traffic-today.png)

Each street and crossing on those routes gets traffic danger points from
factors in published safety guides: traffic volume, speed, lanes to cross,
missing sidewalks and drop-off traffic. Where many people's routes meet much
traffic danger, the place is marked
**priority** (dark ink); the rest with points are **watch**
(amber). Every place says why in plain words. In the picture, the top
street has 6 traffic danger points: 5 for very high traffic stress for cycling
and 1 for being among the busiest streets for car trips such as school
drop-off. About 189 weighted trips use it: 88% to the intermediate school and
12% to the high school. With several destinations, their routes are added up, and
each place shows how much comes from each.

### Where a change would open new routes

![The improvement screen for cycling to Claremont High: protected bike lanes as black dotted lines and signals or crossing beacons as red circles, both numbered by rank](docs/images/claremont-barriers.png)

Some homes are close by but cut off by a road nobody would choose to cross.
The improvement screen tries each kind of change on the routes: a protected
bike lane, a sidewalk, a marked crosswalk, or a signal or crossing beacon. For
each kind, it ranks the places where that change would improve people's trips
the most. Sidewalks and bike lanes are ranked by improvement per mile, so a
long street does not win just by being long.

Improvement is counted in route-cost minutes: clock minutes plus extra minutes
for what people avoid, such as busy streets and crossings (also called
generalized cost; see
[route-cost minutes](docs/routing-methods.md#route-cost-minutes)). It's a guide
to where to look, not a design.

### Who can get there

The report gives the number of residents (or children of the right ages)
within 5, 10, 15 and 20 minutes on foot or by bike, under each route model,
and compares the models. Each destination says whose homes it counts. That can
be its attendance area, the homes nearer to it than to the other schools in its
group, or everyone within the longest trip counted. A destination that counts
everyone within reach gets a number of people but no percentage, since there is
no fixed total to take a percentage of.

## What it is not

The flows are **potential**: where trips would concentrate if everyone within
reach made them. They are not counts of trips, an estimate of future trips or a
measure of how likely a crash is. The traffic danger points are hand-set from
published guidance and have not yet been checked against crash records. Use the
results to decide where to look, then go and look.

## How it works

- **Homes:** each 2020 Census block's residents, spread over the buildings
  in it that look like homes (Overture Maps footprints).
- **Streets:** OpenStreetMap, with traffic counts from the federal Highway
  Performance Monitoring System and hills from USGS elevation. A city's own
  sidewalk, signal and speed layers can replace OSM's, a bikeway layer can
  add to it, and hand corrections fix what neither has.
- **Route choice:** published models of how people choose routes (Broach and
  colleagues' Portland models for walking and cycling, and Furth's traffic
  stress criteria), shortest-distance baselines to compare them with, and
  slower, more cautious child versions of the Portland models.
  The child versions are assumptions, not fitted to children's trips.
- **Distance:** fewer people walk or cycle the farther they have to go, by
  the 2017 National Household Travel Survey's curves for each trip purpose
  and age.
- **Checks:** the cycling models were compared with recorded Philadelphia
  trips; see [`validation/RESULTS.md`](validation/RESULTS.md). Walking has
  not yet been checked against observed routes.

[How to use the route maps](docs/using-the-maps.md) walks through a map page
with pictures: reading it, the traffic danger lists, car overlap and barriers.
[How the route maps are made](docs/methods/index.md) explains the method in
plain words, with worked examples, for readers of the maps.
[`docs/assumptions.md`](docs/assumptions.md) lists every assumption and its
source. [`docs/routing-methods.md`](docs/routing-methods.md) describes each
route-choice method, what was changed from its paper and how far it has been
checked. To set it up for your own town, see
[`docs/adapting.md`](docs/adapting.md).

The pictures above come from
[`config/claremont_schools.yaml`](config/claremont_schools.yaml), built from
public data only: © OpenStreetMap contributors (ODbL), US Census Bureau,
Overture Maps, USGS and FHWA. They show what the tool does. They are not a
study of these schools: Claremont High's entrances come from OpenStreetMap
and El Roble's trips end at the street nearest its center, nobody has checked
either on the ground, and nobody local has reviewed the results.

## Try it

Needs [uv](https://docs.astral.sh/uv/), which also installs the right Python
(3.15) if you don't have it.

```bash
uv sync
make demo        # builds the made-up demo town into output/demo
make check       # lint, types, tests
```

To build the Claremont example, set `CENSUS_API_KEY` (a free key; see
[`docs/adapting.md`](docs/adapting.md)), in your environment or in a git-ignored
`.env` file, and run the command below. The first run downloads about 700 MB of
map data.

```bash
uv run walkbike-routes run --config config/claremont_schools.yaml --out output/claremont
```

Then open `output/claremont/all-destinations/map.html` for both schools together,
or `output/claremont/claremont-high/map.html` for the high school alone.

## Reference

The rest of this page is the detail for running your own studies.

### A study config

A study is one YAML file, such as [`config/demo.yaml`](config/demo.yaml). It
names:

- the destinations, with their entrances if needed. Streets and homes are
  loaded for each one's own area (an attendance area, say) or, with none,
  as far as the longest trip counted could start, plus 1,000 m so
  routes can leave an area and come back. An `area` section can change
  that (see [adapting.md](docs/adapting.md));
- the modes;
- the route-choice presets for each mode (below). The first is the one the map
  shows first;
- the longest trip counted for walking and for cycling (`time_caps_min`);
- who the trips start from: residents in an age range, or households.

The presets to choose from:

- `walk: [broach-2016]` and `bike: [broach-2011]` are the suggested defaults.
  They are estimated from Portland walkers' and cyclists' GPS traces. The cycling
  one was the closest of the published presets to recorded Philadelphia trips; see
  [`validation/RESULTS.md`](validation/RESULTS.md).
- `broach-2016-child` and `broach-2011-child` suit an elementary school. They are
  slower and avoid busy streets and crossings more, without ruling any out.
- `walk: [broach-2016-sidewalks]` also values sidewalks on busier roads, and
  `bike: [broach-2011-lanes]` bike lanes on quiet streets.
- `bike: [furth]` rates traffic stress by Furth's criteria tables, v2.2.
- `shortest`, for either mode, takes the shortest route, as a baseline to compare
  the others with.
- `car: [central]` is the one to use for car trips, such as school drop-off.

[`docs/routing-methods.md`](docs/routing-methods.md) gives each method's source,
changes and validation, and [`docs/assumptions.md`](docs/assumptions.md) lists
every assumption.

A destination can also set its own `min_age` and `max_age` (an elementary
school and a high school in one study) and its `purpose` (see
[Distance decay](#distance-decay)). Three settings say whose homes it counts:

- `serves`: an outline, such as an attendance area. Only homes inside it make
  trips there.
- `outline`: the same, and it is also drawn on the destination's map (below).
- `nearest`: a group name, for schools or stations whose areas are not known.
  Each home counts only for the group's member nearest it along streets and
  paths. It can be combined with either of the others, such as a school
  district's outline.

An `outline` can pick one school's shapes from a file of several. With
`limits: false` it is only drawn, and homes outside it still count:

```yaml
    outline:
      file: attendance_areas.geojson
      where: {SCHOOL: [Almond]}    # keep this school's shapes from a shared file
      name: Almond attendance area # its label on the map (default: Attendance area)
      credit: The school district  # printed with the map's sources (default: the file name)
      limits: true                 # only homes inside make trips here (default)
```

The [`config/`](config/) folder has examples to start from:

- **Schools:** Los Altos, Mountain View, Palo Alto, Sunnyvale and Cupertino list
  their schools' entrances and drop-off points. Berkeley, Menlo Park, Oakland,
  Redwood City and San Mateo are drafts from public data only, not yet checked
  on the ground.
- **Downtowns:** [Los Altos](config/los_altos_downtown.yaml) and
  [Mountain View](config/mountain_view_downtown.yaml).
- **Train stations:** [Mountain View](config/mountain_view_caltrain.yaml)
  (Caltrain) and [San Francisco](config/sf_stations.yaml).

The notes at the top of each file say where its details come from and what still
needs checking.

Optional settings, each with a default that suits most studies:

- `time_bands_min` (5, 10, 15, 20): the bands the tables count homes within.
  None may be above the longest trip counted, since routes are not searched
  past it.
- `shorter_limits_min` (none): shorter trip limits the map can switch to, such
  as `[10, 15]`. Trips and priority lists use the routes already found;
  barriers are searched for again at each limit, which makes a run longer.
- `map`: the view each map opens on, such as `{mode: bike, limit_min: 10}`.
- `exposure`: the traffic danger points and the rule for what counts as a
  priority; see "Changing the points and the rule" in
  [`docs/assumptions.md`](docs/assumptions.md).
- `screen_candidates` (25): how many street sections the improvement screen
  scores; 0 turns the screen off.
- `route_choice`: how a trip splits across routes. `routes` (3) is the most
  it may use, `maximum_cost_gap_s` (60) and `maximum_cost_ratio` (1.10) how
  much worse than the best a route may be, and `logit_scale_s` (60) how
  sharply trips favor the better route. See "Splitting trips across routes"
  in [`docs/assumptions.md`](docs/assumptions.md).
- `crs`: the projected coordinate system, in meters, to work in (such as
  `EPSG:26910`). By default the area's UTM zone is used.
- under `area`: `osm_file` names your own OpenStreetMap file (`.osm.pbf`,
  `.osm` or a saved Overpass `.json`) to use instead of a download, which
  keeps a study's streets fixed; `buildings: none` keeps one home point per
  Census block; `overture_release` pins the building data; and
  `traffic_counts: none` leaves traffic to be inferred from road class.
- `site`: whether the maps may be exported for a public site (off unless set);
  see [`docs/site-export.md`](docs/site-export.md).

### Running a study

```bash
uv run walkbike-routes run --config study.yaml --out out/
```

- `--jobs N` routes several destinations at once, each in its own process. The
  results are the same whatever the number. The default is 3, or fewer on a
  computer with fewer cores.
  - For many schools, try 6 if nothing else is running. Sunnyvale's 11 schools
    took about 16 minutes with 6 on a 16-core computer, and used about 11 GB of
    memory.
  - For a single destination, such as a downtown, leave it at 3. With too few
    destinations to share out, the run works on several route models at once
    instead. Downtown Los Altos took about 3 minutes with 3, and 6 was no
    faster.
  - Use `--jobs 1` if memory runs short.
- `--data` says where downloads are kept (by default `data/raw/<study>`).
- `--refresh-osm` downloads OpenStreetMap again instead of using the saved copy.
- `--rerun` works the routes out again even if nothing they depend on has
  changed. Use it after updating walkbike-routes to a version that changes how
  routes are worked out.
- `--no-map` skips the maps, and `--offline` builds maps that need no internet.
- `--no-local` leaves out the study's private file (see
  [Local layers](#local-layers)).

Unknown or missing settings are errors, and so is a setting that cannot
apply (a `place` for the demo town, say), a file that is not there, or a
destination outside the area loaded.

### Distance decay

Fewer people walk or cycle the farther they have to go. Each home's
walking or cycling trips are weighted by the share of trips, nationally, for
that purpose that are at least as long as its route: from the 2017 National
Household Travel Survey, in `src/walkbike_routes/decay/`. A destination's
`purpose` picks the curves:

- `everyday` (the default): shopping, meals, errands, recreation and visits,
  adults;
- `school`: walking to school for the destination's ages (5–10, 11–13 or
  14–17), cycling to school for ages 5–17;
- `work`.

The longest trip counted is still the farthest a trip goes. To name curves
yourself or turn decay off:

```yaml
distance_decay:
  walk: walk-school-14-17   # any curve in src/walkbike_routes/decay/
  bike: none                # no decay: everyone within the longest trip counts in full
# or, for every mode at once:
distance_decay: none
```

Catchment figures (the demand weight within each time band) are never decayed;
flows, screens and `expected_weight` (the weighted trips) in the summary are. See
[`docs/assumptions.md`](docs/assumptions.md#distance-decay-walking-and-cycling)
for the curves, their sample sizes and their limits.

### Flows across the whole network

A street counter sees trips to everywhere, not to one destination. To get a
flow pattern to compare with counts, add:

```yaml
network_flows:
  destinations: 80   # clusters of jobs to route to
  workers: 4         # route that many clusters at once
```

The run groups the area's jobs (Census LODES, by block) into clusters,
routes every home to each, shares each home's trips among the clusters by
jobs and distance decay, and adds up the flows in `out/network/`. With
`network_flows`, `destinations` may be an empty list. Cars are not
included. See [`docs/assumptions.md`](docs/assumptions.md#flows-across-the-whole-network-network_flows).
Routing many clusters takes a while at city scale.

### Checking against observed travel (experimental)

Checks of modeled flows against counts, and of each cycling preset's routes
against recorded trips, live apart from the package in
[`validation/`](validation/README.md). They import walkbike-routes as a
library and add nothing to it. What they found in Philadelphia is in
[`validation/RESULTS.md`](validation/RESULTS.md).

## What a run writes

`walkbike-routes run --config study.yaml --out out/` writes the layers
(`nodes`, `links`, `homes`, `destinations`, `access_points`), then for each
destination, mode and preset a folder `out/<destination>/<mode>-<preset>/`:

- `routes.parquet`: each home's best route, its time and whether it is within the
  longest trip counted (walking and cycling also give its `decay_factor` and `expected_weight`);
- `route_shares.parquet`: walking and cycling trips split across up to three
  near-best routes with a path-size logit;
- `flows.parquet`: flow on each street, after decay for walking and cycling
  (cars: there, back and both);
- `entrances.parquet`: where trips end;
- `screen.parquet` (walking and cycling, first preset, when it routes by
  generalized cost rather than plain distance): the streets, crossings and
  junctions where each treatment would save the most time, ranked within
  each treatment: for cycling a protected bike lane, or a signal or
  crossing beacon (Broach presets); for walking a sidewalk (not for
  `walk/broach-2016`, which has no sidewalk term), a marked crosswalk, or a
  signal or crossing beacon. A screen of where to look, not a design. Each
  place is saved as data (its kind and the street names that identify it,
  the treatment's key, the same for its best part); the report words them.

With `shorter_limits_min`, each of those folders also has a `limit-<minutes>`
folder with the results at that limit.

Plus `out/summary.csv` with time bands for each destination, mode and preset,
and `out/manifest.json` with the study's settings, a hash of every file and the
data sources used.
Run again into the same folder, a study keeps its routes unless something
they depend on has changed ([Running it again](docs/adapting.md#running-it-again)).
The report says whose homes each destination counts from those settings.

Priority places, where routes meet traffic danger, and where car flow meets
walking or cycling flow, are not among these files: the report and the site export work them out
from the files, so `walkbike-routes report --out out/` shows a change to how the
code scores or words them without routing again. The
rules are the code's current defaults with the config's own
`exposure_overrides`, as recorded in `manifest.json`; the full rules the run
worked out are saved beside them as a record and not read. For walking and
cycling (first preset), streets and crossings are ranked separately, by
flow × hand-set traffic danger points (see "Priority places: where routes meet traffic danger" in
`docs/assumptions.md`); with two or more destinations there are also lists
with every destination's routes added up, each place saying how many of its
people come from each. The car overlap is where to look, not a measure of danger.
Likewise the screen's places and treatments and whose homes are counted are
worded when the report is written. A folder written by an older version is
refused: run it again once with `walkbike-routes run`.

With `network_flows`, also `out/jobs.parquet` (jobs by block) and
`out/network/`: `destinations.parquet` (the job clusters),
`<mode>-<preset>/flows.parquet` and `summary.csv`.

### The map

Each destination also gets `out/<destination>/map.html`, a single page that opens
from disk. With two or more destinations, `out/all-destinations/map.html` shows
every destination's trips added up, with joint priority lists; each place's
popup says how many trips come from each destination.

[How to use the route maps](docs/using-the-maps.md) walks through a map with
pictures. In short:

- **The menus** pick the destination, walking or cycling (or driving), and the
  longest trip counted. **More options** holds the route model and two layers
  that compare routes.
- **The Layers button** opens a panel that turns each layer on and off. **Layer
  help** at its foot says what each one shows.
- **The side panel** opens with how many priority places there are and the
  top three streets and top three crossings, the only ones the map draws until you click the button that shows
  them all; click a row to see its place on the map. Below are how many people can get there and the median trip, then the
  barriers when that layer is on. At the foot, "Model details" and "How this map is
  made" hold the method, and "Sources" lists every data credit.
- **Copy link** copies an address that opens the map as it is, and **Print**
  prints it with its key, figures and credits.

A map shows only the layers its study has data for:

| Layer | On at first | What it shows |
| --- | --- | --- |
| Trips | yes | How many people's routes would use each street, as line width. |
| Travel time | yes | The median trip time from the homes in each 150 m square, shaded where it is within the longest trip counted. |
| Attendance area or other outlines | yes | The outlines the study draws. |
| Priority places | yes | Every priority street (S) and crossing (C) in dark ink, and the ten highest-ranked of each to watch in amber. A popup gives the reasons for each place's points. |
| Barriers | no | The improvement screen's best places for each kind of change. |
| Model agreement (More options) | no | Streets in the top tenth of trips under every route model, and those there under only some. |
| Car overlap (More options) | no | Streets busy with both walking or cycling trips and car trips to the same destination. |
| Recorded crashes | no | Police-reported bike crashes in **Biking**; pedestrian crashes in **Walking**, on a site that supplies them. It shows where crashes happened, not how dangerous a place is: busier places see more. |
| Stand-out intersections | no | Intersections with more recorded bike crashes than a similar one would usually have. |
| Risky intersections | no | Intersections where a separate crash model expects the most bike crashes. |

The three crash layers appear only when the study's private file names their data
(see [Local layers](#local-layers)). They are there for comparison: they change
no route, list or ranking. The last two come from a crash model such as
[bike-safety-ca](https://github.com/geoff-davis/bike-safety-ca)'s.

The page loads Leaflet from cdnjs. With `--offline`, the page has Leaflet built
in (Leaflet 1.9.4, BSD 2-Clause; see `src/walkbike_routes/report/vendor/`) and
needs no internet. The background is the study's own streets either way;
OpenStreetMap tiles are offered only when online.

### The report

`out/report.md` and `out/report.html` open with the few terms the lists use
(traffic danger points, weighted trips, priority), then, for all destinations
together and for each one:

- a link to its map, and who can get there by each mode;
- every priority street and crossing, named as on the map (S3, C1), with
  its traffic danger points and the factors behind them;
- barriers: the improvement screen's best places for each kind of change.

Reference tables follow: the top three watch places and what each is short of,
travel times under each route model, the ten busiest streets under each
preset, and the traffic danger points used.

In the HTML report, a place's label (S3) opens the map at that place, and
each place has a link to Google Maps at its location. Column headings say
what they mean when pointed at. Long lists open at their first five rows,
and the barriers and reference tables start closed; everything opens for
printing.

Both end with a method note that quotes each preset's and decay curve's
source. The figures come only from the run's own outputs.

#### Writing the maps and report again

To write the maps and report again from a finished run, without routing again:

```bash
uv run walkbike-routes report --out out/
```

Add `--site` to write the site export (below) in the same pass, in about half
the time of running both.

Both commands save the figures they work out in the run's `.render-cache/`
folder and reuse them next time:

- A change to how the maps look redraws every page in seconds.
- A change to the wording of the maps or report reuses the scored lists.
- Any other change to the code, or to the run's files, works everything out
  again. So does `--fresh`.

`--jobs N` sets how many destinations are worked out at once: 8 by default, or
fewer on a computer with fewer cores. Each process holds its own copy of the
run's streets and homes, so when several studies are rebuilt at once, give each a
smaller number.

#### For a public site

`walkbike-routes site-export --out out/` writes a small export of the run: its
maps and a `site.json` that names them. It works only once the config sets
`site.publish`. It leaves out homes and routes, and the crash layers too unless
the config sets `site.crash_layers`. See
[`docs/site-export.md`](docs/site-export.md).

The data credits come from the manifest. A map of a real place shows people's
homes only as 150 m squares, but it is still made from local data: check what
it shows before you share it.

## Where homes come from

Each 2020 Census block's residents (or households, or an age group) are
shared among the buildings in it that look like homes, by floor area, using
Overture Maps footprints. Garages, sheds, shops and schools are left out; a
block with no such building stays one point. Set `area.buildings: none` to
keep one point per block, and `area.overture_release` to pin a release.

## Local layers

OpenStreetMap is often missing sidewalks, signals and posted speeds. If a
city or county publishes its own, list them under `local_layers` and each
one sets that value on the streets it matches. Sidewalks, signals and speeds
replace OSM's value; a bikeway layer replaces only a weaker one (below):

```yaml
local_layers:
  - kind: sidewalks           # lines: a street alongside one has a sidewalk
    file: city/sidewalks.gpkg
  - kind: signals             # points: the nearest intersection gets a signal
    file: city/poles.gpkg
    where: {Pole_Type: [Traffic Light]}
  - kind: speeds              # lines: posted speed in mph
    file: city/centerlines.gpkg
    column: SPEED
  - kind: bikeways            # lines: facility type, mapped to none/lane/track/path/boulevard
    file: county/bikeways.gpkg
    column: CLASS
    values: {"Class I": path, "Class II": lane, "Class III": none, "Class IV": track}
```

A line counts when it is within `match_m` of the street's midpoint (by
default 18 m; 14 m for bikeways; 22 m from a signal to an intersection) and
runs within 30° of the street's direction, so a cross street does not pick up
the street it meets. `name` labels the source; each changed street records it
in `sidewalk_source`, `speed_source` or `bike_facility_source`. Any file
GeoPandas reads works if it has a coordinate system. Check the license before
sharing outputs made from a local layer.

A bikeway layer replaces OSM's facility only where its own is stronger: none,
then boulevard or lane, then track or path. A path in the layer applies only
to paths on the map, never to the road beside it, and a lane only to streets,
never to the path or footway beside them. At equal strength OSM's stays, and
so does its source. This keeps an older layer from turning a new protected
lane back into a painted one. If your layer is the better record even where it
shows less, for example after a lane was removed, set `can_lower: true` on it
and it replaces OSM's value on every street it matches.

### The private file

A layer you may use but not publish belongs in a private file beside the
config: for `study.yaml`, list it under `local_layers` in `study.local.yaml`.
The private file can also hold:

- **`outlines`**, by destination id, for an attendance area you may use but not
  share: `outlines: {almond: {file: ..., where: ...}}`.
- **`crash_forecast`**, a crash model's file of risky intersections to draw on the
  maps, as bike-safety-ca writes it. It holds points with `rank` and
  `expected_bike_crashes`, and `streets` and `observed_bike_crashes` when
  present. To say which years its counts cover, give
  `crash_forecast: {file: ranking/intersection_ranking.geojson, years: [2014, 2026]}`.
  The file may also mark stand-out intersections: `unusual`, true or false,
  with `background_bike_crashes`, what a similar intersection would usually
  have. The maps draw the marked ones and apply no rule of their own.
- **`recorded_crashes`**, police crash records in California's SWITRS layout, as
  TIMS exports them:

```yaml
recorded_crashes:
  crashes: crashes.parquet   # CASE_ID, ACCIDENT_YEAR, COLLISION_SEVERITY,
                             # BICYCLE_ACCIDENT, and points (or POINT_X/POINT_Y)
  parties: parties.csv       # optional: CASE_ID, PARTY_TYPE, PARTY_AGE
```

Git ignores `*.local.yaml`. Every run adds that file's layers to the config's
own, and the log and report name the local layers used. A run with none says so.
`run --no-local` leaves the private file out, for outputs made from public data
alone.

## Hand corrections

Sometimes OpenStreetMap is wrong for one study in a way no published layer
fixes: a school's rear path is tagged as a footway though students ride it, a
gate is missing, a new bike lane isn't mapped yet. Put such corrections in a
YAML file and name it in the study config with `overrides: fixes.yaml`. Each
entry says what is wrong, how you know, and does one thing:

```yaml
- id: school_rear_path              # unique; recorded in override_id on every link it touches
  reason: Students ride this path to the rear gate; OSM forbids cycling on it.
  source: Site visit, 2026-09-14
  change:
    ways: [220817221]               # OSM way numbers: every piece of each way
    set: {bike_allowed: true}

- id: closed_alley
  reason: Gated at both ends since 2025.
  source: City notice
  remove:
    links: [w123456-2]              # or single pieces, by link id
    # near: [-122.11, 37.38]        # optional: only pieces within near_m (30 m)

- id: path_to_gate
  reason: A paved path to the north gate that OSM lacks.
  source: Aerial photo, 2026
  add:
    line: [[-122.1101, 37.3802], [-122.1098, 37.3805]]   # lon, lat
    set: {highway: footway, bike_allowed: false}

- id: slow_signal
  reason: This light holds riders much longer than most.
  source: Timed on site, 2026-10-02
  signal:
    near: [-122.1105, 37.3790]      # every signal within near_m (30 m)
    set: {extra_wait_s: 40, right_on_red: false}
```

`set` can change `name`, `highway`, `lanes`, `speed_mph`, `traffic_aadt`
(vehicles a day, or `unknown` to set a wrong count aside), `bike_facility`
(none, lane, track, path, boulevard), `sidewalk`, `oneway`, `oneway_bicycle`,
`bike_allowed`, `ped_allowed` and `car_allowed`; `oneway` and `oneway_bicycle`
take OSM's `yes`, `-1` (against the drawn direction) or `no`. For a signal it
can change only `extra_wait_s`, how much longer than an ordinary signal it holds
riders, and `right_on_red`. An added link starts as a path open to walking and cycling, and each
end attaches to the nearest street node within `attach_m` (15 m). If a link
already joins the same two nodes, the new one is split at its middle so
both stay in the route choice.

Way numbers are on openstreetmap.org and in a run's `links.parquet`; link ids
(the pieces of a way between intersections, such as `w123456-2`) are only in
`links.parquet`.

An entry whose ways or links are no longer in the streets stops the run with
an error, and a change that the streets already have is logged as a warning,
so when OSM is fixed upstream you find out and can retire the entry.
Corrections apply after local layers, so they have the last word.
[`config/overrides/los_altos.yaml`](config/overrides/los_altos.yaml) is a
worked example, including notes on corrections that turned out not to be
needed.

## Data and credits

- Streets and paths: © OpenStreetMap contributors, ODbL, via Geofabrik.
- Buildings: © OpenStreetMap contributors, Overture Maps Foundation, ODbL.
- Population and households: US Census Bureau, 2020 Census (public domain).
- Elevation: USGS 3D Elevation Program (public domain).
- Traffic counts: FHWA Highway Performance Monitoring System, as reported by
  each state DOT (public domain). Set `area.traffic_counts: none` to skip them.
- Jobs (with `network_flows`): US Census Bureau, LEHD Origin-Destination
  Employment Statistics, LODES 8 (public domain).

Outputs made from OpenStreetMap or Overture data must carry those credits.

## The demo town

[`walkbike_routes.demo`](src/walkbike_routes/demo.py) makes up a small town for
tests and the demo. It is a grid of streets with:

- two arterials, signals, a bike lane and a path;
- a corner with no recorded sidewalks;
- a hill, homes, a school with two gates, and a downtown.

Nothing in it describes a real place.

## License

MIT. See [LICENSE](LICENSE).
