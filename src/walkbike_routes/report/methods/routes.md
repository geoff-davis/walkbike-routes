# How the routes are worked out

The route maps show where people would walk or cycle to a destination, such
as a school, and which streets and crossings those trips would use. They are
made in three steps:

1. **Find where the people live.** For a school, that means children of
   school age; for a downtown, all residents. The counts come from the 2020
   Census.
2. **Work out how each of them would get there.** Route models from
   published research describe which routes people prefer: how much they
   avoid busy streets, crossings without a signal, turns and hills. Each
   home gets the routes those models favor.
3. **Add it up.** Each home's people are spread over its routes, and the
   amounts are added street by street. Busy lines on the map are streets
   that many routes share.

The result is *potential flow*: where trips would go if people made them by
the routes the models favor. It is not a count of trips and not an estimate
of how many people will walk or cycle.

The rest of this page goes through each step, then follows one home through
the whole calculation.

## Step 1: where people live

**Counts.** The 2020 Census counts residents for every Census block, which
in a town is usually a single city block. The count can be all residents,
households, or people of an age range, such as children aged 5 to 10 for an
elementary school. The Census reports ages in bands (5 to 9, 10 to 14, and
so on); when a school's range covers only part of a band, the share of the
band it covers is taken, in proportion to the years.

**Placing people in homes.** A block's count is shared among the buildings
in it that could be homes, using building outlines from Overture Maps, in
proportion to floor area. A three-story apartment building gets more people
than a single-story house of the same footprint. Buildings tagged as
something other than homes are left out.

**Who counts for a destination.** A destination can have an area of its own,
such as a school's attendance area; then only homes inside it count. Without
one, every home no farther than the longest trip counted is included
(step 2).

**Reaching the street.** Each home joins the nearest street or path, then
follows it to whichever end makes the trip cheaper.

## Step 2: how people would get there

### The street network

Streets and paths come from OpenStreetMap, the open map that anyone can
edit. Each street has a class (residential, collector, arterial and so on),
and often a speed limit, number of lanes, sidewalks, bike lanes and
crossings. Where a city publishes better data, such as a sidewalk inventory,
a list of signals or traffic counts, it replaces or fills in the map. Errors
found while checking the maps are fixed in a reviewed list of corrections,
kept with the study. Elevations come from the US Geological Survey, so
climbs are known.

The streets loaded cover each destination's area plus 1 km, so a route can
leave the area and come back. For a destination with no area, they cover
everything within the longer of the walking and cycling trips counted,
plus the same 1 km.

### Route models

A route model is a rule for choosing among routes, estimated from the routes
real people chose. The models used here come from studies that recorded
thousands of trips by GPS and measured how much people go out of their way
to avoid each feature of a street:

- **Walking:** Joseph Broach's model of 1,167 walking trips in Portland,
  Oregon (2016).
- **Cycling:** the model of Broach, Gliebe and Dill from 1,449 bike trips in
  Portland (2011).
- **Children:** no route model has been estimated for children. The
  children's versions take the adult models and double their penalties for
  busy streets and crossings. For walking they add a penalty for busy roads
  with no known sidewalk; for cycling, a painted bike lane takes away only a
  quarter of the traffic penalty. They use children's speeds (2.5 mph
  walking, 6 mph cycling) from a Dutch GPS study of children aged 5 to 11.
  These are assumptions, not measurements.
- **Shortest route:** a plain baseline that takes the shortest way, for
  comparison.

Each model turns every feature into a cost: a busy street counts as a longer
street, a turn counts as extra distance, a crossing without a signal counts
as a detour. The cost of a whole route is given in **route-cost minutes**:
the minutes the trip takes plus the extra minutes the model charges for what
people avoid. The model picks the route with the lowest route cost, which is
often not the shortest.

### Longest trip counted

A study sets the longest trip counted for each mode, such as 20 minutes.
A home counts only if its best route takes no longer than that by the clock, at a steady
walking or cycling speed, slowed by hills and waits at signals. Route-cost
minutes are never used for the limit.

### More than one good route

People do not all take the single best route. When two or three routes cost
nearly the same, the trips are shared among them: the cheaper a route, the
larger its share. Routes that cost more than the best by a minute, or by
10%, whichever is less, get no share. A route that mostly repeats another
counts a little less, so two near-copies of one route do not take more than
their due.

## Step 3: adding it up

**Weighted trips.** Not everyone near a school walks there, and fewer walk
from farther away. Each home's people are therefore weighted by how often
trips of that length are made, using the 2017 National Household Travel
Survey. For walking to school by children aged 5 to 10, about 75% of trips
are at least a quarter mile long, 41% at least half a mile and 13% at least
a mile. A child half a mile away counts as about 0.41 of a trip, a child a
mile away as 0.13. These weighted figures are called **weighted trips**.

**Flows.** Each home's weighted trips are split over its routes and added
street by street, over every home. That sum is the line width on the map.
The report also counts everyone within the longest trip counted in full,
without the weighting.

## A worked example

One home, three possible routes to an elementary school, worked through
with the children's walking model (`walk/broach-2016-child`) and then the
adult one (`walk/broach-2016`). The numbers are from the project's own code.

### The home

A Census block has 24 children aged 5 to 10 and four houses with the same
floor area, so each house gets 6 children. The house is 30 m from its
street.

### Three routes

All three end on the school's own street, the last 80 m, which is quiet.

| Route | Length | What it passes |
| --- | --- | --- |
| A, main road | 700 m | 620 m along a collector road with sidewalks; 1 turn |
| B, quiet streets | 760 m | 680 m on residential streets; 3 turns; crosses the collector road where there is no marked crosswalk |
| C, the road without sidewalks | 720 m | 640 m along a collector road with no sidewalk on the map; 1 turn |

### What each feature costs a child

The children's walking model counts each feature as extra meters of
walking:

| Feature | Counts as |
| --- | --- |
| Every meter walked | 1 m |
| A meter along a collector or busier road | 1.27 m |
| A meter along such a road with no known sidewalk | 2.27 m |
| A turn | 54 m more |
| Crossing a collector road with no marked crosswalk | 56 m more |
| Crossing an arterial road with no signal | 145 m more |

### Route costs

At a child's 2.5 mph, 67 m takes a minute, so:

| Route | Clock minutes | Counts as | Route-cost minutes | Gets trips? |
| --- | --: | --: | --: | --- |
| A, main road | 10.4 | 919 m | 13.7 | yes |
| B, quiet streets | 11.3 | 978 m | 14.6 | yes |
| C, no sidewalks | 10.7 | 1,585 m | 23.6 | no |

- **A** is cheapest: 620 m × 1.27, plus the quiet 80 m, plus one turn.
- **B** is longer and has three turns and an unmarked crossing, but only
  0.9 route-cost minutes more than A, within a minute of the best, so it
  gets a share.
- **C** is almost as short as A, but walking a busy road with no sidewalk
  more than doubles its cost, so it gets no trips.

### Sharing the trips

The share of each route falls off with its extra cost: in this model, every
extra minute of route cost cuts a route's weight to about a third of what it
was. A and B also share the last 80 m, which trims each one's weight a
little. The result:

| Route | Share of trips |
| --- | --: |
| A, main road | 71% |
| B, quiet streets | 29% |

### Does the home count, and how much?

- **Longest trip counted:** the best route, A, takes 10.9 minutes by the clock,
  including the 30 m to the street, within the 20 minutes counted. The home
  counts.
- **Weighted trips:** the trip is 730 m, 0.45 miles. About 47% of children's
  walking trips to school are at least that long, so the 6 children count as
  6 × 0.47 = 2.8 weighted trips.
- **On the map:** 2.0 of them go on route A's streets and 0.8 on route B's.
  Every other home in the area adds its own amounts, and the sums are the
  flows drawn.

### The same home for an adult

The adult model counts busy roads and crossings at half the child's
penalty and has no sidewalk penalty. At 3 mph, A costs 10.4 route-cost
minutes, C 10.7 and B 11.8. B is now more than a minute behind and gets
nothing; A and C share the trips, 58% and 42%. The model sends an adult
along the road without sidewalks and a child to take the quiet streets;
which one fits a given place is something to check on the ground.

### What the example leaves out

Waits at signals count in the clock minutes held against the longest trip
counted but not, in the walking model, toward route cost. Climbing a steep hill (10% or more) doubles a stretch's
cost. Cycling works the same way with its own model, which also weighs
traffic volume, bike lanes and paths, and compares routes by how much
longer they are than the best, in proportion, rather than by minutes.

## Limits

- The route models were estimated on adults in Portland, Oregon. They have
  not been checked against children's routes, or against routes in the
  towns studied here.
- The children's versions are assumptions: doubled penalties and a
  sidewalk penalty chosen by hand.
- The map data decide much of the result. A missing sidewalk on the map is
  treated as a road without one; a crossing drawn in the wrong place moves
  the routes.
- Weighted trips use national survey figures. They say nothing about how
  many people actually walk or cycle here, or would if streets changed.

## More detail

- [Each route model, its source and what was changed](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/routing-methods.md)
- [Every assumed value and where it comes from](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md)
- [Route-cost minutes](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/routing-methods.md#route-cost-minutes)
- [Distance weighting from the travel survey](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#distance-decay-walking-and-cycling)
- [Next: priority places, where routes meet traffic danger](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/risk.md)
