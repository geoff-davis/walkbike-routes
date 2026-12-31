# Priority places: where routes meet traffic danger

The route maps find the streets and crossings that many trips would use.
This part asks how much traffic danger each of those places has, and lists
the ones to look at first. It works in three steps:

1. **Give each street and crossing traffic danger points** for what it has:
   heavy or fast traffic, many lanes to cross, no sidewalk, no marked
   crosswalk, stressful cycling, school drop-off traffic.
2. **Weigh the points by use.** A place's score is the number of people
   whose routes use it times its points, so a place with much traffic danger on a
   busy route comes before an equally dangerous one that few use.
3. **Sort places into priority and watch.** Priority places have enough
   points and enough people to look at first; every other place with points
   is listed to watch.

This follows the *systemic* approach to road safety: look for the features
that crash sites share and screen the whole network for them, instead of
waiting for crashes to happen in one place (FHWA, *Systemic Safety Project
Selection Tool*, 2013; *NCHRP Report 893: Systemic Pedestrian Safety
Analysis*, 2018). It also follows Safe Routes to School practice, which puts
places children already use first.

Traffic danger points are not crash rates, and they have not been checked against
crashes in the towns studied. The point values are hand-set.

## Step 1: traffic danger points

### Traffic bands

Traffic is put in bands by vehicles a day, as in the cycling route model:

| Band | Vehicles a day |
| --: | --- |
| 0 | under 5,000 |
| 1 | 5,000 to 10,000 |
| 2 | 10,000 to 20,000 |
| 3 | 20,000 to 30,000 |
| 4 | over 30,000 |

The band comes from a traffic count where one exists, otherwise from the
street's class (a residential street is band 0, an arterial higher).

### Streets

| Who | Factor | Points |
| --- | --- | --- |
| Cycling | traffic stress level 2 / 3 / 4 | 1 / 3 / 5 |
| Walking | no known sidewalk, on a street of band 0 / 1 / 2 or more | 1 / 2 / 4 |
| Walking | no known sidewalk and a speed limit of 35 mph or more | +1 |
| Both | among the 10% of streets with the most car trips to the same place (school drop-off), on a street that already has points | +1 |

*Traffic stress* is the standard four-level scale for how stressful a
street is to cycle on (Mekuria, Furth and Nixon, 2012): level 1 suits
children, level 4 only confident adults. It depends on speed, traffic, lanes
and bike facilities.

### Crossings

A route crosses a road at a mapped crosswalk, or at a junction where it goes
straight across, or turns left onto or off, a road with 5,000 or more
vehicles a day. Going along a road or turning right is not a crossing.

| Who | Factor | Points |
| --- | --- | --- |
| Both | the band of the road crossed | 0 to 4 |
| Both | speed limit of 35 mph or more | +1 |
| Both | 4 or more lanes to cross | +1 |
| Walking | no marked crosswalk on the map, on a road of band 1 or more | +1 |
| Both | a signal | the total × 0.25 |

At a junction the map seldom puts the crosswalk on the junction itself, so
a crossing of the road mapped within 20 m of it counts: if one is marked, the
junction has a marked crosswalk. With none mapped there, the crossing reads
"no crosswalk recorded on the map (check on site)" and keeps the point.

At a stop sign the points are not lowered: the map does not say whether a
stop is all-way, so it is taken to be for the side street only.

## Step 2: weighing points by use

**Places.** Neighboring stretches of one street with the same points for
the same reasons are joined into one place. It is named after the street
and the streets at the two ends of its whole stretch with those reasons,
whether or not routes use all of it ("Main Street: Oak Avenue to Pine
Street"), so every list names it alike. An end that meets no street takes
the nearest one within 80 m ("Main Street near Oak Avenue"). When neither
end finds one, the nearest within 300 m is used. Crossings are listed by the road crossed and the nearest
other street; a junction by every street that meets it. Two places with the
same name, in one list or a street and a crossing of one mode, say which
side each is: "(west)" and "(east)".

**People.** For a crossing, the people whose routes cross there. For a
street, the people on its busiest stretch. When homes are weighted by trip
length, these are weighted trips (see
[how the routes are worked out](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/routes.md#step-3-adding-it-up)).

**Score.** People × points. The length of a street does not count, so a
short, busy, dangerous gap counts as much as a long one.

## Step 3: priority and watch

- **Priority:** 3 or more traffic danger points, used by at least 10 people.
  A crossing with 2 or more points is also priority when at least 50 people use
  it. A crossing also meets the minimum of 10 when a signal there would help that
  many people by a quarter of a route-cost minute or more (by anything at all, in a
  run saved without that figure).
- **Watch:** every other place with traffic danger points.
- Places with no points are not listed.

Each list is numbered by score, priority places first: **S1, S2...** for
streets and **C1, C2...** for crossings. The map uses the same labels. Every
place says in a sentence why it is priority or watch, and a watch place says
what it would need to be priority.

A study can change the points and the rule; the report prints the values it
used under "Traffic danger points used".

## A worked example

Children walking to a school use two places on one road, Main Street, which
carries 12,000 vehicles a day (band 2) at 35 mph, with four lanes.

### A crossing

On their way, 40 children (in weighted trips) cross Main Street at a corner
with no signal and no marked crosswalk.

| Factor | Points |
| --- | --: |
| Band 2 road | 2 |
| 35 mph | +1 |
| Four lanes | +1 |
| No marked crosswalk | +1 |
| **Total** | **5** |

Score: 40 × 5 = 200. With 5 points and 40 people it is **priority**.

If the corner had a signal, it would have 5 × 0.25 = 1.25 points: still
listed, as watch, since it is under 3.

### A street

Farther on, 12 children walk a stretch of Main Street that has no sidewalk
on the map.

| Factor | Points |
| --- | --: |
| No known sidewalk, band 2 | 4 |
| No known sidewalk, 35 mph | +1 |
| **Total** | **5** |

If the stretch is also among the 10% of streets with the most car trips to
the school, it gets 1 more for drop-off traffic: 6 points. Score:
12 × 6 = 72. Priority.

### Where it lands

Priority crossings are numbered by score, so the crossing with 200 is ahead
of any priority crossing with less. The street is ranked in the streets'
own list.

## Car overlap

A separate map layer shows where walking or cycling trips and car trips to
the same place use the same streets. Each street gets a percentile among
the streets for its walking or cycling flow and for its car flow, and the
overlap combines the two (the square root of their product). The top 1%,
5% and 10% are marked. It shows where to look, not how likely a crash is.

## Limits

- The point values are judgments, set by hand from the guides above and
  not fitted to crashes.
- The factors come from the map. A sidewalk missing from the map counts as
  missing; a lane count or speed limit that is wrong changes the points.
- People are modeled potential trips, not counts.
- A place used by few people can still have much traffic danger; it is
  listed as watch, not dropped.

## More detail

- [Traffic danger points, tiers and the settings that change them](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#where-routes-meet-traffic-danger)
- [Car overlap](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#improvement-screens-and-overlap)
- [Next: barriers](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/barriers.md)
