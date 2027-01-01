"""What a reader sees at some widths alone, on other pages, and once something is done to the page.

The rows are read as those of `page_looks.py`.
"""

MORE_LOOKS = {
    ("full", "390 800", ""): """
.headline | text: 34/35.7 680 ink -1.5
.row > .id, .row > .pr:not(:empty) | even: 1
.row > .title | in .row: 84 8 - -
.row > .state > .word | in .state: 0 8 0 -
.row > .holder:not(:empty) | lines: 1; below: 4
.row > .state | in .row: 20 - 0 -
""",
    ("full", "800 1280", ""): """
.dot | size: - 52+
// the page and its head
header nav li + li | beside: 12
main > .read-line | text: nothing
footer > * + * | after: 24
header nav li:first-child a | in header: - - - 13
// overview
.needs-card | in #overview: 0 - - -
.unread-line | below: 16
.standing | in .cycle: 0 - 0 98.8
.headline | in #overview: 0 0 412 -
.cycle | in #overview: - 0 0 -; size: 372 -
// map
.map | near .cycle: 24+; near .unread-line: 24+
.links .open:not(.far) | pen: waiting 1.5 dashed none
.legend | text: 13/18.9 400 soft
.legend li + li | beside: 16
.legend li | gap: 8 -0.4
.legend .met | pen: done 1.5 none
.legend .open | pen: waiting 1.5 dashed none
.col ul | in .col: 0 24 0 0
.col | size: 176 -
.col + .col | after: 48
.lot | size: - 104
// plan
.pill | gap: 4 -; round: 20
.pill .i | in .pill: 13 13 - 13
.pill:is(.done, .accepted) .i | pen: done 1 none
.choices > summary | size: nothing
.find input, .pill | size: - 40
// who
.lane-who | in .lane: 0 9 - 8
.lane .weave | beside: 12
""",
    ("full", "390", ""): """
// the page and its head
header nav li:first-child a | in header: 0 52 - 1
header nav li + li | beside: 16
header > .tour-button | in header: - 4 48 49
header > button | size: 44 44
// overview
ul.needs | in .needs-card: 17 25 17 77
ul.days > li | size: 20.8 12
.cycle > .figure | below: 16
// map
.map > h3 + p | in .map: 13 - 13 -; size: - 72
.canvas | in .map: 13 - 13 13
.links | in .field: nothing
.col::before | on: edge; size: 2 -
.col::after | in .col: 1 4 - -; round: 6; line: 2 solid ink; on: sunk; size: 12 12
.lot.progress .who | in .lot: - 45 13 -
.col ul | in .col: 24 24 0 16
.col:not(:last-child)::before | in .col: 6 10 - -10
// plan
.choices > summary | size: 343 44
// who
.axis | in .loom: 0 0 -778 -
.lane-who | in .lane: 0 9 945 -
// history
.flow li a | size: 44 44
// guide
.marks .n1 | in .napkin: 2 38 - 76
.marks .n3 | in .napkin: 2 65 - 49
.marks .n5 | in .napkin: 2 86 - 28
.notes > li:nth-child(1) | in .annotated: 20 148 0 -
#guide .marks::after | in .marks: - 99 20 33
.marks .n2 | in .napkin: - 33 38 81
.marks .n4 | in .napkin: - 65 38 49
.marks .n6 | in .napkin: - 90 2 24
""",
    ("full", "800", ""): """
.needs > li[data-key]::before | in li: 0 -3 - -1
.map > h3 + p | size: - 48
.field | in .canvas: 4 8 51 20
.links | in .canvas: 4 32 51 20
.track > i.on > .i | in i: - 5 - 5
.row::before | in .row: 2 14 - -
.lane | in .loom: 0 - -588 -
.flow > article | size: 352.5 -
.napkin | size: 376 144
""",
    ("full", "1280", ""): """
header > .tour-button | in header: - 16 52 17
.said > .pen | in .said: 0 52 0 0
.track-head | sticks: sticky 0px 2; text: 13/18.9 400 soft; on: page; in .plan-lot: 0 - 0 -
.track-head .names | in .track-head: - 8 220 8
.track-head .names > span | size: 75 -; align: center
.row:not(:has(.word)) .track | in .row: - 0 - 0
.track | size: - 44+
.row > .holder:not(:empty) | lines: 2
.row > :is(.id, .title, .holder, .pr):not(:empty) | off .row: 0
.row > .state | off .row: 0; in .row: 681 0 220 0
.row::before | off .row: 0; in .row: 2 - - -
.row > .title | in .row: 84 - 528 -
.row > .holder | in .row: 989 - 80 -
.row > .pr | in .row: 1129 - 0 -
.flow > article | size: 389.7 -
.napkin | in .annotated: - 96 280 96
.leaders path | pen: ink 1.5 none
.notes | in .annotated: 0 0 0 -
.notes > li:nth-child(1) | align: right
.life > li | size: 230.6 -
""",
    ("full", "390 1280", "opened"): """
.more-needs[open] > summary::before | turn: 45
details.need[open] > summary::before | turn: 45
.work-table > .scroll | scrolls: auto auto
.work-table :is(th, td) | pad: 0 - - -; text: 13/18.9 - ink; under: 1 solid line; lines: 1
.all-cycles > .scroll | scrolls: auto auto
.all-cycles :is(th, td) | pad: 0 - - -; text: 13/18.9 - ink; under: 1 solid line; lines: 1
.all-cycles caption | text: 13/18.9 400 soft; align: left
.more | pad: 20 20 0 16
.more > p + *, .more > h4 + * | below: 4
details[open] > .row::before | turn: 45
""",
    ("board", "390 1280", ""): """
.versions > li.unsaid::after | size: 16 16; on: page
.said.calm > .pen | pen: done 1.5 none
.needs-card.none | line: 1 solid none
.needs-card.none p | in .needs-card: 17 17 17 17
.board .when | gap: 4 0
.board .col.accepted .when .i | pen: done 1.9 none
.board .col.{done review progress free deferred} .when .i | pen: @ 1.9 none
.board .col.dropped .when .i | pen: soft 1.9 none
.board .col.unknown .when .i | pen: soft 1.9 none
.item + .item | below: 4
.item .what | in .item: - 1.5 0 -
.board summary | text: 13/44 400 soft; cursor: pointer; size: - 44
""",
    ("board", "1280", ""): """
.board > .col + .col | after: 24
.board .col .item:first-child .who | size: 140 -
""",
    ("merges", "390 800 1280", ""): """
.merges .next | shadow: lift; round: 8; line: 1 solid review; on: card; below: 12
.merges .next > .word | text: 13/18.9 400 soft; in .next: 17 17 17 -
.merges .next > .title | text: 17/24.7 650 ink
.merges > ol > li | in ol: 0 - 0 -
.merges > ol > li > p | in li: 38 4 0 -
.merges .request | text: 15/21.8 550 ink
.merges .request::before | round: 12; align: center; line: 1 solid edge
.merges .coming | text: 15/21.8 400 soft
.merges summary | text: 13/18.9 400 soft
.merges > ol | below: 8
.merges .promise | below: 8
""",
    ("merges", "800", ""): """
.merges .coming::before | in li: 0 3 - 5
""",
    ("finished", "1280", ""): """
.stack .top .check | pen: card 3 none
.stack .top .mark | pen: card 1.2 none; faint: 0
.all > .pen | in .all: 0 36.5 0 -2; pen: done 1.5 none
""",
    ("full", "390 1280", "tour"): """
.tour | sticks: fixed - 3; round: 14; shadow: high; scrolls: auto auto; on: card
.tour h2 | text: 17/20.4 670 ink -0.3; below: 4
.tour-count | text: 13/18.9 400 soft
.tour-actions > button | pad: 13 - 13 -; cursor: pointer
.tour-close | in .tour-actions: 0 0 - 0
.tour-next | text: 15/21.8 400 page; line: 1 solid ink; on: ink; in .tour-actions: - 0 0 0; round: 8
.tour-actions > :not(.tour-next) | text: 15/21.8 400 ink; on: card; line: 1 solid line
.ringed | ring: 3 solid link 3; round: 6
""",
    ("full", "390", "tour"): """
.tour | window: 39 - 16 16
""",
    ("full", "1280", "tour"): """
.tour .tour-step p:not(.tour-count) | in .tour: 17 - 17 69
""",
    ("full", "390 1280", "tip"): """
.tip | sticks: fixed 0px 3; text: 13/18.9 400 page; align: left; on: ink; pad: 12 - - -; round: 8
.tip | size: - 72.5; near .tipped: 0
""",
    ("full", "1280", "chain"): """
.map.following .links .lit | pen: done 3 none; faint: 1
.lot.lit:not(:has(:focus-visible)) | ring: 2 solid ink 0
.lot a:focus-visible | ring: 3 none ink 2
.map.following .links path:not(.lit) | faint: 0.15
#overview .lot:not(.lit) | on: sunk; shadow: none
""",
    ("full", "390 1280", "panel"): """
.lot.opened | ring: 2 solid ink 0
html | scrolls: hidden hidden
.panel | line: 0 none ink; shadow: high; on: card
.panel::backdrop | on: shadow-veil
.close | size: 44 44; on: card; round: 22; cursor: pointer; line: 1 solid line; in .panel: - 16 16 -
.close svg | size: 16 16; pen: ink 1.8 -
.panel-slot | in .panel: 0 0 0 0; scrolls: auto auto
.panel .plan-lot | in .panel-slot: 24 24 24 -
.panel .plan-lot > h3 | in .plan-lot: 0 0 52 -; text: 22/26.4 650 ink -0.4
.panel .letter | in .plan-lot: 0 0 - -; size: 72+ 48; lines: 2; round: 12; on: review/13; text: 20/20 700 ink mono -0.4
.panel .plan-lot > .is | in .plan-lot: 0 - 0 -
.panel .row > .id | even: 1
.panel .row > .state | in .row: 20 - 0 -
""",
    ("full", "390", "panel"): """
.panel | window: 0 0 0 0
""",
    ("full", "1280", "panel"): """
.panel | window: - 12 12 12; round: 14
.panel .row::before | in .row: 2 14 - -
.panel .row | size: 492 110.3
""",
    ("full", "1280", "paper"): """
body | in html: 0 0 0 24; on: card
.term | rule: none solid 0 3
.map > h3 + p | shows: nothing
""",
    ("full", "1440", ""): """
.merges | beside: 40; in #overview: 989 - 0 -
.map | in #overview: 0 - 412 0
.cycle | in #overview: 989 0 0 -
""",
    ("full", "1280", "no script"): """
.example.{free progress review} > .i | size: 14 14; pen: @ 1.9 none
.example:is(.done, .accepted) > .i | size: 14 14; pen: done 1.9 none
.map > h3 + p | beside: 8
""",
    ("long", "390 800 1280", ""): """
header h1 | cut: hidden ellipsis
.lot | cut: whole
.lot .says | cut: whole
.lot .who | cut: whole
.lot .key | size: - 28
""",
    ("long", "390", ""): """
header > .theme | in header: - 4 0 49
header .name-row > p | in header: - 4 100 49
""",
    ("long", "800", ""): """
header > .theme | in header: - 16 0 61
""",
    ("long", "1280", ""): """
header > .theme | in header: - 16 0 17
""",
    ("longboard", "1280", ""): """
.item .what | lines: 2
.item .who | size: - 87
""",
    ("full", "390 1280", "skip"): """
.skip | pad: 12 - 12 -; on: page
""",
    ("full", "390", "skip"): """
.skip | window: 16 0 - -
""",
    ("full", "390 1280", "pressed"): """
.filters .found | gap: 12 0
""",
    ("full", "390", "pressed"): """
.choices > summary | text: 15/44 400 ink
""",
    ("full", "1280", "pressed"): """
.pill[aria-pressed="true"] | line: 1 solid ink; on: review/13; shadow: ink 0px 0px 0px 1.5px inset
.filters .found | pad: 0 2 - 2; size: 1201 44
""",
    ("full", "390 1280", "touring"): """
.tour-next | beside: 8
""",
    ("few", "1440", ""): """
.board > .col | size: 480 52
""",
    ("full", "1280", "moving"): """
.stack > g | moves: none 0.15s
.links path | moves: none 0.15s
.field .lot | moves: none 0.15s
.row::before | moves: none 0.15s
""",
    ("full", "1280", "hovered"): """
.lot:hover | shift: 0 -2; shadow: high
""",
    ("full", "1280", "one tab"): """
#plan, #who, #history, #guide | size: nothing
""",
    ("full", "800", "finger"): """
.slash | shows: nothing
""",
    ("long", "390 1280", "panel"): """
.panel | scrolls: hidden hidden
""",
    ("merges", "390", ""): """
.merges .request::before | in li: 0 13 - -
""",
}
