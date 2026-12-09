# Hedge Run

A plugin for the Pimoroni Art Matrix: a maze chase that plays itself.

<img src="hedge_run/thumbnail.png" width="256" alt="Hedge Run on the matrix">

A hedgehog gathers the berries in a hedge maze while four foxes hunt it. An acorn makes it
bristle for a while, when the foxes run from it and one it touches is sent back to the
den. Each wave is a new maze, grown at random, with quicker foxes, and every 4000 points
is another life.

The hedgehog is steered by a pilot of the skill you choose on the settings page:

| Pilot | Usually gets to |
| --- | --- |
| Beginner | wave 1 |
| Average | wave 3 |
| Skilled | wave 5 |
| Expert | wave 6 |

The better pilots notice the foxes from further off, plan further ahead so they get
wherever they're going before a fox can, and wander into trouble less. The skilled and
expert ones head for an acorn when the foxes close in, and the expert chases the foxes
while they're scared. The settings also have the game's speed and whether the score, wave
and lives left are shown.

Copy the `hedge_run` folder to `/lib/plugins/` on the board.
