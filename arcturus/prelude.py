# prelude.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""The standard environment that semantic analysis resolves against.

The standard library, Cosmos, supplies the standard kinds, properties,
directions, actions, and builtin references that a game uses without declaring
them (docs/01 appendix C). Cosmos is written in Arcturus and will be compiled
from its `.prelude` source in a later milestone (B4). Until then, this module
provides the same interface as data, so semantic analysis and the world model
can be built and checked now.

This is the one place that mirrors the Cosmos vocabulary, kept isolated and
spec-derived (docs/01 appendix C). Semantic analysis takes the environment as
an argument rather than reaching for it directly, so when Cosmos source is
compiled in B4 the analyzer can run over the real prelude AST unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# Property value types. A property's type is fixed program-wide by its declared
# default (docs/01 chapter 5).
T_BOOL = "bool"
T_NUMBER = "number"
T_TEXT = "text"
T_OBJECT = "object"
T_LIST = "list"
T_BLOCK = "block"

ALL_TYPES = frozenset({T_BOOL, T_NUMBER, T_TEXT, T_OBJECT, T_LIST, T_BLOCK})


@dataclass
class StdProp:
    name: str
    type: str


@dataclass
class StdKind:
    name: str
    parent: Optional[str]


@dataclass
class StdBuiltin:
    name: str
    type: str  # T_OBJECT for object references, T_NUMBER for counters, ...


@dataclass
class Environment:
    """The names a game may use without declaring them. Semantic analysis is
    parameterized by this so nothing about Cosmos is hardcoded in the analyzer
    itself."""

    kinds: dict[str, StdKind] = field(default_factory=dict)
    properties: dict[str, StdProp] = field(default_factory=dict)
    directions: list[str] = field(default_factory=list)
    actions: set[str] = field(default_factory=set)
    events: set[str] = field(default_factory=set)
    builtins: dict[str, StdBuiltin] = field(default_factory=dict)
    objects: dict[str, str] = field(default_factory=dict)  # name -> kind

    def is_direction(self, name: str) -> bool:
        return name in self.directions


# Standard kinds and their parent chain (docs/01 chapter 3, appendix A).
_STD_KINDS = [
    StdKind("thing", None),
    StdKind("room", None),
    StdKind("container", "thing"),
    StdKind("supporter", "thing"),
    StdKind("door", "thing"),
    StdKind("character", "thing"),
]

# Standard boolean properties become attribute candidates (docs/01 appendix C).
_STD_BOOL_PROPS = [
    "fixed", "scenery", "hidden", "concealed", "wearable", "worn", "lit",
    "edible", "named", "openable", "open", "lockable", "locked",
    # The player can get in or on it: a chair, a bed, a boat, a wardrobe.
    # Opt-in, on a container or a supporter (Stefan's ruling, 2026-12-31):
    # a shelf and a coffee tin hold things, never people. ENTER, SIT ON and
    # their kin ask for it; a story's own `move player to` does not.
    "occupiable",
    # A character's belonging the player can see (docs/01 chapter 3): in
    # scope while its holder is, examinable and referable, never takeable
    # past the holder's refusal; EXAMINE on the character names it. The
    # belongings stay private by default; this is the per-item opt-in.
    "exposed",
    # A two-state device: a lamp, a lever, a valve, a machine. The state is
    # `active` (never "on": that word belongs to handlers), flipped by the
    # library's switch defaults with honest already-on/already-off refusals
    # in the verb contract; author handlers override for flavor and then own
    # the flip. `binary` names what the thing IS, not what you do to it.
    "binary",
    # The binary state: active true/false. The library defaults flip it.
    "active",
    # Compiler-derived: a binary that also declares `lit` glows: the switch
    # defaults couple lit to active (lamp lights, radio does not). Authors
    # normally never write it; it is set for them at analysis.
    "glow",
    "visited",
    # Awards points once, automatically: a scored room on first visit, a
    # scored thing on first take (room_score / object_score, default 5 each,
    # core.prelude). The hooks fold away in a game that scores nothing.
    "scored",
    # A see-through container: you can see and reach its contents even when it is
    # closed (a glass jar). Our equivalent of Inform's `transparent`. An open or
    # `clear` container puts its contents in scope; a closed opaque one does not.
    "clear",
    # Set once the player has been shown an object (a content of an open container,
    # something taken or examined). A closed opaque container still lists the
    # contents the player has `seen`, so the player is not made to forget what they
    # put away; contents never seen stay hidden until the box is opened.
    "seen",
    # Set the first time the player takes an object; while clear, the object
    # shows its `intro` text in a room description instead of the plain listing.
    "moved",
    # A component: this thing is PART OF the thing it sits in (a lever in a
    # machine, a button on a panel). The tree carries the relation, so the
    # part follows its whole wherever it moves; the attribute grants what a
    # plain thing's insides never get: the part is in scope whenever the
    # whole is, take answers that it is part of it, and it never lists as
    # contents. Our equivalent of Dialog's #partof; declare `component` on
    # the part and place it `in` the whole.
    "component",
    # An animate agent: people, animals, robots, AIs. The conversation and give
    # verbs apply only to the animate; the character kind sets it by default, and
    # animate objects refuse being taken.
    "animate",
    # Set when the indefinite article should be "an" instead of "a". The compiler
    # derives it from the object's name (a vowel-initial name -> "an") unless the
    # author sets it explicitly, so "an apple" / "a coin" come out right with no
    # author work; declare `an` (or `an false`) only for the odd exception (an
    # hour, a unicorn).
    "an",
    # Grammatical gender for languages that need it (Spanish la/una, and the basis a
    # language pack reads for its articles). Masculine is the default; the compiler
    # derives `feminine` from a name ending in -a unless the author sets it, so
    # "la lampara" / "el libro" come out right, with an override for the exceptions
    # (el mapa, la mano). English ignores it.
    "feminine",
    # The third gender, for a language with three (German der/die/das). German has
    # no reliable spelling rule, so the author declares the article on the object
    # (der / die / das) and the compiler maps it: die -> feminine, das -> neutral,
    # der -> masculine (neither bit). Masculine is still the default, so a masculine
    # noun needs nothing. English and Spanish ignore `neutral`.
    "neutral",
    # Grammatical number: ONE object that is grammatically plural (the scissors,
    # the boots; e pluribus unum, many speaking through one). The articles and the
    # ${is x} copula read it: "some scissors", "the coins ARE gone", German's die
    # with the plural case column, Spanish los/las. NOT the plurals granule, whose
    # group words sweep several distinct (grammatically singular) objects.
    "pluribus",
    # Visible but not touchable, the open-air case: a chandelier overhead, a
    # jar on the top shelf, a plane still landing. `beyond` keeps the object
    # in scope and examinable while every touching action refuses ("... is
    # beyond your reach"), and it is STATE: `now jar is not beyond` when the
    # player gains the stool. Static faraway decoration needs no object at
    # all: that is a grain's job (docs/01 chapter 18).
    "beyond",
    # Pushable between rooms (PUSH CRATE NORTH): the thing rolls through the
    # exit with the player. Stefan's name (2026-07-22), the -able family.
    "shiftable",
    # A background performer (Stefan's name, 2026-07-26): its `on each_turn`
    # fires EVERY turn wherever the object is, not only in scope, and what
    # it prints while out of scope is discarded. Work follows the
    # performer's nature; prose follows scope. STATE, like beyond: declare
    # it, or arm and disarm at runtime (`now guard is restless`).
    "restless",
]

# The three German definite articles, written as bare object declarations to state
# an object's gender the way an author naturally thinks of it ("das Buch"), instead
# of an abstract attribute. The parser maps them to the gender attributes above.
# Reserved project-wide so they always mean gender; a non-German game simply never
# writes them.
_GENDER_ARTICLES = {
    "der": None,        # masculine: the default, so no bit is set
    "die": "feminine",
    "das": "neutral",
}

# Canonical verb-particle roles and their ids. A language pack declares which
# words fill each role (`particle on "an", "ein"`), and the parser's compound()
# block reads the id to remap a base verb (switch + on -> switch_on, schliess +
# auf -> unlock). on/off cover the switch family; auf/zu are the German separable
# lock words ("schliess die Tuer auf" / "... zu"). The id is what compound() tests,
# so this table is the shared contract between the dictionary and the language
# layer; keep the ids stable.
_PARTICLE_ROLES = {"on": 1, "off": 2, "auf": 3, "zu": 4,
                   "under": 5, "around": 6}

# The Z-machine colour numbers (Standard 1.1 section 8.3.1), as the author-facing
# names of the zcolor statement and the say.<colour> form. "default" asks the
# interpreter for its own default colour.
# Canonical pronoun roles and their ids: the compiler contract the dictionary
# writes and the language layer's blocks read (the same shape as the particle
# roles). A pack maps its own words onto the slots (`pronoun her "sie"` in
# German, where grammatical gender rules) and its note_pronouns block decides
# which slot a resolved noun lands in.
_PRONOUN_ROLES = {"it": 1, "him": 2, "her": 3, "them": 4,
                  # The pronominal adverb (docs/01 chapter 21): German damit,
                  # darauf, darin, the fused preposition-plus-referent. Never
                  # phrase content: the pack's resolver binds the freshest
                  # non-animate referent and splices the word out.
                  "da": 7}

# The supported multi-role pronoun words (docs/01 chapter 21), keyed by the
# sorted role pair: the German dative "ihm" reaches masculine AND neuter,
# "sie" reaches feminine AND plural. Each pair is its own role id, so the
# single-role ids (and every existing pack's bytes) stay untouched; the
# skeleton's pronoun_slot resolves a pair by recency. A new language needing
# another combination adds it here and in pronoun_slot, deliberately.
_PRONOUN_ROLE_SETS = {("him", "it"): 5, ("her", "them"): 6}

_ZCOLOURS = {
    "default": 1, "black": 2, "red": 3, "green": 4, "yellow": 5,
    "blue": 6, "magenta": 7, "cyan": 8, "white": 9,
}

# Text styles for the say/show dot (say.italic, show.bold): the
# set_text_style bit each one carries. One-shot, like the colours: the
# style is set, the text printed, and plain roman restored. No support
# guard is needed; the Standard lets an interpreter substitute a style
# it cannot draw (italic commonly renders as underline).
_ZSTYLES = {"bold": 2, "italic": 4}

# Standard value properties and their types.
_STD_VALUE_PROPS = {
    "name": T_TEXT,
    "desc": T_TEXT,
    # The object's initial appearance: shown in the room description while the
    # object sits untouched in place (until it has `moved`), in place of the
    # plain "You can see X here." Useful for set dressing and static objects.
    "intro": T_TEXT,
    # The paragraph the object ALWAYS owns in a room description, replacing
    # its listing line ("The keeper is trimming the wick." instead of "You
    # can see the keeper here."): Inform's describe, Dialog's (appearance $).
    # Unlike intro it never expires with `moved`, and a computed block
    # (`appearance block`) words it by state. The room describer checks it
    # first; hidden and concealed still suppress everything.
    "appearance": T_TEXT,
    "beyond_why": T_TEXT,
    # Article overrides, for the objects derivation cannot reach: `article` is
    # what ${the x} prints ("las" for las tijeras, "el" for el agua), and
    # `indefinite` what ${a x} prints ("unas"; English "some" for mass nouns).
    # Unset, the language layer derives as usual.
    "article": T_TEXT,
    "indefinite": T_TEXT,
    # A short state qualifier appended to the object in listings and the
    # inventory: "a fluid canister (full)". Usually computed (`tag block`);
    # printed bare, the parentheses come from the listing.
    "tag": T_TEXT,
    "words": T_LIST,
    # The plurals granule's group vocabulary: the words that name this object
    # AS PART OF A GROUP ("coins" on each coin). A plural word matching several
    # in-scope objects runs the action on each instead of asking which one
    # (docs/01 chapter 22, summon.plurals). Ignored without the granule.
    "plural": T_LIST,
    # NOTE: the `trigger` property (the #-marked entries of a `words` list,
    # docs/01 chapter 14) is deliberately NOT seeded here: every property in
    # this table is numbered in every game, and the trigger must cost
    # nothing where no words list carries the marker. Sema registers it on
    # first use instead (_collect_members).
    # NOTE: `capacity` was seeded here for months and read by NOTHING, a
    # relic from before item_cap that the handbook still blessed (auraes
    # walked into it, 2026-09-10). Removed: declaring it is an ordinary
    # custom property, and sema says so with a note naming item_cap.
    # NOTE: `item_cap` (a container's item ceiling, docs/01 chapter 6) is
    # deliberately NOT seeded here, for the trigger reason above: seeding
    # renumbers properties in every game (measured: 55 shifted bytes in a
    # capless golden). It registers on first author use; the library reads
    # it through the container_cap intrinsic behind any_container_caps.
    # The object that locks and unlocks a lockable thing (a door or chest). Named
    # `unseal_with` rather than `key` so the common vocabulary word "key" stays
    # free for a key object's own `words`.
    "unseal_with": T_OBJECT,
    # The extra rooms a fixed object is in scope in, beyond its tree location (the
    # `spans` sugar, docs/01 chapter 3). Emitted as an array of room object numbers
    # like `words`; scope reads it. Authors write `spans a, b` or `in a, b`.
    "spans": T_LIST,
    # Conversation topics (docs/01 chapter 17). Authors never write this; the
    # compiler synthesizes it from a character's `topic` declarations as the address
    # of that character's runtime topic table (objects.py emits the table, the
    # conversation granules walk it). T_LIST so it is a slot holding a pointer.
    "topics": T_LIST,
    # arc_image (B11): a room's picture, named by its resource id. The author
    # writes the id as a number (arc_image 8) or a constant that folds to one
    # (arc_image forest), so the slot holds a NUMBER that IS the resource slot:
    # the interpreter loads <id>.png, a retro build loads slot <id>. A standard
    # interpreter ignores the property; on an aware one Cosmos reads it on room
    # entry (behind the pictures-available guard) and draws the picture.
    "arc_image": T_NUMBER,
}

# Direction properties on a room, each an object defaulting to nothing.
# The nautical four (fore, aft, port, starboard) are for a vessel or a deep
# space craft, where the compass has no pole to point at (Hibernated's
# problem); their player-facing words ship in nautical.granule, opt-in, and
# like every direction the property costs nothing in a game that never
# writes an exit with it.
_DIRECTIONS = [
    "north", "south", "east", "west", "northeast", "northwest", "southeast",
    "southwest", "up", "down", "in", "out",
    "fore", "aft", "port", "starboard",
]

# Standard action names a verb grammar line can produce (docs/01 appendix C).
_STD_ACTIONS = {
    "look", "examine", "search", "take", "drop", "put", "wear", "take_off",
    "inventory", "go", "enter", "exit", "open", "close", "lock", "unlock",
    "switch_on", "switch_off", "push", "pull", "turn", "give", "show", "talk",
    "wait", "again", "insert",
    # ASK <person> FOR <thing>: a request, distinct from asking ABOUT a
    # subject. English selects it by wording (the ask verb's grammar table);
    # other packs may give it a verb of their own.
    "ask_for",
    # The rest of the standard verb set (docs/01 chapter 12). These exist as verbs
    # in the language layer, but the names must be known here too, so a handler
    # (`on touch`) or a grain line (`touch "stone"`) checks out even when a
    # program is analyzed without Cosmos (--no-cosmos, the bare IR tests).
    "touch", "smell", "listen", "taste", "eat", "drink", "attack", "climb",
    "kiss", "jump", "sing",
    # The meta verbs, same reasoning.
    "quit", "restart", "save", "restore", "undo", "oops", "score", "xyzzy",
}

# Engine-fired events, plus the catch-all (docs/01 chapters 11 and 13).
_CORE_EVENTS = {"start", "enter", "each_turn", "other"}

# Builtin references usable in any handler or block (docs/01 chapter 2).
_BUILTINS = {
    "player": T_OBJECT,
    "here": T_OBJECT,
    "self": T_OBJECT,
    "noun": T_OBJECT,
    "second": T_OBJECT,
    "turns": T_NUMBER,
    "score": T_NUMBER,
    "max_score": T_NUMBER,
    "way": T_NUMBER,  # the chosen direction's property number, set by the parser
    # The pending-paragraph flag the print layer flushes as one blank line before
    # the next text. Library-internal: upper-window drawing holds it across a
    # draw (a bar or menu print must not consume the transcript's break).
    "par_pending": T_NUMBER,
    # The pronoun referents, one per canonical role (docs/01 chapter 14): what
    # "it", "him", "her", and "them" currently mean. The language layer's
    # note_pronouns fills them as nouns resolve; scope_match reads them back.
    "pron_it": T_OBJECT,
    "pron_him": T_OBJECT,
    "pron_her": T_OBJECT,
    "pron_them": T_OBJECT,
    "grain": T_NUMBER,  # the matched scenery grain (id+1), set by the parser
    "parse_fault": T_NUMBER,  # set by the parser when a named object is out of scope
    # The parse-buffer index of the first typed word the dictionary does not
    # know at all, set beside parse_fault 4 so the turn can name the word
    # ("This story doesn't know the word ..."). Library-internal.
    "unknown_at": T_NUMBER,
    # Set by resolve_objects when the matched verb has a reversed two-noun form
    # (give/show BOB COIN): resolve_two_nouns then splits the adjacent nouns and
    # swaps the roles. Library-internal (docs/01 chapter 14).
    "two_reverse": T_NUMBER,
    # Set by the positional grammar matcher (docs/01 chapter 14) to the matched
    # line's action, so a verb whose wording selects the action (look_under
    # under noun) reaches the right handler; 0 when no table line decided.
    # Library-internal.
    "line_act": T_NUMBER,
    "meta_turn": T_NUMBER,  # set by a meta verb so the loop skips the turn pulse
    # The previous non-meta command, remembered so "again" can replay it.
    # last_here is the room it ran in, kept so a replayed scenery-grain quip
    # is refused in another room (only stored in a game with grains).
    "last_act": T_NUMBER,
    "last_noun": T_OBJECT,
    "last_second": T_OBJECT,
    "last_way": T_NUMBER,
    "last_grain": T_NUMBER,
    "last_here": T_OBJECT,
    # 1 while AGAIN is replaying a command. AGAIN restores the RESOLVED
    # operands rather than the typed words, so anything that reads the raw
    # input at dispatch time (the conversation topics: their subject lives in
    # the words, not in noun/second) needs to know it must not look there.
    "replaying": T_NUMBER,
    # The word range a grammar line's `text` slot absorbed: the SUBJECT of a
    # conversation (ASK X ABOUT <subject>, ASK X FOR <subject>). Words, not an
    # object, so the parser hands on the range and the conversation layer
    # matches it against topics. 0/0 when the command carried no text slot.
    "topic_lo": T_NUMBER,
    "topic_hi": T_NUMBER,
    # 1 when the ending was a `death`; game_over offers UNDO only then.
    "died": T_NUMBER,
    # 1 once the interpreter declared it cannot undo (Flags 2 bit 4 cleared
    # at boot, or -1 from save_undo): the undo handshake latch. The UNDO
    # verb and the death prompt consult it (loop.prelude).
    "undo_off": T_NUMBER,
    # reach-bound noun this turn, and its AGAIN memory (the any_reach fold).
    "reached": T_NUMBER,
    "last_reached": T_NUMBER,
    # mid-walk breadcrumb mode (summon.pathfinding).
    "striding": T_NUMBER,
    # anything printed since the last prompt (par_flush sets it).
    "spoke": T_NUMBER,
    # The catalog region's byte address, seeded at build (docs/01, catalogs).
    "__catalogs__": T_NUMBER,
    # 1 once a handler spoke this action's report (alter); library-internal.
    "altered": T_NUMBER,
    # oops correction: a flag and the offending word's parse-buffer index.
    "oops_ready": T_NUMBER,
    "oops_word": T_NUMBER,
    # The closed container a named-but-shut-away object sits in (open-first hint).
    "shut_in": T_OBJECT,
    # The bare-command ask: 1 when the parsed command's grammar wanted a noun
    # that was never typed (run_turn refuses with the be-more-specific line
    # before any handler runs). Library-internal.
    "incomplete": T_NUMBER,
    # The dictionary entry of the word that resolved this command's verb, so
    # author code can branch on the phrasing rather than the action family:
    # `if verb_trigger is "roll"` inside an `on push` handler. last_trigger
    # is its AGAIN twin (library-internal).
    "verb_trigger": T_NUMBER,
    "last_trigger": T_NUMBER,
    # The addressed character of the current line (summon.npcengine, docs/01
    # chapter 12): MARSHAL, GO NORTH. Written by the parser's address
    # pre-pass, consumed by run_chain's hand-off; 0 on ordinary lines. Its
    # codegen slot is appended after every other global, so games without
    # the engine keep their numbering and stay byte-identical.
    "commanded": T_OBJECT,
    # 1 while the parsed command came through a reversed prepositional line
    # (`fill noun with noun reverse`, the pour phrasing): the packs bind the
    # two slots swapped. Library-internal; written only behind the any_swap
    # fold, and its codegen slot is appended after every other global, so
    # games without such a verb keep their numbering and stay byte-identical.
    "two_swap": T_NUMBER,
    # The seat a walk is implicitly exiting (nothing otherwise): the go
    # handler runs the real exit pipeline before moving, and leave_report
    # answers with silence or foresight's promise instead of the get-off
    # line. Library-internal; written only behind the any_enterable fold,
    # and its codegen slot rides the tail so no number ever moves.
    "implicit_leave": T_OBJECT,
    # The typed posture while a seat is occupied (1 sat, 2 lay, 3 stood,
    # 0 climbed; +8 while pending between the language layer's note and
    # board_report's claim): every language pack maps its own words and
    # words its reports and foresight's exit promise by it (Stefan's
    # ruling, 2026-08-25). Library-internal; rides the tail so no global
    # number ever moves.
    "posture": T_NUMBER,
    # The typed-slot class refusal (docs/01 chapter 14): when input of the
    # wrong class matched no line, class_fault holds the slot token that
    # refused (8 number, 7 letters) and the loop speaks msg_wrong_class
    # with the resolved noun. Bit 16 marks the matcher's relaxed second
    # pass (classes ignored, so the noun CAN resolve); one global carries
    # both. Library-internal; rides the tail so no number ever moves.
    "class_fault": T_NUMBER,
    # The noun matcher's per-phrase shared state (the owner index, lever 4
    # of the Varuna finding): best candidate so far, its composite score,
    # whether it was a full-name match, and the tie flag. Written by ONE
    # block (consider_obj), read by match_phrase's tail, so the indexed and
    # the classic enumeration share the identical decision logic.
    # Library-internal; ride the tail so no global number ever moves.
    "m_best": T_OBJECT,
    "m_score": T_NUMBER,
    "m_full": T_NUMBER,
    "m_tied": T_NUMBER,
    # Set to 1 by a refusal path when a command could not be carried out, so a
    # chained line ("take lamp and go north") stops at the failed command. The
    # library's default refusals set it; a story handler can too (docs/01 chapter 14).
    "refused": T_NUMBER,
    # Command chaining (docs/01 chapter 14), library-internal: the text-buffer
    # offset where the queued rest of a chained line starts (0 when none), and
    # the full typed length chain_next restores before re-tokenizing.
    "chain_pos": T_NUMBER,
    "chain_max": T_NUMBER,
    # A noun LIST in a two-noun command ("put coin and nail in box"),
    # library-internal: the word range of the list still to run (0 = none).
    # The second is bound once; each item then runs as a full turn.
    "list_pos": T_NUMBER,
    "list_end": T_NUMBER,
    # Score notification (the NOTIFY verb; docs/01): off by default, the
    # author flips it in `on start` (change notify to true) and the player
    # verb toggles it; the whole feature compiles only when the game writes
    # this global somewhere. last_score is the turn loop's comparison point.
    "notify": T_NUMBER,
    "last_score": T_NUMBER,
    # The ambience table base (summon.ambience), library-internal.
    "__ambience__": T_NUMBER,
    # The mute buffer's byte address (restless performers): the stream-3
    # table out-of-scope prose is discarded into. 0 in a game with no
    # restless object (the buffer is not even allocated). Library-internal.
    "__mutebuf__": T_NUMBER,
    "__pathbuf__": T_NUMBER,
    # Set for the opening room description when a status bar already names
    # the room: describe_room skips its title line once (library-internal).
    "hide_title": T_NUMBER,
    # arc_image (B11), library-internal: the picture id currently on screen, so
    # describe_room only redraws when the room's picture actually changes (a
    # re-LOOK in the same room reloads nothing). 0 = no picture / initial blank.
    "shown_image": T_NUMBER,
    # Scoring (docs/01): the earned-bytes table for award sites and pools,
    # and the rank ladder table; both seeded by the compiler.
    "__awards__": T_NUMBER,
    "__ranks__": T_NUMBER,
    "__pooltab__": T_NUMBER,
    # The disambiguation ask (docs/01 chapter 14), library-internal: the tied
    # phrase's word range and winning score (so the question can list the
    # candidates), and the text offset where an answer's narrowing words are
    # woven back into the saved command.
    "ask_lo": T_NUMBER,
    "ask_hi": T_NUMBER,
    "ask_score": T_NUMBER,
    "ask_at": T_NUMBER,
    # The held tiebreak's direction for the current command (1 prefer the
    # candidate in hand, 0 prefer the one not held; TAKE wants 0).
    "tie_want": T_NUMBER,
    # Set by the parser when a typed all-word hands the command to the takeall
    # granule's expander (TAKE ALL); consumed by the turn loop.
    "all_go": T_NUMBER,
    # The plurals granule (docs/01 chapter 22): plural_go carries the matched group word
    # to the sweep, last_plural remembers it for THEM, and chain_prev holds the
    # previous chained command's action so a verb-less segment can borrow it
    # ("take lamp and box").
    "plural_go": T_NUMBER,
    "last_plural": T_NUMBER,
    "chain_prev": T_NUMBER,
}

# Objects Cosmos provides. `player` is the distinguished character instance.
_STD_OBJECTS = {"player": "character"}


def standard_environment() -> Environment:
    """Build the provisional Cosmos environment for semantic analysis."""
    env = Environment()
    for k in _STD_KINDS:
        env.kinds[k.name] = k
    for name in _STD_BOOL_PROPS:
        env.properties[name] = StdProp(name, T_BOOL)
    # `switchable` is the compatibility alias for `binary` (same property,
    # same attribute): shipped games keep compiling, new prose says binary.
    env.properties["switchable"] = env.properties["binary"]
    for name, ty in _STD_VALUE_PROPS.items():
        env.properties[name] = StdProp(name, ty)
    for name in _DIRECTIONS:
        env.properties[name] = StdProp(name, T_OBJECT)
    env.directions = list(_DIRECTIONS)
    env.actions = set(_STD_ACTIONS)
    env.events = set(_STD_ACTIONS) | set(_CORE_EVENTS)
    for name, ty in _BUILTINS.items():
        env.builtins[name] = StdBuiltin(name, ty)
    env.objects = dict(_STD_OBJECTS)
    return env
