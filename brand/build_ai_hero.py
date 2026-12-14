#!/usr/bin/env python3
"""Guide hero backgrounds, generated with Cloudflare Workers AI (FLUX.1 schnell).

    python3 brand/build_ai_hero.py --list
    python3 brand/build_ai_hero.py --slug for-parents-run-the-numbers
    python3 brand/build_ai_hero.py --slug <slug> --dry-run     # prompt only, no call

WHY FLUX.1 [schnell] AND NOT FLUX.2. schnell is Apache-2.0: commercial use of
the model and its outputs is unrestricted. FLUX.2 [dev] is the better model and
is the only one of the two that takes width/height, which a 3.5:1 banner
actually wants -- but it ships under the FLUX Non-Commercial License, Black
Forest Labs directs commercial use to their own API or a paid licence, and
whether consuming it through Cloudflare's hosting clears that is ambiguous.
worthmydegree.com is public. Apache-2.0 removes the question and the price is
one crop, because schnell takes no dimensions and returns ~1024x1024.

    https://developers.cloudflare.com/ai/models/@cf/black-forest-labs/flux-1-schnell/
    https://bfl.ai/legal/non-commercial-license-terms

WHAT THIS MUST NEVER GENERATE. This project's entire claim is real federal data
rather than guesses, and the parent guide carries two dozen figures each checked
against the code. A generated image is DECORATION AND NEVER EVIDENCE: no charts,
no numbers, no dashboards, no screenshots of an interface that does not exist.
A plausible-looking fake graph on this site would undermine the one thing the
whole thing refuses to do. Prompts stay on people, desks, light and texture.

WHY BUILD TIME AND NOT REQUEST TIME. The output is a committed PNG served like
every other asset. Generating per request would cost money per view, make a page
render depend on Workers AI being up, and return a different picture every time.

REPRODUCIBILITY. Every entry in PROMPTS pins a seed and a step count, so an
image can be regenerated exactly. That matters here: `build_guide_graphics.py`
is byte-identical across runs, which is what lets a change in output size mean
something rather than being compression noise. Do not edit a prompt in place
without changing the seed too, or the recorded pair stops describing the file.

HOUSE RULE: EVERY HERO CARRIES A FINANCIAL CALCULATOR, IN FOCUS. Not a phone,
not a laptop, not a generic desk calculator seen from across the room: a
financial calculator, close enough to read as one. It is the object that says
what this site does at a glance, it survives being cropped to a card thumbnail,
and it is the one prop that ties twelve otherwise unrelated photographs into a
set. A prompt without one is incomplete; say so in review.

COST. 1024x1024 at 4 steps is 4 tiles plus 4 steps, about $0.00065 an image.
"""
import argparse
import base64
import io
import json
import os
import re
import ssl
import sys
import uuid
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from build_guide_graphics import (                           # noqa: E402
    STATIC, compose_hero, compose_og_card)
from workers_ai import (                                     # noqa: E402
    MODELS, NON_COMMERCIAL, credentials, generate)

ROOT = Path(__file__).resolve().parent.parent
# 464 not 460: the FLUX.2 models want dimensions on a multiple of 16, and this
# is the nearest to the 3.5:1 band the template expects.
BAND = (1600, 464)

MODEL = MODELS["klein4b"]

# (prompt, seed, steps). Seed and steps are part of the record, not defaults.
PROMPTS = {
    "professional-school-debt": (
        # The guide is about a long training road with a limit partway along
        # it, so the picture is a long corridor with one coat waiting by a
        # door. Doors, floor seams and ceiling lights are the hard edges
        # klein4b draws well. A coat is the one prop at risk of carrying
        # writing (an embroidered name), so the prompt rules it out by name.
        "A long empty hospital corridor at early morning, polished pale floor "
        "reflecting a line of ceiling lights, a row of identical closed wooden "
        "doors receding along one wall, a single plain white coat hanging on a "
        "hook beside the nearest door, cool soft light from a window at the far "
        "end, nobody in frame. Documentary photography, muted cool colour, "
        "quiet and still. No text, no signs, no name badge, no embroidery, no "
        "people.",
        20261115, 4),
    "is-college-worth-it": (
        # The guide's answer is a spread rather than a yes: most rows come
        # out ahead, some take longer, a few never do. So the picture is one
        # room of identical seats with the light reaching some rows and not
        # others. Seats, windows and steps give klein4b the hard edges it
        # draws well, and nothing in frame can carry writing. Nobody in it.
        "A large empty university lecture hall seen from the back row, tiers "
        "of identical wooden folding seats stepping down toward a plain front "
        "wall, low late afternoon sun through tall side windows falling across "
        "some rows and leaving others in shadow, nobody in frame. Documentary "
        "photography, muted warm colour, quiet and still. No text, no legible "
        "signs, no screens, no people.",
        20261114, 4),
    "fafsa-family-business-and-farm": (
        # The guide is about a family business and the farm a family lives on
        # leaving the aid formula. A workshop by a window onto fields carries
        # both without a storefront, whose sign would carry writing. Bench,
        # pegboard and window frame are the hard edges klein4b draws well;
        # tools are ruled out of carrying labels by name.
        "A small family workshop in a farmhouse outbuilding, a worn wooden "
        "workbench under a wide multi-pane window, hand tools hanging neatly "
        "on a pegboard wall, a coffee mug and a pair of work gloves on the "
        "bench, plowed fields and a distant barn through the window in soft "
        "early morning light, nobody in frame. Documentary photography, warm "
        "muted colour, quiet and still. No text, no labels, no signs, no "
        "logos, no people.",
        20261116, 4),
    "satisfactory-academic-progress": (
        # The guide is about aid that stops partway through a degree, so the
        # picture is a pause on the way up: a backpack set down on a campus
        # stairwell landing. Not exams or a transcript, which carry writing.
        # Steps, a handrail and a tall window are the hard edges klein4b
        # draws well. Nobody in frame.
        "A wide concrete stairwell in a college building, a canvas backpack "
        "and a folded jacket set down on a landing halfway up, a steel "
        "handrail climbing past a tall window, late afternoon light falling "
        "across the steps, nobody in frame. Documentary photography, muted "
        "warm colour, quiet and still. No text, no labels, no signs, no "
        "logos, no people.",
        20261118, 4),
    "after-the-save-deadline": (
        # A deadline that has quietly passed: an empty desk by a rainy window
        # at night. No paper, phone or calendar, all of which draw writing.
        # THE PUBLISHED HERO IS NOT THIS RENDER: the author supplied a Gemini
        # image of the same scene (with a figure at the desk), composed
        # through compose_hero as guide-hero-after-the-save-deadline-gemini.png.
        # Re-running this entry writes the klein4b file and does not touch it.
        "A small apartment desk by a tall window at night, a single warm "
        "desk lamp switched on, a potted green plant beside it, rain "
        "streaking the glass with blurred city lights behind, an empty "
        "wooden chair pushed in, nobody in frame. Documentary photography, "
        "muted cool colour with one warm light, quiet and still. No text, "
        "no writing, no paper, no phone, no screens, no calendar, no "
        "labels, no logos, no people.",
        20261213, 4),
    "masters-and-doctorate-after-grad-plus": (
        # The guide is about graduate school priced against a fixed federal
        # limit, so the picture is a seminar room after class: chairs pushed
        # back from a long table, a glass of water left behind (a cup drew a
        # coffee-chain logo at seed 20261119). Books and
        # whiteboards carry writing, so neither is named. Table edges, chair
        # backs and window mullions are the hard edges klein4b draws well.
        "An empty university seminar room in the evening, a long wooden "
        "table with plain wooden chairs pushed back at angles, one clear "
        "drinking glass of water left near the end of the table, tall paned windows "
        "showing a dusk sky, warm lamp light, nobody in frame. Documentary "
        "photography, muted warm colour, quiet and still. No text, no "
        "writing, no whiteboard, no books, no labels, no logos, no people.",
        20261120, 4),
    "program-earnings-rankings": (
        # The guide is about a ranked list of programs that flattens the
        # people behind each number, so the picture is many identical things
        # and one apart. Graduation gowns, not diplomas or a newspaper: a gown
        # carries nothing klein4b can write on, and a rack, hangers and folds
        # give it the hard edges it draws well. Nobody in frame.
        "A long metal clothing rack in a plain storeroom holding a row of "
        "identical navy graduation gowns on wooden hangers, one gown hung by "
        "itself on a hook on the wall to the right, cool window light from the "
        "side catching the folds, a concrete floor, nobody in frame. "
        "Documentary photography, muted cool colour, quiet and still. No text, "
        "no logos, no tassels with lettering, no people.",
        20261018, 4),
    "california-dream-act-application": (
        # The guide is about a second route to the same place, so this is an
        # entrance rather than the closed gate that carries
        # upper-middle-class-financial-aid: steps going up, doors standing
        # open. Steps, a handrail and panelled doors are what klein4b draws
        # well, per the note in CLAUDE.md about a lawn giving it no edges.
        # NO PAPER AND NO SIGNAGE: this is a guide about an application form,
        # and a squiggle on a drawn form would read as a fabricated document.
        # A college building also naturally carries a sign, so the scene names
        # stucco and planting instead of a facade that would want lettering.
        "A wide flight of concrete steps rising to the open double doors of a "
        "public college building in early morning California light, a metal "
        "handrail down the center of the steps, a low stucco wall and dry "
        "planting along the edges, long shadows across the treads, nobody in "
        "frame. Documentary photography, muted warm colour, quiet and still. "
        "No text, no legible signs, no logos, no paper, no people.",
        20260921, 4),
    "when-a-scholarship-costs-you-money": (
        # Two envelopes, because the guide is about one piece of money
        # arriving and another quietly leaving. NO PAPER WITH WRITING ON IT:
        # klein4b puts illegible squiggles on any page it draws, and a
        # squiggle on an aid letter in a guide about aid letters would read as
        # a fabricated document. Sealed envelopes carry it instead, and a
        # sealed envelope has nothing to write on.
        "Two sealed envelopes lying on a worn kitchen table in morning light, "
        "one larger and one small, slightly overlapping, a set of house keys "
        "and a cold cup of coffee beside them, the rest of the room soft and "
        "out of focus. Documentary photography, shallow depth of field, muted "
        "warm colour, unposed. No text, no writing, no logos, no screens, no "
        "people.",
        20260913, 4),
    "refusing-to-pay-for-a-major": (
        # The conversation is over and the arithmetic is still on the table.
        # NO PAPER: klein4b writes illegible squiggles on any page it draws,
        # and a squiggle beside a guide about aid forms would read as a
        # fabricated document. The empty chair carries it instead.
        "A kitchen table at night under one warm pendant light, a financial "
        "calculator lying in the foreground in sharp focus, two mugs left "
        "where they were, one wooden chair pushed back from the table and "
        "empty, the rest of the room dark. Documentary photography, shallow "
        "depth of field, muted warm colour, unposed. No paper, no text, no "
        "screens, no people.",
        20260917, 4),
    "entry-level-hiring-and-college-roi": (
        # The set is warm interiors and one gate, so this one is a waiting
        # room: the guide is about the first year after graduation, which is
        # the year spent waiting to start. Cool and empty on purpose.
        "An empty office reception area at first light, a row of identical "
        "waiting chairs along a glass wall, polished concrete floor, one "
        "unattended desk in the background, nobody in frame. Documentary "
        "photography, muted cool colour, quiet and still. No text, no legible "
        "signs, no people.",
        20260901, 4),
    "upper-middle-class-financial-aid": (
        # Reprompted from the kitchen-counter scene: seven heroes in, the set
        # had converged on warm interiors with papers, and this one is about
        # the gate rather than the table. New seed with the new prompt, per
        # the rule above.
        "A tall wrought iron university gate between weathered stone pillars, "
        "closed, seen straight on in cool early morning fog, a long lawn and "
        "collegiate gothic buildings soft in the distance, nobody in frame. "
        "Documentary photography, muted cool colour, quiet and still. No "
        "text, no legible signs, no people.",
        20260834, 4),
    "college-roi-rankings": (
        "A kitchen counter in soft evening light, a folded newspaper lying "
        "beside a mug and a pair of reading glasses, a laptop closed nearby, "
        "shot from a low side angle with shallow depth of field, no people. "
        "Documentary photography, muted natural colour, quiet and still. No "
        "legible text, no charts, no screens showing content.",
        20260832, 4),
    "after-the-interest-profiler": (
        "A teenager at a plain desk by a window in soft morning light, seen "
        "from behind and to one side so no face is visible, a few printed "
        "pages spread out and one held mid-read, a yellow highlighter resting "
        "on the stack. Documentary photography, shallow depth of field, muted "
        "natural colour, unposed. No text legible, no charts, no screens.",
        20260831, 4),
    "for-parents-run-the-numbers": (
        "A parent and a teenager sitting together at a kitchen table in warm "
        "late afternoon light, papers and a laptop between them, seen from "
        "behind and slightly to one side so no faces are visible. Shallow "
        "depth of field, documentary photography, muted natural colour, "
        "unposed. No text, no charts, no screens showing content.",
        20260812, 4),
    "parent-plus-senior-year": (
        # Third attempt at the jars (2026-09-08). Even decline, then a
        # decline that still sloped; the model reads "four jars" as a
        # sequence. So the first three are stated as one drawing repeated
        # three times, and the fourth is the only different one. The
        # senior-year cliff: $20,000 three times, then $5,000.
        "Flat vector infographic illustration on a pale off-white "
        "background: four identical glass jars standing on one simple "
        "baseline. The first three jars are exact copies of each other, "
        "each filled to the very same three-quarters line with the same "
        "neat stack of gold coins topped by a few folded green banknotes. "
        "The fourth jar is upright and nearly empty, only three coins lying "
        "on its floor. Clean bold outlines, soft green and muted red "
        "accents, subtle shadows, generous margins. No text, no numbers, "
        "no letters, no labels, no arrows, no people. Wide letterbox frame.",
        20260916, 4),
    "community-college-first": (
        "A community college walkway on an ordinary weekday morning, a student "
        "with a backpack walking toward a low plain building, seen from behind "
        "so no face is visible. Unglamorous and everyday, documentary "
        "photography, muted natural colour, overcast light, unposed. No text, "
        "no signage, no charts, no screens showing content.",
        20260814, 4),
    "switching-repayment-plans-2026": (
        "A grown adult woman in her early thirties, full adult height and "
        "build, sitting alone at a kitchen table late in the evening after "
        "her child has gone to bed, photographed from directly behind her so "
        "that the back of her head and shoulders fill the foreground and no "
        "part of her face is visible. A high chair pushed against the wall "
        "and a few toys left on the floor behind her, a stack of opened mail "
        "and a laptop on the table. Shallow depth of field, documentary "
        "photography, muted natural colour, unposed. No children in the "
        "frame, no text, no charts, no screens showing content.",
        20260815, 4),
    # Shot from directly above, unlike the four behind-the-shoulder heroes, so
    # the guides index does not read as five photographs of the same room.
    # NOTE: klein4b puts illegible squiggle "text" on paper regardless of the
    # "No text" instruction. Checked at 4x on this one: no readable words, no
    # digits, no charts. That clears the rule at the top of this file, which
    # bans fake EVIDENCE rather than the texture of a printed page. Re-check
    # at magnification if this prompt is ever reseeded.
    "consolidating-student-loans-2026": (
        "Overhead flat lay of a dining table in flat morning light, six or "
        "seven opened letters and statements spread across the wood and being "
        "gathered into one neat stack by a pair of adult hands, a pen and a "
        "cold cup of coffee to one side, photographed from directly above so "
        "no face is in the frame. Documentary photography, muted natural "
        "colour, unposed. No text, no charts, no screens showing content.",
        20260815, 4),
    "refinancing-federal-student-loans": (
        # Seventh prompt. Same job throughout: a BLANK dark screen for
        # build_hero_composite.py to paste a real chart onto, never the
        # calculator UI itself, which a diffusion model would invent.
        #
        # THE FRAMING IS ARITHMETIC. The hero is 1600x459, about 3.5:1, so a
        # 16:9 monitor shown WHOLE can be at most ~816px wide before its height
        # exceeds the frame. Seed 20260905 left it at ~350px, a coloured
        # rectangle on a phone; 20260906 filled the frame and cropped the
        # screen's top edge, cutting the chart's own title off; 20260907 got the
        # framing right; 20260908 lost the calculator to a mouse and shrank the
        # monitor again.
        #
        # NOTHING TOUCHES THE FRAME EDGE. Every prop that has run off the side
        # so far has looked like a mistake rather than a crop, because this
        # letterbox is short enough that a half-item at the margin reads as
        # damage. Say it in the prompt rather than hoping.
        "A slim widescreen monitor seen straight on and standing on a tidy "
        "wooden desk, the whole monitor visible from top edge to base with a "
        "little space above it, filling the height of a wide letterbox frame, "
        "its screen switched off and completely blank dark grey. On the desk in "
        "front of it and sharply in focus: a financial calculator with a long "
        "printed keypad, and a yellow legal pad with a wooden pencil and a pen "
        "lying on it. A keyboard behind them and a cup to one side. Every "
        "object complete and well inside the picture, nothing touching or "
        "running off the edges of the frame, no mouse. Documentary "
        "photography, muted natural colour, unposed. No text, no charts, "
        "nothing displayed on the screen.",
        20260909, 4),
    "riding-student-loan-forgiveness": (
        # Eighth prompt, and the second built for build_hero_composite.py: a
        # BLANK dark screen that the two-panel forgiveness map gets pasted
        # onto, because the map is the guide's finding and a diffusion model
        # asked for it would invent one. Same letterbox arithmetic as the
        # refinancing hero (1600x459, so a whole screen tops out near 816px
        # wide), different room so the two guides do not share a picture. No
        # paper anywhere: klein4b writes illegible squiggles on any page it
        # draws, and a squiggle that reads as a loan statement is a fabricated
        # document on a site built on traceable figures.
        "A laptop open on a kitchen table in the evening, seen straight on, "
        "the whole laptop visible from the top of the lid to the table with a "
        "little space above it, filling the height of a wide letterbox frame, "
        "its screen switched off and completely blank dark grey. Warm lamp "
        "light from one side. On the table and sharply in focus: a ceramic "
        "mug, a pair of reading glasses folded beside the laptop, and a small "
        "potted plant a little behind it. A phone lying face down. Every "
        "object complete and well inside the picture, nothing touching or "
        "running off the edges of the frame, no paper, no papers, no "
        "notebook. Documentary photography, muted natural colour, unposed. "
        "No text, no charts, nothing displayed on the screen.",
        20260910, 4),
    "where-the-federal-money-runs-out": (
        # Ninth prompt, second attempt. The first was a campus gate, and the
        # upper-middle-class guide already has one. This guide is the map,
        # and the map's finding is geography: the blue is the interior. So
        # the picture is the road into a small college town across open
        # country, no campus, no screen, no kitchen, and nothing to read.
        "A straight two-lane highway running across flat open farmland "
        "toward a small college town on the horizon at dusk, a water tower "
        "and a few low brick buildings and a bell tower just visible in the "
        "distance, wide sky with long low clouds catching the last light, "
        "the road empty. Seen from low beside the road. No road signs, no "
        "billboards, no lettering, no cars, no people. Wide letterbox frame. "
        "Documentary photography, muted natural colour, unposed. No text "
        "anywhere.",
        20260906, 4),
    "college-money-calendar": (
        # Third hero (2026-09-08). The porch and the mailbox were
        # photographs; asked for an illustration, and a dorm room: the
        # place the calendar is about arriving at. A wall calendar hangs in
        # it as a blank grid, no month name, no numbers.
        "Flat vector illustration of a small college dorm room seen from "
        "the doorway: a single bed with a plain blanket, a wooden desk with "
        "a closed laptop and a mug, a window with a view of a brick "
        "building, a shelf with a few books, a backpack on the floor, and "
        "on the wall above the desk a blank wall calendar drawn as an empty "
        "grid of squares with no writing. Warm afternoon light through the "
        "window. Clean bold outlines, soft green and navy accents, subtle "
        "shadows, generous margins. No text, no numbers, no letters, no "
        "posters with words, no people. Wide letterbox frame.",
        20260915, 4),
    "parent-plus-slow-road-fast-road": (
        # Eleventh prompt. The guide is two roads, and the federal-money
        # hero already owns a single road into a town. So: a fork in a
        # country lane, two ways, no signpost, seen from the fork itself.
        # No campus, no porch, no mailbox, no screen, nothing to read.
        "A quiet fork in a narrow country lane in late summer, the road "
        "splitting into two ways between hedgerows and open fields, one "
        "way rising gently to the left and one running flat to the right, "
        "long afternoon light, a wooden fence post at the fork with no "
        "sign on it, wide sky. Seen from low in the middle of the road at "
        "the fork. No signposts, no lettering, no cars, no people. Wide "
        "letterbox frame. Documentary photography, muted natural colour, "
        "unposed. No text anywhere.",
        20260910, 4),
    "class-of-2027-money-cheat-sheet": (
        # Twelfth prompt, third attempt. A blank sheet under a magnet, then
        # the four jars, which now belong to the senior-year guide. This one
        # is the sheet itself as an object: a clipboard with a ticked
        # checklist drawn as boxes and lines only, a mortarboard and a small
        # stack of coins beside it. No letters, no numbers.
        "Flat vector infographic illustration on a pale off-white "
        "background: a clipboard lying flat, holding a sheet with a column "
        "of five small square checkboxes, four of them ticked, each beside "
        "a plain horizontal line standing in for a line of text, a black "
        "graduation mortarboard cap resting at the top left corner of the "
        "clipboard, a short stack of gold coins at the bottom right, a "
        "pencil alongside. Seen from directly above. Clean bold outlines, "
        "soft green and navy accents, subtle shadows, generous margins. No "
        "text, no numbers, no letters, no logos, no people. Wide letterbox "
        "frame.",
        20260913, 4),
    "private-student-loan-after-you-sign": (
        # A private loan is a contract, and the guide is about what the
        # contract lacks. A signed document with two signature lines and a
        # pen, a small stack of coins beside it. No words on the page.
        "Flat vector infographic illustration on a pale off-white "
        "background: a single sheet of paper lying flat on a plain wooden "
        "desk, seen from directly above, the sheet carrying only plain "
        "horizontal lines standing in for text and two short signature "
        "lines at the bottom each with a looping scribble, a fountain pen "
        "resting across the lower corner, a short stack of gold coins at "
        "the upper right of the sheet. Clean bold outlines, soft green and "
        "navy accents, subtle shadows, generous margins. No text, no "
        "numbers, no letters, no logos, no people. Wide letterbox frame.",
        20260920, 4),
    "when-the-federal-minimum-comes-back": (
        # The SAVE forbearance ends and a federal payment comes due beside a
        # bigger private one. The picture is the decision, not the plans: two
        # envelopes on a table, one thick and one thin, and a coin jar with
        # its lid firmly on, the emergency fund that stays shut. No words.
        "Flat vector infographic illustration on a pale off-white "
        "background: a plain wooden kitchen table seen from directly above, "
        "two paper envelopes side by side, the left one large and thick "
        "with a red wax seal, the right one small and thin, a few gold "
        "coins resting on the large envelope, and to the right a glass jar "
        "full of coins with its metal lid screwed on tight. Clean bold "
        "outlines, soft green and navy accents, subtle shadows, generous "
        "margins. No text, no numbers, no letters, no logos, no people. "
        "Wide letterbox frame.",
        20260919, 4),
    "parent-plus-senior-year": (
        # Generated as the cheat sheet's second hero (2026-09-08) and MOVED
        # here the same day: the picture is the senior-year cliff. Replaces
        # this guide's original photographic hero. A flat illustration in the
        # style of a money infographic: four jars, left to right, each
        # emptier than the last and the fourth tipped over, the four years
        # of a degree running the federal money down. No words, no numbers,
        # no arrows carrying labels; the picture has to say it alone.
        "Flat vector infographic illustration on a pale off-white "
        "background: four identical glass jars in a row, left to right, "
        "the first packed full of green banknotes and gold coins, the "
        "second two-thirds full, the third one-third full, the fourth "
        "tipped over on its side and empty with a single coin beside it, "
        "each jar standing on a simple baseline. Clean bold outlines, soft "
        "green and muted red accents, subtle shadows, generous margins. "
        "No text, no numbers, no letters, no labels, no arrows, no people. "
        "Wide letterbox frame.",
        20260912, 4),
    "parent-plus-senior-year-parts": (
        # Source parts for the senior-year hero, composed afterwards by
        # brand/compose_jars.py. Three prompts for "four jars, the first
        # three identical" all came back as a decline; the model reads four
        # jars as a sequence. So: two jars only, three copies of the full
        # one then the other. Second version (2026-09-08): the right jar is
        # a QUARTER full, not empty. The cliff is $5,000 against $20,000,
        # money left rather than none.
        "Flat vector infographic illustration on a pale off-white "
        "background: exactly two identical glass jars side by side on one "
        "simple baseline with a wide gap between them. The left jar is "
        "three quarters full of a neat stack of gold coins topped by a few "
        "folded green banknotes. The right jar is upright and only one "
        "quarter full, a short neat stack of gold coins on its floor and "
        "nothing above them. Clean bold outlines, soft green and muted red "
        "accents, subtle shadows, generous margins. No text, no numbers, "
        "no letters, no labels, no arrows, no people. Wide letterbox frame.",
        20260918, 4),
    "repayment-plans-2026-what-changed": (
        "Two nearly identical printed forms lying side by side on a plain desk "
        "in flat window light, one slightly out of alignment with the other, a "
        "pen resting across the corner of the left one, an adult hand just "
        "entering the frame from the right. Photographed from above at a slight "
        "angle so no face is in the frame. Documentary photography, muted "
        "natural colour, unposed. No text, no charts, no screens showing "
        "content.",
        20260819, 4),
    "for-counselors-the-money-conversation": (
        "A small high school counselor's office in late afternoon light, two "
        "chairs turned toward each other across a corner of a desk, a student's "
        "backpack on the floor, seen from behind and to one side so no faces "
        "are visible. Shallow depth of field, documentary photography, muted "
        "natural colour, unposed. No text, no charts, no screens showing "
        "content.",
        20260813, 4),
}


def crop_to_band(im: Image.Image, size=BAND) -> np.ndarray:
    """Centre-crop the square output to the banner, then resize.

    schnell has no width/height, so this is the only way to a 3.5:1 band. The
    crop takes the middle horizontally and sits ABOVE centre vertically: the
    subject in a photo tends to sit high, and the bottom of the band is cut away
    by the curve anyway.
    """
    target = size[0] / size[1]
    w, h = im.size
    keep_h = int(w / target)
    if keep_h > h:                       # unusually wide source; crop width
        keep_w = int(h * target)
        box = ((w - keep_w) // 2, 0, (w - keep_w) // 2 + keep_w, h)
    else:
        top = max(0, int(h * 0.30) - keep_h // 2)
        top = min(top, h - keep_h)
        box = (0, top, w, top + keep_h)
    return np.asarray(im.crop(box).resize(size, Image.LANCZOS))


def build(slug: str, dry_run: bool = False, model: str = "klein4b"):
    if slug not in PROMPTS:
        raise SystemExit(f"  no prompt for {slug!r}. Known: {', '.join(PROMPTS)}")
    prompt, seed, steps = PROMPTS[slug]
    # The model rides in the filename. Two files generated from one prompt by
    # different models are different pictures, and a shared name would let the
    # second silently replace the first with no way to tell which is published.
    name = f"guide-hero-{slug}.png" if model == "schnell" \
        else f"guide-hero-{slug}-{model}.png"
    print(f"  slug   {slug}\n  model  {model} ({MODELS[model]})"
          f"\n  seed   {seed}   steps {steps}\n  prompt {prompt[:70]}...")
    if dry_run:
        print("  --dry-run: no call made")
        return
    acct, token = credentials()
    raw = generate(prompt, seed, steps, acct, token, model, size=BAND)
    print(f"  model returned {raw.size[0]}x{raw.size[1]}")
    # flux2 returns the band already; schnell needs the crop.
    band = np.asarray(raw) if raw.size == BAND else crop_to_band(raw)
    src = compose_hero(name=name, background=band)
    dst = STATIC / src.name
    dst.write_bytes(src.read_bytes())
    print(f"  wrote {src.relative_to(ROOT)} ({src.stat().st_size:,} bytes) "
          f"-> {dst.relative_to(ROOT)}")
    write_og_card(slug, src)
    print(f"  add to the post's front matter:  hero: {name}")


def write_og_card(slug: str, hero_png: Path):
    """The link-preview card for `slug`, cropped from the hero just written.

    Emitted by the SAME command as the hero, so a guide cannot end up with a
    photograph on the page and the generic house card in every share of it --
    which is what shipped first, and which is invisible from the page itself.
    The name is what infra/build_site.py's og_image_for() derives, so nothing
    has to be declared in front matter.
    """
    card = compose_og_card(f"guide-og-{slug}.png", hero_png)
    dst = STATIC / card.name
    dst.write_bytes(card.read_bytes())
    print(f"  wrote {card.relative_to(ROOT)} ({card.stat().st_size:,} bytes) "
          f"-> {dst.relative_to(ROOT)}")
    return card


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--slug", help="which post's hero to build")
    ap.add_argument("--list", action="store_true", help="show known slugs")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the prompt and seed without calling the API")
    ap.add_argument("--model", choices=sorted(MODELS), default="klein4b",
                    help="klein4b (default; Apache-2.0, native aspect ratio) "
                         "or schnell (Apache-2.0, cropped from square). "
                         "klein9b is non-commercial and is refused.")
    ap.add_argument("--cards-only", action="store_true",
                    help="rebuild social cards from the heroes already in "
                         "static/, making no API call")
    args = ap.parse_args()
    if args.cards_only:
        # For heroes generated before the card existed, and for retuning the
        # card's own layout. Deriving from the committed PNG means this needs
        # no credentials and cannot return a different photograph.
        #
        # DRIVEN BY FRONT MATTER, not by a glob over static/. Globbing looked
        # equivalent and was not: a slug can have more than one hero on disk
        # (an older flat-navy one beside the generated photograph), both reduce
        # to the same slug, and the loop wrote the card twice with the LAST one
        # winning -- so the published card came from whichever file sorted
        # last. `hero:` names exactly the image the page renders, which is the
        # only one a preview should agree with.
        found = 0
        for md in sorted((ROOT / "content" / "posts").glob("*.md")):
            fm = md.read_text().split("---\n", 2)[1]
            hero = dict(
                (k.strip(), v.strip())
                for k, _, v in (ln.partition(":") for ln in fm.splitlines())
                if k.strip()).get("hero")
            if not hero:
                print(f"  skip {md.stem} (no hero in front matter)")
                continue
            src = STATIC / hero
            if not src.exists():
                raise SystemExit(f"  {md.name} names hero {hero!r}, "
                                 f"absent from static/")
            write_og_card(md.stem, src)
            found += 1
        print(f"  {found} card(s) rebuilt, no API call made")
        sys.exit(0)
    if args.list or not args.slug:
        print("known slugs:")
        for s, (p, seed, steps) in PROMPTS.items():
            print(f"  {s}\n      seed {seed}, {steps} steps: {p[:64]}...")
        sys.exit(0)
    build(args.slug, args.dry_run, args.model)
