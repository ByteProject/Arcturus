# test_sizes.py
# part of Arcturus, a programming language and compiler for the Infocom Z-machine.
# Copyright (c) 2026, Stefan Vogt.
# https://github.com/ByteProject/Arcturus

"""The size-regression gate. Smallest possible z-code is a charter objective
(docs/00 section 5), so every example's story-file size is pinned here as a
ceiling. A build that comes in SMALLER passes (lower the ceiling when an
improvement lands, so the win is locked in); a build that comes in LARGER fails,
and the ceiling may only be raised consciously, in the same commit as the change
that grew the story and with the growth explained in the commit message. That
keeps size regressions from landing silently, the same way the walkthrough tests
keep behavior regressions out.

The two conformance games are additionally checked against the PunyInform
benchmark (docs/00 section 5; the Puny Cloak of Darkness build is ~27K,
standard verb set only)."""

import os

import pytest

from arcturus import cosmos
from arcturus.codegen import generate
from arcturus.parser import parse
from arcturus.sema import analyze

# 2026-08-24 (the walk exits the seat): +60 to +128 ONLY in games
# with a supporter or container (any_enterable): a walk that starts
# on or in something now runs the seat's own exit handlers before
# moving, exactly as GET OFF runs them, silently by default; the
# foresight example also carries the promise line ('(getting off
# the bench first)'). Enterable-free games proven byte-identical.
# 2026-08-24 (kinds are kinds): adjectives and trigger +284 each,
# their chests and crates converted from the now-refused bare
# container attribute to the real kind, the price of what they are.
# 2026-08-24 (the German posture): beispiel-deutsch +284, German
# games only: the put-to-enter redirect captures which reflexive
# verb was typed and the boarding report conjugates it back (Du
# setzt dich / legst dich / stellst dich; the climbing words keep
# Du steigst), sitting not being the same as standing on top.
# 2026-08-25 (a supporter is not a container): the listing
# parenthetical splits by kind, (on which is/are ...) against
# (contains ...), darauf liegt/liegen in the nominative against
# enthaelt, encima hay against contiene; every game with a holder
# pays a little for reading as what it is.
# 2026-08-25 (the posture, everywhere): sitting, lying, standing
# on, and climbing are different acts in every language, so every
# game pays the verb_trigger bookkeeping and the posture seam
# (Stefan: a sacrifice to make); each pack words its boardings,
# leavings, and foresight exit promises by the posture taken.
# 2026-09-19 (the carried chest stays closed on paper): +28 to
# +40 everywhere: the inventory line speaks the same closed
# qualifier the room listing always had (the Pablo Martinez
# suggestion completed), in all three languages.
# 2026-09-17 (a word in two roles): beispiel-deutsch +112, German
# games only: "ein" is the ON-particle AND the indefinite article, so
# the combined noise+particle flag (the French du class, a
# translator's report) is live there and the packs' combined-flag
# arms compile; English and Spanish noise words stay plain and those
# games are byte-identical (any_noiseprep).
# 2026-09-14 (grammar object binding): +20 to +24 everywhere: a
# grammar line can bind a declared object into its first slot (the
# spell-verb idiom, `cast veznik_spell noun`), and since the put verb's
# table is universal, every game carries the matcher's token-10 compare
# and stepper width; the bound bookkeeping itself folds (any_binds), so
# games without a bound line pay only those bytes.
# 2026-09-15 (boarding leaves the seat first): +56 to +72 ONLY in
# games with a container or supporter (any_enterable): ENTER unnests
# through the real exits before boarding, the walk's own rule, so the
# lid seam rules every way out of a seat (a locked wardrobe no longer
# tunnels onto the table). Enterable-free games stay byte-identical.
# 2026-09-14 (the tree never cycles): +296 to +444 ONLY in games with
# a container or supporter (any_enterable): take_probe's why 8 refuses
# taking the thing the player is in or on (foresight exits first, the
# real exits), and put/insert refuse a thing entering itself or its
# own contents (an interpreter halts or corrupts on the self-insert).
# Enterable-free games stay byte-identical (the routing, the speak
# branch, and the seam all fold).
# 2026-09-13 (the lid gates the way out): +76 to +112 ONLY in games
# with a container or supporter (any_enterable): exiting a closed
# container now refuses through the exit_shut_refused seam on every
# path (EXIT, GET OUT OF X, the walk's implicit exit), the mirror of
# the enter side's gate; foresight opens on the promise discipline
# and a locked lid speaks the open's refusal. Enterable-free games
# stay byte-identical (the fold).
# 2026-09-13 (them is core English vocabulary): +8 to +12 in every
# English game, the dictionary entry alone; a pluribus mention now
# files under the them slot (folded without one), and "them" never
# answers "doesn't know the word" again. German and Spanish packs
# untouched (German always filed pluribus under them).
EXAMPLES = os.path.join(os.path.dirname(__file__), "..", "examples")

# Byte ceilings per example, as of arcc 0.9.0 / Cosmos 0.13.2 (2026-07-04).
# 2026-07-22 (foresight act two): the shut-container and shut-door refusal
# seams (two small core blocks and their calls) plus open_probe, the open
# handler's factored guard chain. The repairs themselves cost only
# foresight summoners.
# 2026-07-22 (buffers): +228 everywhere, pure dynamic memory. The input
# buffers grew from 60 chars / 12 words to 120 / 24 (with the oops and
# disambiguation backups that shadow them): chained lines and noun lists
# made long commands ordinary, and a German chain died at the old wall
# mid-word (the field report).
# 2026-07-22 (session verbs): +12 to +20, the VERSION verb in every game
# (the bug-report command). NOTIFY costs only games that enable it (the
# coupled rule drops the verb, the handler, and the dictionary word
# otherwise); the swear family costs only its extendedverbs selectors.
# 2026-07-22 (shiftable, pick up): +12 to +24. PICK joined the take family
# (with the up-direction remap), and the push-travel path folds away in
# games with nothing shiftable; push stays on the flag model, no direction
# grammar line needed (way binds globally), so ASK remains the one tabled
# standard verb.
# 2026-07-22 (phase 6 breadth): +160 to +228 everywhere. subject_typed is
# core now (CONSULT and infocom_talking share one scanner), typed YES/NO
# landed as standard actions with their flavor lines, and LIGHT joined the
# switch family. Consult itself costs only extendedverbs summoners.
# 2026-07-22 (noun lists): "put coin and nail in box", +508 to +636
# everywhere: the list-aware chain splitter, the per-item runner, and
# sweep_one now living in every game (each listed item is a full turn,
# the chain rule). Core grammar, no fold: put/give/show are standard.
# 2026-07-22 (foresight): the take probe, +152 to +328 everywhere. The take
# handler now refuses through take_probe + speak_take_refusal, ONE guard
# chain shared with the foresight repair so the two can never drift (the
# design ruling); every game carries the factored routines whether or not
# it summons foresight. The granule itself costs only its summoners.
# 2026-07-22 (later): the verb contract (requires, the overhaul phase 2),
# +104 to +128 everywhere: give and show declare their requirements in every
# game (requires_map, the check, minus the relocated inline animate tests).
# Unused requirement kinds fold per bit (req_*), which halved the first cut.
# 2026-07-22: every ceiling +24 to +36. The noun matcher no longer dissolves
# unknown words into the best-scoring object (GIVE MERCHANT THE XYZZYPLUGH
# resolved to the merchant; the field report), so every game carries the
# check, and the idiom fillers ("of", takeall's "from") are now declared
# dictionary words instead of tolerated garbage.
# 2026-07-25 (the sealed-take seam): +44 to +48 everywhere. The take
# handler routes its why-4 refusal through take_sealed_refused, the seam
# summon.foresight overrides to open a closed CLEAR container on the same
# promise discipline the give-chain always had (the direct take owed the
# player the same manners; the gap was found writing the foresight
# example). Unsummoned behavior is the exact old refusal; the seam block
# and one branch are the cost.
# 2026-07-26 (the bare-command ask): -260 to -444 EVERYWHERE, repriced
# down to lock the win in. The verbs overhaul's second half: the ask
# moved into the loop (one central "The verb <word> requires you to be
# more specific.", echoing the verb as typed), and the 40+ per-handler
# noun/second ask stanzas were deleted with msg_put_where and
# msg_to_whom. Custom verbs now ask like standard ones (the silence
# bug), and verb_trigger costs nothing in a game that never reads it
# (the any_verb_read fold).
# 2026-07-26 (restless, and timer stops): +4 to +8 ONLY in games that
# arm a timer (the reload word now carries the armed identity, a
# one-shot's interval negated, so `stop after/every N turns do block`
# can match the exact triple), and -4 on two examples (branch luck).
# Every game without a restless object stays byte-identical: the
# performer walk, the mute buffer, and the scope-walk skip all fold
# away behind any_restless.
# 2026-07-26 (the light watch): +90 to +110 ONLY in games where
# darkness can happen (any_dark): a turn that lifts darkness without
# moving describes the room the player can suddenly see, and a turn
# that kills the light says so (the field report: LIGHT LANTERN in
# the dark answered only the lantern's line). Always-lit games are
# byte-identical: the snapshot rides the spent undo local behind the
# fold, and DCE reclaims the watch block.
# 2026-07-27 (the spacing rule): +8 everywhere. Nothing starts flush
# under the status bar (Stefan's rule, superseding the July 18 flush
# look): two pending-break marks in the boot collapse to exactly one
# blank under the bar, and an on-start intro gets one blank each side
# of it, making true what an old comment only claimed.
# 2026-07-27 (exit noun): a few bytes everywhere. EXIT ENGINE and LEAVE
# ENGINE answered "You lost me after that.": the exit handler always
# had the noun path, the standard verb never declared the line. All
# three packs gained it (German also verlasse/verlassen), and the
# boarding idiom matrix is pinned as a test.
# 2026-08-20 (the bar paints what changed): a further +40 to +64, again in
# games WITH a status bar only. Painting the left side means blanking the row
# and writing the room name back over the blank, 74 character writes for a
# 40-cell row with 34 of its cells written twice; the arc_image contract asks
# for a bar paint after every image change (docs/08 3a), so a scene change did
# that twice in one turn and the name visibly flashed on a memory-mapped
# screen. The left side is now painted only when it actually changed, so an
# ordinary turn writes the numbers alone: 74 down to 11 at 40 columns. What the
# row shows is remembered (room, nesting, darkness, and the width it was laid
# out for) and forgotten through the same bar_unseated seam.
# 2026-08-20 (seat the status row once): +24, and +32 where the quote box or
# the conversations menu is also summoned, in games WITH a status bar only;
# every other example is byte-identical. Two interpreter authors reported the
# bar re-issuing its split_window on every paint instead of establishing the
# row once and repainting it. The bar now remembers its row and reserves it
# only after something took it away (the menu's taller window, the quote box,
# a full-screen erase through screen_ready, a restore that may have reset the
# screen), which is the bar_unseated seam in loop.prelude. The bytes buy one
# fewer opcode per turn forever, and on a memory-mapped 8-bit screen a split
# is not free the way it is on a modern terminal.
# 2026-09-10 (the worn seam, and the sealed-put parity): +32 to +72 in
# most games, more where the change is bigger. Marco's cursed clothes:
# drop, put, and insert of a WORN thing no longer bypass the take_off
# gate; the house rejects ("You would have to take the scarf off
# first."), summon.foresight takes it off implicitly, running the real
# take_off so an object's own refusal still rules. The gate folds behind
# any_wearable, so clothing-free games pay only the second half: put and
# insert now route their sealed case (a thing behind closed clear glass)
# through take_sealed_refused, the take's own seam, so foresight opens
# the box for a put too; that parity is core, priced everywhere, the
# same way the 2026-07-25 sealed-take seam was. The two Cloak of
# Darkness examples additionally summon foresight now (the original
# prints "(first taking the cloak off)" on HANG CLOAK ON HOOK, an
# implicit take_off, so the faithful port needs the granule), which is
# most of their larger growth. The `held` grammar slot is retired
# (never enforced; the verb contract is the one held spelling): no
# bytes, only the grammar.
# 2026-09-08 (put refuses what a take refuses): +36 to +56 everywhere.
# auraes found the couch: put and insert moved a noun the player was not
# holding unconditionally, so anything in scope rode into a chest, fixed,
# scenery, and characters included. Both handlers now gate an unheld noun
# through take_probe and refuse in the take's exact words (the one guard
# chain); a held thing skips the probe, the floor-to-container shortcut
# still moves takeable things in one command.
CEILINGS = {
    "features/yes-no.storyarc": 19028,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/press-any-key.storyarc": 19916,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/shiftable.storyarc": 19412,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/enhance-redefine.storyarc": 19772,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/consult-about.storyarc": 19928,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/session-verbs.storyarc": 19484,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/vary.storyarc": 21436,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/foresight.storyarc": 21088,  # 2026-12-31 repriced (-1016): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/beyond.storyarc": 23116,  # 2026-12-31 repriced (+48): occupiable: the attribute and a refusal of its own for supporters
    "features/alter.storyarc": 20208,  # 2026-12-31 repriced (-908): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/catalogs.storyarc": 20032,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/matrix.storyarc": 20368,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/direction-grammar.storyarc": 19444,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/scenery-contents.storyarc": 20100,  # 2026-12-31 repriced (-864): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/prefer.storyarc": 18876,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/trigger.storyarc": 19132,  # 2026-12-31 repriced (-836): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/adjectives.storyarc": 19768,  # 2026-12-31 repriced (-836): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/nautical.storyarc": 19920,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/npcengine.storyarc": 22208,  # 2026-12-31 repriced (-248): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/maniacswap.storyarc": 20416,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "beispiel-deutsch.storyarc": 28828,  # 2026-12-31 repriced (-924): the player gets in or on only what is occupiable; without that the code for it folds away
    "brass-lantern.storyarc": 20820,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "cloak-of-darkness.storyarc": 22032,  # 2026-12-31 repriced (-1040): the player gets in or on only what is occupiable; without that the code for it folds away
    "ejemplo-espanol.storyarc": 25528,  # 2026-12-31 repriced (-824): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/computed-properties.storyarc": 19124,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/containers.storyarc": 19760,  # 2026-12-31 repriced (-836): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/daemons-and-timers.storyarc": 21356,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/doors-and-locks.storyarc": 19792,  # 2026-12-31 repriced (-264): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/appearance.storyarc": 20160,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/as-player.storyarc": 20412,  # 2026-12-31 repriced (-868): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/components.storyarc": 19396,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/whistle.storyarc": 18776,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/lighttopology.storyarc": 20944,  # 2026-12-31 repriced (-248): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/pathfinding.storyarc": 21768,  # 2026-12-31 repriced (-248): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/perform.storyarc": 19096,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/grains.storyarc": 18884,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/handlers.storyarc": 20296,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/first-person.storyarc": 20096,  # 2026-12-31 repriced (+52): occupiable: the attribute and a refusal of its own for supporters
    "features/word-lists.storyarc": 19528,  # 2026-12-31 repriced (-248): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/grammar-bind.storyarc": 19872,  # 2026-12-31 repriced (-840): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/grammar.storyarc": 19200,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/introproperty.storyarc": 20916,  # 2026-12-31 repriced (-868): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/kinds-and-inheritance.storyarc": 19092,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/occupiable.storyarc": 21036,  # 2026-12-31 set: the occupiable showcase
    "features/on-other.storyarc": 18972,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/zcolor.storyarc": 19420,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/text-styles.storyarc": 19220,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/advanced-scope.storyarc": 21816,  # 2026-12-31 repriced (-860): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/computed-name.storyarc": 19108,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/scoring.storyarc": 21384,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/spans.storyarc": 19260,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/vehicles.storyarc": 20964,  # 2026-12-31 repriced (+48): occupiable: the attribute and a refusal of its own for supporters
    "features/success.storyarc": 19940,  # 2026-12-31 repriced (-292): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/edible.storyarc": 19588,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "features/text-slot.storyarc": 20132,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/carryweight.storyarc": 19752,  # 2026-12-31 repriced (-864): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/ambience.storyarc": 21004,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/conversations.storyarc": 20968,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/extended-verbs.storyarc": 22128,  # 2026-12-31 repriced (-836): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/infocom-interrogation.storyarc": 22384,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/quotes.storyarc": 19156,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/take-all.storyarc": 21756,  # 2026-12-31 repriced (-864): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/plurals.storyarc": 20068,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/statusline.storyarc": 19128,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
    "granules/verbose-exits.storyarc": 19068,  # 2026-12-31 repriced (-276): the player gets in or on only what is occupiable; without that the code for it folds away
}

# The z8 build of the same game: only the header version byte, the file-length
# scale, and the packed-address unit differ, so its size moves with the z5 one.
CLOAK_Z8_CEILING = 22744  # 2026-12-31 repriced (-1064): the code for being in or on something folds away

# The PunyInform-equivalent Cloak of Darkness build (standard verb set only) is
# about 27K; staying strictly under it is the charter's fairness benchmark.
PUNY_CLOAK_BYTES = 27 * 1024


def _compile(name, version=5):
    path = os.path.join(EXAMPLES, name)
    with open(path, "r", encoding="utf-8") as fh:
        # story_dir: a dir-local summon (the whistle demo's own granule)
        # resolves beside its example, exactly as arcc would resolve it.
        return generate(
            analyze(cosmos.combined_program(
                parse(fh.read(), name), story_dir=os.path.dirname(path))),
            version=version,
        )


@pytest.mark.parametrize("name", sorted(CEILINGS))
def test_example_size_ceiling(name):
    size = len(_compile(name))
    ceiling = CEILINGS[name]
    assert size <= ceiling, (
        f"{name} grew: {size} bytes against a ceiling of {ceiling}. If the growth "
        f"is intended, raise the ceiling in tests/test_sizes.py in this same "
        f"commit and say why in the commit message; otherwise find the regression."
    )
    if size < ceiling:
        # Not a failure: a smaller build is the objective. The reminder prints in
        # pytest's verbose output so the win gets locked in.
        print(f"{name}: {size} < ceiling {ceiling}; lower the ceiling to keep the win.")


def test_cloak_z8_size_ceiling():
    size = len(_compile("cloak-of-darkness.storyarc", version=8))
    assert size <= CLOAK_Z8_CEILING, (
        f"cloak z8 grew: {size} bytes against {CLOAK_Z8_CEILING}; see the ceiling "
        f"policy at the top of this file."
    )


def test_cloak_beats_the_punyinform_benchmark():
    # The charter check (docs/00 section 5): the golden game stays strictly under
    # its PunyInform-equivalent build.
    assert len(_compile("cloak-of-darkness.storyarc")) < PUNY_CLOAK_BYTES


def test_every_example_is_ceiling_tracked():
    # A new example must join the size gate in the same commit (the wave of
    # 2026-07 grew four examples that quietly skipped it). rabenstein is the
    # arc_image showcase and stays untracked, as found.
    import os
    import re as _re
    src = open(os.path.abspath(__file__)).read()
    tracked = set(_re.findall(r'"([^"]+\.storyarc)"', src))
    # The two arc_image showcases stay untracked: their size is dominated by
    # the art pipeline they demonstrate, not by library codegen.
    excluded = {"ghosts/ghosts.storyarc",  # the Blackwood port workspace: gitignored until Stefan moves it public
                "arc_image/rabenstein.storyarc",
                "arc_image/blorbenstein.storyarc",
                "arc_image/cloak-of-darkness.storyarc",
                "arc_image/blorb-of-darkness.storyarc"}
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples")
    on_disk = set()
    for r, _, files in os.walk(root):
        for f in files:
            if f.endswith(".storyarc"):
                on_disk.add(os.path.relpath(os.path.join(r, f), root))
    missing = sorted(on_disk - tracked - excluded)
    assert not missing, f"examples missing from the size gate: {missing}"
