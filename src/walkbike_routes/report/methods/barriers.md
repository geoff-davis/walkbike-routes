# Barriers: where a change would open new routes

The traffic danger lists ask where routes run today. The barriers screen asks a
different question: where would one change, such as a sidewalk, a marked
crosswalk, a signal or a protected bike lane, make routes much better? It
often finds busy roads at the edge of a catchment that few routes use today,
because people go around them.

It works in three steps:

1. **Pick the candidate places** for each kind of change.
2. **Make the change on the map, one place at a time,** and work out
   everyone's routes again with the same route model.
3. **Add up the route cost saved** by everyone whose best route gets
   cheaper, and rank the places by it.

It is a screen for where to look, not a design or a cost estimate.

## The changes tried

Each kind of change is screened and ranked on its own, so a sidewalk is
never ranked against a signal.

| Change | Mode | What changes on the map |
| --- | --- | --- |
| Sidewalk | walking | a street with no known sidewalk gets one |
| Marked crosswalk | walking | an unmarked crossing gets paint |
| Signal or crossing beacon | walking, cycling | a crossing of a busy road without a signal gets one |
| Protected bike lane | cycling | a stressful street (traffic stress 3 or 4), or any street with 10,000 or more vehicles a day and no protected lane, gets one |

A beacon is treated as a signal: the route models have no separate term for
one.

## Step 1: candidate places

Streets that a change would improve are grouped into sections of one
street. Crossing changes are tried at each crossing and junction. To keep
the work manageable, everyone is first routed with every candidate changed
at once; the places that carry most of that flow are then tried one by one.

## Step 2: one change at a time

Each candidate is changed alone, and the routes are worked out again with
the same route model and the same homes as before (see
[how the routes are worked out](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/routes.md)).
The change affects only what the model charges for. In the walking model, a
signal removes the penalty for crossing without one; the wait at the signal
adds to the clock time but not to the route cost.

## Step 3: route cost saved

**Saved, per person:** the drop in the cost of their best route, in
route-cost minutes. Route cost counts stress as well as time, so a change
can save route-cost minutes without saving any clock time, by making the
route calmer.

**Who counts:** each home counts as its weighted trips, as on the map.
Those *helped* are everyone whose best route gets at least half a
route-cost minute cheaper: a smaller gain is within what the model can tell
apart. It still counts in the minutes saved. A signal, a marked crosswalk or a bike lane needs only
a quarter of a route-cost minute. A signal or crosswalk removes one crossing's fixed penalty. In the adult
models a signal saves a rider crossing a road of 10,000 to 20,000 vehicles a day at
most 23 seconds, and marking the crossing of one mid-size street saves a walker 21,
so neither could reach half a minute there. A bike lane saves so much per mile, so
a short one has the same trouble. Sidewalks keep half a minute. A run saved without that figure counts everyone whose route gets cheaper.
They include people who do not use the place today but would switch to it once it is changed.
Only homes within the longest trip counted count. Where a map offers a
shorter longest trip, the search is run again for the homes within it, so
each choice has its own list: a change that helps only people farther away
is not on the shorter one's list.

A walking signal or crosswalk is left off where all it crosses is a turning road or ramp
with no traffic count, assumed to carry under 5,000 vehicles a day.

**Ranking:** places are ranked by the total saved. A whole street is listed
once, with its biggest single section beside it, and places
that save almost nothing are left out.

## A worked example

A home with 6 children aged 5 to 10 is 530 m from their school by the
direct way, which crosses an arterial road with no signal. The signal is a
few blocks away. Costs are from the children's walking model
(`walk/broach-2016-child`), where a turn counts as 54 m more and crossing an
arterial without a signal as 145 m more.

| Route | Length | What it passes | Route-cost minutes |
| --- | --- | --- | --: |
| D, direct | 500 m | 1 turn, crosses the arterial with no signal | 10.4 |
| E, by the signal | 800 m | 3 turns, crosses at the signal | 14.3 |

The model sends the children the direct way, D. A crossing with no signal
on a busy road is exactly what a parent may not let a child do, which is
why the traffic danger lists flag it and the barriers screen asks what a change would
save.

**The change: a signal or beacon where D crosses.** The crossing penalty
goes, so D now costs 8.3 route-cost minutes, 2.2 less than before.

- The trip is 530 m, 0.33 miles. About 64% of children's walking trips to
  school are at least that long, so the home counts as 6 × 0.64 = 3.8
  weighted trips.
- Saved: 3.8 weighted trips × 2.2 minutes, about 8.3 route-cost minutes
  (8.4 from the rounded figures).

Every other home whose best route crosses there adds its own saving, and
the total ranks this crossing among the other crossings screened for a
signal.

**A change that saves nothing here.** On the
[routes page's example](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/routes.md#a-worked-example),
a sidewalk on the road with none (route C) would bring C down from 23.6 to
14.1 route-cost minutes. Route A still costs 13.7, so that home's best route
is unchanged and it adds nothing to the sidewalk's total. Homes for which
that road is the best way would.

## Limits

- Each change is tried alone. Two changes together may save more, or less,
  than the two totals added.
- Homes keep the trip-length weight of their present route, not of the
  shorter route after a change, so a change that brings people closer is
  under-counted.
- A home keeps the end of its street it joins today, even if a change would
  make the other end better.
- The savings are route-cost minutes from models estimated on adults in
  Portland, with hand-set changes for children (see the
  [routes page](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/routes.md#limits)).
- It says nothing about whether a change is feasible, what it would cost,
  or how many more people would walk or cycle.

## More detail

- [The changes tried and how each is modeled](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#improvement-screens-and-overlap)
- [Route-cost minutes](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/routing-methods.md#route-cost-minutes)
- [Next: data, checks and limits](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/data.md)
