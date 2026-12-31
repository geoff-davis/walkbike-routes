# How the route maps are made

The route maps show where people would walk or cycle to a destination, such
as a school or a downtown, which streets and crossings those trips would
use, and how much traffic danger each of those places has.

They show *potential* trips: where trips would go if people made them by the
routes that published research says people prefer. They are not counts of
trips, estimates of how many people will walk or cycle, or crash rates.

## In short

1. **Where people live.** The 2020 Census gives the number of people, such
   as children of school age, in every city block. They are placed in the
   block's homes by floor area.
2. **How they would get there.** Route models estimated from thousands of
   GPS-recorded trips say how much people avoid busy streets, crossings
   without a signal, turns and hills. Each home gets the routes the models
   favor, up to the longest trip counted.
3. **Adding it up.** Each home's people are weighted by how often trips of
   that length are made, spread over its routes, and added street by street.
   That is the line width on the map.
4. **Priority places: where routes meet traffic danger.** Each street and crossing gets
   traffic danger points
   for heavy or fast traffic, lanes to cross, missing sidewalks or
   crosswalks and stressful cycling. Places with enough points and enough
   people are listed as priority.
5. **Barriers.** Each candidate change, such as a sidewalk, crosswalk,
   signal or protected bike lane, is tried on the map, and places are ranked
   by how much better it would make people's routes.

## The pages

- [How the routes are worked out](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/routes.md):
  people, route models, the longest trip counted and weighted trips, with a
  worked
  example of one home's routes.
- [Priority places: where routes meet traffic danger](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/risk.md):
  traffic danger points, priority and watch, with a worked crossing and street.
- [Barriers: where a change would open new routes](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/barriers.md):
  the changes tried and how savings are counted, with a worked example.
- [Data, checks and limits](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/methods/data.md):
  sources, what has been checked, and what is left out.

## More detail

- [Route-choice methods](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/routing-methods.md):
  each route model, its source paper, what was changed and how it was
  checked.
- [Assumptions and their sources](https://github.com/geoff-davis/walkbike-routes/blob/main/docs/assumptions.md):
  every assumed value.
- [Route model code](https://github.com/geoff-davis/walkbike-routes)
