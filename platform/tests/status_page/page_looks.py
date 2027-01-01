"""What a reader sees of the page, as a table: `test_browser_look.py` measures it in a real browser.

A row is `selector | fact: value; fact: value`. It holds for every element the selector draws, in both themes.
The facts are those of `page_look.js`: lengths in px, a colour by the name of its token, `review/13` for
thirteen per cent of a colour over the card. In a value, `-` is any word and `24+` is 24 or more; in a
selector, `.{review free}` is one row per state, and `@` its name in the value. `//` starts a comment.
Change a value here when the design changes. How the style is written changes nothing.
"""

import re

type Rows = list[tuple[str, dict[str, str]]]

# Two lengths are the same within this many px: a text is not as wide in every font.
NEAR = {"pen": 0.1, "line": 0.1, "under": 0.1, "ring": 0.1, "off": 1.0, "even": 1.0}


def read(table: str) -> Rows:
    """The rows of a table, one per state for a row that names several."""
    rows: Rows = []
    for line in table.strip().splitlines():
        if line.startswith("//"):
            continue
        selector, facts = line.split(" | ")
        states = re.search(r"\{(.*?)\}", selector)
        for state in states[1].split() if states else ["@"]:
            said = (fact.replace("@", state).split(": ", 1) for fact in facts.split("; "))
            rows.append((selector.replace(states[0], state) if states else selector, dict(said)))
    return rows


def _same(expected: str, seen: str, near: float) -> bool:
    if expected in ("-", seen):
        return True
    try:
        if expected.endswith("+"):
            return float(seen) >= float(expected[:-1]) - near
        pairs = zip(expected.split("/"), seen.split("/"), strict=True)
        return all(one == two or abs(float(one) - float(two)) <= near for one, two in pairs)
    except ValueError:
        return False


def says(fact: str, expected: str, seen: str) -> bool:
    """Whether an answer of the page is the one expected, word by word."""
    words, answer, near = expected.split(" "), seen.split(" "), NEAR.get(fact.split(" ")[0], 0.6)
    return len(words) == len(answer) and all(_same(*both, near) for both in zip(words, answer, strict=True))


# (page, widths, moment): what it looks like. The pages and the moments are in `test_browser_look.py`.
LOOKS = {
    ("full", "390 800 1280", ""): """
// the page and its head
body, .figure strong, dl.states dd | figures: tabular-nums
body | on: page
header | in body: 0 0 0 -
header h1 | text: 20/21 680 ink -0.9; lines: 1
header .name-row > p | beside: 16
header nav a:not([aria-selected="true"]) | text: 13/18.9 400 soft
header nav a[aria-selected="true"] | text: 13/18.9 650 ink; under: 1 solid ink
.read-line time | text: 13/18.9 400 soft mono
header > .theme | line: 0 none ink; round: 8; on: none
.question:not(.sr) | text: 15/21.8 400 soft; below: 0
.term | rule: underline dotted 1 3; on: none
.unread:not(.run-cell) | round: 8; pad: 17 - - -; line: 1 dashed edge
:is(ul, ol):not(.life ~ ul, .more ul, .changed ul, #guide section ul) | bullet: none
button:not(.term), summary, .cycle-pile | cursor: pointer
header nav a | off li: 0
header nav ul | scrolls: auto auto
header nav li:first-child a | pad: 4 - 4 -
footer a, .merges .request a | pad: 0 - 0 -
header nav a::after | in a: 0 43 0 1; faint: 0
footer | below: 40
// overview
.said > .pen | in .said: 0 - 0 0; pen: waiting 1.5 none
.needs-card | below: 16; on: card; shadow: lift; round: 8; line: 1 solid waiting
ul.needs > li.of | in .needs-card: 17 - 17 -
.needs > li[data-key]::before | round: 8; align: center
details.need > summary | starts: 17; lines: 2
details.need > summary::before | size: 6 6; under: 1 solid soft; turn: -45
.more-needs > summary | pad: 17 - - -; text: 13/18.9 400 soft
.more-needs > summary::before | turn: -45; under: 1 solid soft; size: 6 6
.unread-line | text: 13/18.9 400 ink
.cycle-name | text: 13/18.9 400 soft; in .cycle: 0 0 0 -
.cycle > .figure strong | text: 30/43.5 680 ink -1.2
.stack | size: 128 144
.standing > dl.states | in .standing: 144 0 0 0
dl.states dt | gap: 8 -; in div: 0 - - 5.5
dl.states dd | text: 17/24.7 650 ink; in div: - 4 0 4
dl.states .{free progress review done} .i | pen: @ 1.9 none
dl.states .unknown .i | pen: edge 1.9 none
.stack .done path:not(.mark, .check) | pen: ink 0.8 done
.stack .{review progress} path | pen: ink 0.8 @/55
.stack .free path | pen: ink 0.8 free/25
.stack .unknown path | pen: edge 0.8 dashed card
ul.days > li | round: 2
ul.days > li.past | on: soft
ul.days > li.today | on: ink
ul.days > li:not(.past, .today) | on: dot
.dates | text: 13/18.9 400 soft; below: 12
.tokens-line | text: 13/18.9 400 soft; below: 8
.needs > li.of | pad: 48 0 - -
.stack path | nib: round none
.pen path | nib: round non-scaling-stroke
// map
.map | in #overview: 0 - 0 -; on: sunk drawn; round: 14; below: 24+
.map > h3 + p | text: 15/24 400 ink
.when | text: 13/18.9 600 soft
.lot | round: 14; on: card
.lot:is(.accepted, .done) | line: 1 solid line; shadow: lift
.lot.review | shadow: lift; line: 1 solid review
.lot.progress | line: 1 solid progress; shadow: lift
.name strong:not(.names) | text: 15/18 650 ink; beside: 8
.name strong.names | text: 15/18 400 ink
.lot.{waiting free} .key | on: @/13; line: 1 dashed @
.lot:is(.accepted, .done) .key | on: done; text: 13/17 700 card mono; line: 1 solid done
.lot.{review progress} .key | on: @/13; line: 1 solid @
.lot:is(.deferred, .dropped, .unknown) .key | line: 1 dashed edge
.lot .is | gap: 4 0; size: - 18.8
.lot.progress .who | text: 13/18.9 600 soft
.lot:is(.accepted, .done) .is .i | pen: done 1.9 none
.lot.{review progress waiting free deferred} .is .i | pen: @ 1.9 none
.lot:is(.dropped, .unknown) .is .i | pen: soft 1.9 none
.i .fill | pen: none - done
.i .mark | pen: card - none
.strip | in .lot: 13 - 13 13; size: - 8
.strip > i + i | beside: 3
.strip > i | round: 2
.strip > :is(.done, .accepted) | on: done
.strip > .review | shadow: review 0px 0px 0px 1px inset; on: none drawn
.strip > .progress | on: none drawn
.strip > .free | line: 1 dashed free
.strip > .unknown | line: 1 dashed edge
.strip > .deferred | line: 1 solid deferred
.strip > .dropped | line: 1 solid soft
.lot .name a | rule: none solid 0 0
.col ul:has(> :only-child) > .lot | off ul: -0.5
.lot.waiting .key | size: 28 28
.map > h3, .shelf-label h3 | text: 17/23 650 ink -0.3
// plan
.filters | below: 16
.find input | text: 15/21.8 400 ink; on: card; round: 8
.slash | text: 13/18.9 400 soft; beside: 8; pad: 0 - 0 -; on: none
.slash kbd | round: 6; line: 1 solid line
.filters .found | below: 12
.plan-lot + .plan-lot | below: 24
.plan-lot > h3:has(.key):not(#lot-F h3) | gap: 8 0
.plan-lot > h3 | text: 20/27 650 ink -0.4; in .plan-lot: 0 13 0 -
.plan-lot.done > h3 > .key | on: done/13; line: 1 solid done
.plan-lot > .unlocks | below: 4; text: 13/18.9 400 soft
.plan-lot > .early | text: 13/18.9 400 soft; below: 4
.plan-lot > p a | text: 13/18.9 - link underline-solid; pad: 8 5 8 5
.row | size: - 44+; in .plan-lot: 0 - 0 -
.row > .id | text: 13/18.9 400 ink mono
.row > .title > .order | text: 13/18.9 400 soft
.row > .state > .word | text: 13/18.9 400 soft
.row.done .track > i.on | on: done/13
.row.accepted .track > i.on | on: done
.row:not(.unknown) .track > i:not(.on) | on: edge/12
.row.unknown .track > i | line: 1 dashed edge
.row.done .track .i | pen: done 1 none
.row.accepted .track .i | pen: card 1 none
.plan-lot.accepted > .is .i, .plan-lot.done > .is .i | pen: done 1.9 none
.row > .holder | text: 13/18.9 400 soft
.row > .pr | text: 13/18.9 400 ink mono; in .row: - - 0 -
.row > .holder:not(:empty), .row > .pr:not(:empty) | pad: 8 - - -
.row::before | turn: -45; size: 6 6; under: 1 solid soft
.is + .rows, .unlocks + .rows | below: 12
.rows | in .plan-lot: 0 - 0 -
// who
.lane-who | on: page; size: 176 -; sticks: sticky auto auto
.lane-name | text: 15/21.8 650 ink
.lane .counts | below: 0; text: 13/18.9 400 soft
.weave .now | text: 13/18.9 650 ink mono; pen: none 1 ink
.weave .day | pen: line 1 rgb(0,0,0)
.weave .today | pen: ink 1.5 rgb(0,0,0)
.weave .done rect, .weave .accepted rect | pen: done 1 done/13
.weave .check | pen: done 2 none
.tokens :is(th, td) | align: left
.tokens td | pad: 0 - 12 5
.tokens .figure | text: 15/21.8 650 ink
.token-bar | pen: none 1 soft
// history
.shelf-legend | in #history: 0 - 0 -; text: 13/18.9 400 soft; below: 13; pad: 0 0 - 0
.shelf-legend li + li | after: 16
.shelf-legend svg | in li: 0 - - 6.9
.shelf-legend li | gap: 8 -
.cycle-pile[aria-selected="true"]::before | size: 66 -; round: 6
.stand | pad: 22 0 22 2; in .cycle-pile: 0 8 0 36
.sheets .d | pen: none 1 done
.sheets .r | pen: deferred 1 url("#shelf-hatch")
.sheets .o | pen: edge 1 none
.sheets .u | pen: edge 1 dashed none
.cycle-pile .number | align: center
.cycle-pile.live .number | text: 13/18.9 650 ink
.cycle-pile .pen | in .cycle-pile: 4 - 4 4; size: 64 9; pen: ink 1.5 none
.flow > article | on: card; round: 8; shadow: lift
.flow .fact | text: 17/24.7 650 ink; below: 12
.flow li | pad: 0 - - 8; in ul: 0 - 0 -
.flow .why | text: 13/18.9 400 soft
.flow .rule | in article: 17 - 17 17; text: 13/18.9 400 soft
.run-cell.failed | pen: ink 1 ink
.run-cell.unread | pen: edge 1 dashed none
.run-mark.failed | pen: card 1.5 none
.cycle-pile::after | in .cycle-pile: 0 0 0 0
.cycle-pile | size: 72 -
.shelf-frame, .loom, .canvas | scrolls: auto auto
.shelf | in .shelf-frame: 0 16 0 0
.cycle-pile + .cycle-pile | beside: 0
.shelf-label | below: 16; size: - 150
.shelf-label h3 + p | below: 4
.flow | below: 8
.run-legend | text: 13/18.9 400 soft; below: 12
.run-legend > span | gap: 8 -
.ask > .hand | text: 13/18.9 400 soft
.flow .copy | size: 164 36+; text: 13/18.9 600 ink; on: card; round: 18+; line: 1 solid edge
.flow .copy svg | size: 16 16
.flow .ask summary | size: - 36+
summary:not(.row, .more-needs > summary)::before | turn: -45; size: 6 6; under: 1 solid soft
.flow h4 | in article: 17 17 17 -
.flow ul | below: 12
// decisions
.in-force | text: 30/34.5 680 ink -1.2; below: 16
.soft | text: 13/18.9 400 soft
.tile-legend li | gap: 8 -
.tile.adr | round: 4
.tile.pdr | round: 7+
.tile:not(i) | size: 68+ 26+
.tile.holds:not([aria-selected="true"]) | on: done/13; line: 1 solid done
.tile.late | on: deferred/13; line: 1 solid deferred
.tile.proposed | on: card; line: 1 dashed waiting
.tile[aria-selected="true"] | on: ink; line: 1 solid ink
.tile[aria-selected="true"] .rid | text: 12/12 600 page
.tile.{replaced abandoned} | line: 1 solid soft; on: none
.tile.late .i, .standing-word .i | size: 14 14
.tiles | under: 2 solid ink
.weeks-frame | scrolls: auto auto
.record | on: card; round: 8; shadow: lift
.record h3 | text: 20/27 650 ink -0.4
.elapsed > svg | size: - 8
.record-row | size: - 44+
// versions
.pair > p:not(.verdict) > strong | text: - 680 ink -
.pair > svg | pen: waiting 2.5 dashed none
.verdict > strong | text: 17/24.7 700 ink
.versions > li | in .versions: 0 - - -
.versions > li.taken::after | size: 16 16; on: done
.versions > li.new::after | size: 16 16; on: page
.versions summary | size: - 44+
.versions .here.ours | on: done
.versions .here.machine | on: ink
.versions .changed | on: card; round: 8; shadow: lift
// guide
.napkin | on: sunk drawn
.marks .num | round: 9; text: 13/13 600 card mono; on: ink
.marks::after | size: 36 0
.notes .num | text: 15/21.8 640 ink
.life > li | on: card; round: 8; pad: 13 17 13 -; line: 1 solid edge
.life ~ ul | in #guide: 0 - 0 -; pad: 20 0 0 0
#guide li.unread | text: 15/21.8 400 soft
.life .{free progress review} .i | pen: @ 1.9 none
.life :is(.done, .accepted) .i | pen: done 1.9 none
.life ~ ul .{waiting deferred} .i | pen: @ 1.9 none
.life ~ ul :is(.dropped, .unknown) .i | pen: soft 1.9 none
.road.on | on: sunk; round: 14
.step.now | on: card; round: 14; shadow: lift
.moves > button | size: - 44+
.roles > article, .group | on: card; round: 14; shadow: lift
.group summary | size: - 44+
.group dt | text: 15/21.8 650 ink
.group dd | text: 13/18.9 400 soft
#guide .marks .num | pad: - - 5.1 -
.marks | sticks: absolute 0px 2
h2:not(.sr):not(.tour h2) | text: 20/24 670 ink -0.4
""",
}
