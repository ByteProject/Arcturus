# What's new in Arcturus, and the feature roadmap

The most significant recent additions and achievements, newest work
first, with a breaking change always at the top. Five entries are kept
here; history beyond that lives in the commit log. The feature roadmap
follows below.

## What's new

- **BREAKING: the player gets in or on only what is `occupiable`.** Until
  now every container could be entered and every supporter sat on, the
  coffee tin and the bookshelf included. Now a chair, a bed, a boat, or a
  wardrobe says so with one word, `occupiable`, on the thing or on its
  kind. **What to do in an existing game:** add `occupiable` to everything
  the player should get in or on; without it, SIT ON ARMCHAIR answers
  "You can't get on the armchair." An `on enter` written only to keep the
  player out can go. A story's own `move player to` and `teleport` work
  as before. The compiler notes a holder whose handlers wait for a player
  who can no longer get in; a plain chair gets no note, so look through
  your containers and supporters. Games where nobody gets in or on
  anything lose up to 1,000 bytes (arcc 2.47.0, Cosmos 1.60.0; handbook
  chapter 6).
- **Pictures of any size, for modern games.** With `constant arc_mode = 0`
  a game for modern systems uses pictures of any shape, PNG or JPEG, and
  the interpreter takes the size from the picture. Actaea shows them in
  its window, Proteus on the web page, and `arcimg pack` packs them. The band modes 9 and 12 remain
  the choice for pictures that should reach every supported retro machine
  as well (arcc 2.50.0, Actaea 2.3.0, arcimg 2.4.0, proteus 1.1.0;
  handbook chapter 20, docs/08 point 2a).
- **Questions and typed input.** `yes_no` asks the player a question and
  insists on an answer: `if yes_no` after the question, asked again until
  it is a yes or a no. What the player types into a `number`, `letters`,
  or `anychar` slot now stays with the command, so AGAIN dials the same
  number again. And `perform` refuses a number where an object belongs,
  which used to end the story (arcc 2.48.0 to 2.49.0, Cosmos 1.61.0 to
  1.62.0; chapters 14 and 15).
- **Rules for what the player does: `as player`, in any game.**
  `on take as player` stands free and runs before the thing's, the room's,
  and the story's own handlers, which is what a tutorial needs: `on other
  as player` catches everything the player tries. In a maniacswap game the
  same words on a character give each body its own ways (arcc 2.36.0 to
  2.46.1, Cosmos 1.51.0 to 1.59.3; chapter 13).
- **The room description has a fixed order.** First the room, then what
  stands on and in the scenery, then the things with a paragraph of their
  own, then the sentence that lists the rest, and the characters last. An
  `intro` on a thing in or on something else is now told as well (arcc
  2.43.0 to 2.45.0, Cosmos 1.57.0 to 1.59.0; chapter 7).

## Feature roadmap

Considered and coming, in no particular order; each lands the Arcturus
way, designed on its own terms, pay-for-use as always.

- **Darkness furniture.** Darkness as a referable thing (EXAMINE
  DARKNESS answers) and EXITS refusing without light. (The status bar
  already shows darkness instead of the room name; the rest of the
  furniture is still to come.)
- **Question preservation.** A disambiguation question survives an
  interposed command: asked "which coin?", the player may take inventory
  first and then answer.
- **Local spill.** A Z-machine routine holds at most 15 locals, parameters
  and `let`s together; today the compiler refuses an over-full block with a
  clear error and the cure (move part of the work into a helper block).
  Spilling the excess to the stack automatically would lift the ceiling
  without the author ever noticing. Fifteen is a lot, but someone will hit
  it sooner or later.
