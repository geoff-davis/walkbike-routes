# Data, checks and limits

The maps are only as good as the data behind them and the models that turn
it into routes. This page lists where the data come from, how far the
models have been checked, and what is left out.

## Where the data come from

| What | Source | Used for |
| --- | --- | --- |
| Streets, paths, crossings, signals, sidewalks, bike lanes, speed limits, lanes | OpenStreetMap contributors | the network everyone is routed on |
| People by age, households | U.S. Census Bureau, 2020 Census (Demographic and Housing Characteristics), by Census block | who travels, and from where |
| Building outlines and floors | Overture Maps | placing each block's people in its homes |
| Traffic counts | Federal Highway Administration, Highway Performance Monitoring System | traffic bands, where a count exists |
| Elevation | U.S. Geological Survey, 3D Elevation Program | hills: slower travel and climbing costs |
| How far people walk and cycle | Federal Highway Administration, 2017 National Household Travel Survey | weighting homes by trip length (weighted trips) |
| Route preferences | published GPS studies of route choice (Broach 2016; Broach, Gliebe and Dill 2011) | the route models |
| Local layers | the city or school district, where they publish them: sidewalk inventories, signals, speed limits, bikeways, school attendance areas | replacing or filling in the map; bikeways, by default, only where they show a stronger facility than the map |

Each map lists its own sources under "All sources", and each report under
its notes.

**Corrections.** Where checking a map shows the data are wrong, such as a
path that does not exist or a crossing that is closed, the fix goes in a
list of corrections kept with the study. Each says what was changed, why,
and on what evidence.

## How far the models have been checked

- **Against the published papers.** Each route model's values are used as
  printed, and tests reproduce worked examples from the papers.
- **Cycling, against recorded trips.** In central Philadelphia, routes from
  the cycling model were compared with recorded bike trips. They matched
  the riders' routes more closely than the shortest route did, but did not
  match the trips on each street any better.
- **Walking, against counts.** A preliminary comparison with pedestrian
  counts in Philadelphia mostly tested where people live and go, not which
  route they take. It says little about walking route choice.
- **Not checked:** children's routes, the children's versions of the
  models, any route model in the towns studied here, the traffic danger points
  against crashes, and the assumed signal timings.

So the maps are a careful starting point, built from published models and
open data, not a measured picture of how people travel in a given town.

## What is not modeled

- Trips that stop on the way (dropping off a sibling, a stop at a shop).
- School buses and transit.
- Weather and darkness.
- Differences between people beyond the age group.
- Real signal timings: waits are assumed, not measured.
- Car congestion.
- Whether anyone actually walks or cycles: the maps show where trips would
  go, not how many are made.

## Reading the numbers

- **Weighted trips** are people weighted by how often trips of that length
  are made nationally. They are not counts.
- **Route-cost minutes** are the model's measure of how unattractive a
  route is: clock minutes plus extra minutes for stress. They are not a
  time anyone would measure.
- **Traffic danger points** are a hand-set score of how much traffic danger
  a place has. They are not crash rates.

## More detail

- [What has not been validated](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/routing-methods.md#what-has-not-been-validated)
- [Street network rules](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#street-network-openstreetmap)
- [Local data and corrections](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#local-data-and-corrections)
- [Everything not modeled](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md#not-modeled)
- [Route model code](https://github.com/geoff-davis/walkbike-routes)
