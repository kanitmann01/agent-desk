"""Server-rendered pages for the dashboard shell.

The host renders every pixel; plugins later ship declarative UI schemas,
never HTML (research A9.2 rule 7). Pages are offline by construction: no
font CDN, no script tags from anywhere but /static, and no inline
<script> blocks. The pages may carry minimal inline style attributes for
one-off spacing; the CSP's style-src 'unsafe-inline' relaxation covers
exactly those (style attributes cannot execute code), while scripts stay
prohibited outright.
"""

import html
import json
from pathlib import Path
from typing import Iterable

from nexuusbot import PRODUCT_INITIALS, PRODUCT_NAME
from nexuusbot.feeder.platform import current_platform
from nexuusbot.server.core import ATTENTION, FRESH, SAMPLE, SOURCE_IDS, Freshness
from nexuusbot.server.demo import Widget

ICON_OPTIONS = (
    '<button class="icon-btn" aria-label="Widget options">'
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" '
    'aria-hidden="true"><circle cx="5" cy="12" r="1.7"/><circle cx="12" cy="12" r="1.7"/>'
    '<circle cx="19" cy="12" r="1.7"/></svg></button>'
)

# The design language tokens: the server sheet's statement of the
# three-theme system in docs/design-language.md. Font families resolve
# locally: the named faces when installed, otherwise the OS fallbacks.
# Nothing is fetched from the network.
STYLES = """
:root,:root[data-theme="unkey"],[data-theme-preview="unkey"]{
  color-scheme:dark;
  --bg:#060609; --surface:#101014; --surface-2:#16161A;
  --ink-1:#FBFBFB; --ink-2:#C8C8CC; --ink-3:#8E8E93; --ink-4:#5C5C61;
  --hairline:#26272A; --heading:#FBFBFB;
  --primary:#FBFBFB; --primary-ink:#060609; --primary-soft:#1C1C20;
  --accent:#E1F56A; --accent-text:#E1F56A; --on-accent:#060609; --focus:#E1F56A;
  --good:#E1F56A; --bad:#E5484D;
  --attention-bg:#16161A; --attention-ink:#E1F56A;
 --chevron:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' fill='none' stroke='%238E8E93' stroke-width='1.5' stroke-linecap='round'/></svg>");
}
:root[data-theme="coforge"],[data-theme-preview="coforge"]{
  color-scheme:dark;
  --bg:#082340; --surface:#0C2A4A; --surface-2:#10315A;
  --ink-1:#FFFFFF; --ink-2:#EBEBEB; --ink-3:#A0A1A2; --ink-4:#787A7A;
  --hairline:#1E4472; --heading:#FFFFFF;
  --primary:#FFFFFF; --primary-ink:#082340; --primary-soft:#153A68;
  --accent:#F15840; --accent-text:#F68076; --on-accent:#082340; --focus:#F68076;
  --good:#F68076; --bad:#FF6B6B;
  --attention-bg:#10315A; --attention-ink:#F68076;
 --chevron:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' fill='none' stroke='%23A0A1A2' stroke-width='1.5' stroke-linecap='round'/></svg>");
}
:root[data-theme="momentuum"],[data-theme-preview="momentuum"]{
  color-scheme:light;
  --bg:#F3F6FA; --surface:#FFFFFF; --surface-2:#EDF1F7;
  --ink-1:#082340; --ink-2:#3A4A63; --ink-3:#5B6B82; --ink-4:#A9B6C8;
  --hairline:#D5DDE8; --heading:#082340;
  --primary:#1F6BA8; --primary-ink:#FFFFFF; --primary-soft:#EDF1F7;
  --accent:#2470B0; --accent-text:#1F6BA8; --on-accent:#FFFFFF; --focus:#2470B0;
  --good:#1F6BA8; --bad:#B42318;
  --attention-bg:#EDF1F7; --attention-ink:#1F6BA8;
 --chevron:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='10' height='6' viewBox='0 0 10 6'><path d='M1 1l4 4 4-4' fill='none' stroke='%235B6B82' stroke-width='1.5' stroke-linecap='round'/></svg>");
}
:root{
  --shadow-card:none;
  --shadow-card-hover:none;
  --r-card:8px; --r-control:6px; --r-inner:4px; --dur:120ms;
  /* The memory graph's kind roles, derived from each theme's ink ramp
     and its one accent: writers and excerpts quiet, facts full ink,
     entities a step down, observations (the learned layer) the accent. */
  --kind-origin:var(--ink-3); --kind-source:var(--ink-3); --kind-fact:var(--ink-1);
  --kind-entity:var(--ink-2); --kind-observation:var(--accent-text);
  --font-display:"Geist","Segoe UI",sans-serif;
  --font-ui:"Geist","Segoe UI",sans-serif;
  --font-mono:"Geist Mono","Consolas",monospace;
}
*{box-sizing:border-box;margin:0;padding:0}
/* Text fits its box (spec 026). Prose breaks rather than overflows: a
   word only breaks when it would by itself leave the box it is in. The
   one-line helper and the two deliberate scrollers are below; a value a
   person compares, a stamp, a button label and the code in a pre keep
   their own line instead. */
body{font-family:var(--font-ui);background:var(--bg);color:var(--ink-1);font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased;overflow-wrap:anywhere}
.nowrap{white-space:nowrap}
/* The admin consent link stays selectable on one line in its card. */
.outlook-connect input{width:100%;font-size:12px}
/* One table per wrapper: the table may be wider than the reading column,
   so it scrolls inside its own box; the page never scrolls sideways. */
.table-scroll{max-width:100%;overflow-x:auto}
/* A plugin's authored table (plugins/html.py) breaks only a word that
   cannot fit its cell; the wrapper above scrolls a table that still
   cannot fit the card. */
.w-table{width:100%;border-collapse:collapse;font-size:13px}
.w-table th{text-align:left;font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em;padding:4px 8px 8px 0;border-bottom:1px solid var(--hairline);overflow-wrap:break-word}
.w-table td{padding:9px 8px 9px 0;border-bottom:1px solid var(--hairline);overflow-wrap:break-word}
.w-table tr:last-child td{border-bottom:none}
/* The static memory graph (/memory/graph without JavaScript). */
.graph-static{overflow-x:auto;border:1px solid var(--hairline);border-radius:var(--r-card);background:var(--surface);padding:8px}
.graph-edge{stroke:var(--ink-4)}
.graph-edge.edge-entity{stroke:var(--kind-entity)}
.graph-edge.edge-temporal{stroke:var(--ink-3)}
.graph-edge.edge-derived{stroke:var(--kind-observation)}
.graph-edge.edge-semantic{stroke:var(--ink-2)}
.graph-arrow{fill:var(--kind-observation)}
.graph-dot-fact{fill:var(--kind-fact)}
.graph-dot-observation{fill:var(--kind-observation)}
.graph-text{fill:var(--ink-3)}
/* Text fields scroll without a visible bar (the SPA does the same). */
textarea{scrollbar-width:none}
textarea::-webkit-scrollbar{display:none}
button{font:inherit;cursor:pointer;border:none;background:none;color:inherit}
button:disabled{opacity:.55;cursor:default}
fieldset:disabled{opacity:.55}
a{color:var(--primary);text-decoration:none}
a:hover{text-decoration:underline}
:focus-visible{outline:2px solid var(--focus);outline-offset:2px;border-radius:4px}
svg{display:block;flex:none}
.mono{font-family:var(--font-mono);font-variant-numeric:tabular-nums}
.app{display:grid;grid-template-columns:200px 1fr;min-height:calc(100vh - 32px);margin:16px;background:var(--bg);border:1px solid var(--hairline);border-radius:var(--r-card);box-shadow:none}
.rail{border-right:1px solid var(--hairline);background:transparent;padding:20px 16px;display:flex;flex-direction:column;gap:2px;position:sticky;top:0;height:100%;min-width:0}
.brand{display:flex;align-items:center;gap:10px;padding:2px 8px 18px;min-width:0}
.brand .mark{display:none}
.brand b,.brand-name{font-family:var(--font-display);font-size:20px;font-weight:560;letter-spacing:-.02em;min-width:0}
.sh-rail-icon{display:none;width:16px;height:16px;flex:none}
.phone-bar{display:none}
.rail a{display:flex;align-items:center;gap:10px;min-height:44px;padding:8px 10px;border-radius:var(--r-control);color:var(--ink-2);text-decoration:none;font-weight:600;transition:background var(--dur) ease,color var(--dur) ease;min-width:0}
/* A rail entry's name is an identifier a person matches exactly, so it
   keeps one line and gives way inside the rail rather than breaking; the
   link's own aria-label is the reachable full name, and the waiting
   count stays beside it. */
.rail .sh-rail-label{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rail a:hover{background:var(--surface-2);color:var(--ink-1);text-decoration:none}
.rail a[aria-current="page"]{background:var(--surface-2);color:var(--heading);box-shadow:inset 2px 0 0 var(--accent);border-radius:0 var(--r-control) var(--r-control) 0}
.rail .sh-count{margin-left:8px;flex:none;white-space:nowrap;font-family:var(--font-mono);font-size:14px;font-weight:500;background:transparent;color:var(--ink-1);border-radius:0;padding:0}
.widget h3{font-size:16px;font-weight:800;letter-spacing:-.01em}
.cardrow{display:flex;gap:10px;margin-top:4px;flex-wrap:wrap}
.w-big{font-family:var(--font-mono);font-size:16px;font-weight:600;color:var(--ink-1)}
.w-note{font-size:12px;color:var(--ink-3)}
/* The tile's change line opens it in the quiet voice, and the receipts'
   Why drilldown stays a native disclosure so it works with no script. */
/* A plugin's timeline (plugins/html.py): an unmarked list whose rows are a
   nowrap time column and a wrapping title/meta column, the same grid the
   SPA sheet uses. The meta rule stays scoped to the timeline. */
.w-timeline{display:flex;flex-direction:column;gap:4px;margin:0;padding:0;list-style:none}
.w-timeline li{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:1px 8px}
.w-timeline .w-list-meta{grid-column:1;grid-row:1;white-space:nowrap;font-size:11px;color:var(--ink-3)}
.w-list-primary{font-size:12px;line-height:1.35;color:var(--ink-2);overflow-wrap:anywhere}
.w-timeline .w-list-secondary{grid-column:2;font-size:11.5px;color:var(--ink-3);overflow-wrap:anywhere}
.settings-skill{margin-bottom:12px}
.skill-name{font-size:14.5px}
.skills-strip{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:20px}
.skills-strip .skill-btn{background:var(--surface);color:var(--ink-1);border-radius:var(--r-control);box-shadow:inset 0 0 0 1px var(--hairline),var(--shadow-card);padding:8px 14px;font-weight:700;font-size:13px;transition:background var(--dur) ease}
.skills-strip .skill-btn:hover{background:var(--surface-2)}
.settings-block{display:flex;flex-direction:column;gap:8px;max-width:460px}
.cardform{display:flex;flex-direction:column;gap:8px;margin:8px 0;max-width:460px}
.cardform .btn{align-self:flex-start}
.cardform label{font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em}
.cardform input,.cardform select,.cardform textarea{font:inherit;font-size:14px;color:var(--ink-1);background:var(--surface);border:1px solid var(--hairline);border-radius:var(--r-inner);padding:8px 10px;min-height:36px}
/* Checkboxes and radios ride outside the text-field minimum: the 36px
   height and its padding are for fields, never for the small controls
   (the same release the inbox grid gives its consent checkbox). */
.cardform input[type="checkbox"],.cardform input[type="radio"]{min-height:0;padding:0}
.cardform input:focus,.cardform select:focus,.cardform textarea:focus{outline:2px solid var(--focus);outline-offset:1px}
/* Inbox follow-up actions stay in a native disclosure. The forms wrap
   into readable columns and keep their own labels, fields and buttons. */
/* Waiting inbox cards rest in a spaced stack: the audit measured 0px
   between consecutive cards, so they read as one merged block. */
/* The plugin and peer entry cards. `article.card` shipped with no rule
   at all: transparent ground, no shadow, loose text on paper (the audit
   measured backgroundColor rgba(0,0,0,0) and box-shadow none). One
   rhythm block: the 12px flex gap is the only spacer, so the paragraph
   and title margins cannot double it. */
.doc .card{background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow-card);padding:18px 18px 14px;display:flex;flex-direction:column;gap:12px;margin:16px 0 0;transition:box-shadow 200ms ease}
.doc .card:hover{box-shadow:var(--shadow-card-hover)}
.doc .card p{margin:0}
.doc .card h3{font-size:16px;font-weight:700;letter-spacing:-.01em}
/* The Memory page's explanation (ticket #283): the card voice, its
   heading in the card-title voice, held to the reading column's width
   on the wide island page. Scoped 2026-11-23 to this one block: a
   blanket .doc .card h2 rule restyled every card heading on every
   server page, and the visual system is out of scope there. */
.doc .memory-explain h2{font-size:16px;font-weight:700;letter-spacing:-.01em}
.memory-explain{max-width:720px}
.doc .card .cardrow{margin-top:0}
/* The widget cards' internal rhythm: the 12px gap is the single spacer.
   The audit measured 20px between a gate's heading and text and 28px
   before its button, because .doc p and .cardform margins stack on the
   flex gap instead of collapsing. */
.doc .widget p{margin:0}
.doc .widget .cardform{margin:0}
.crumbs{display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-width:0;font-size:12px;font-weight:600;color:var(--ink-3);margin-bottom:12px}
.crumbs a,.crumbs span{min-width:0;overflow-wrap:anywhere}
.crumbs a{color:var(--ink-3);font-weight:600}
.crumbs a:hover{color:var(--primary)}
.crumbs .crumb-sep{color:var(--ink-4)}
.field{display:flex;flex-direction:column;gap:4px;font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em}
.field input{font:inherit;font-size:14px;font-weight:400;letter-spacing:normal;text-transform:none;color:var(--ink-1);background:var(--surface);border:1px solid var(--hairline);border-radius:var(--r-inner);padding:8px 10px}
.field input:focus{outline:2px solid var(--primary);outline-offset:1px}
.setting-row{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;min-width:0;background:var(--surface);border-radius:var(--r-control);box-shadow:var(--shadow-card);padding:10px 14px;font-weight:600;font-size:14px}
/* The label (or state, or folder path) takes the row's text column; the
   control keeps its natural size and drops below it before the text is
   squeezed. */
.setting-row > span{flex:1 1 220px;min-width:0;overflow-wrap:anywhere}
.setting-row > .btn,.setting-row > form{flex:none;max-width:100%}
.setting-form{display:inline-flex;align-items:center;gap:8px}
.setting-state{color:var(--ink-3);font-size:12px;font-weight:600}
/* The settings kit's info icon (035-21): quiet token ink at text size,
   no box of its own. The sentence rides in the label's native title, so
   the mark only says one is there; it moves with the label's wrap. The
   mark is aria-hidden and has no title of its own. If it takes the hit,
   hovering it does not show that sentence. The pointer falls through to
   the label, while user-select keeps the SVG out of copied row text. */
.setting-hint{display:inline-flex;align-items:center;margin-left:8px;color:var(--ink-4);width:13px;height:13px;vertical-align:middle;user-select:none;cursor:help;pointer-events:none}
.rail .user{margin-top:auto;display:flex;gap:10px;align-items:center;padding:10px 8px;border-top:1px solid var(--hairline);min-width:0}
/* The avatar is a 30px mark: its initials stay on one line and clip
   inside the circle if they somehow outgrow it, so the mark never widens
   and never rides over the name beside it. The title carries the full
   name. A flex row lets the text shrink to the mark; a centered grid item
   would keep its max-content width and spill. */
.rail .user .avatar{width:30px;height:30px;border-radius:999px;background:var(--primary-soft);color:var(--primary);display:flex;align-items:center;justify-content:center;min-width:0;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center;font-weight:800;font-size:12px}
.rail .user > div{min-width:0}
.rail .user small{display:block;color:var(--ink-3);font-weight:400}
.rail .user .user-name{font-size:13px}
/* The toggle's word stays on one line and ellipsizes inside the control
   if it cannot fit, so a button label never breaks across lines. */
main{padding:28px 36px 60px;max-width:1200px;width:100%;min-width:0;margin:0 auto}
.topbar{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin-bottom:22px;flex-wrap:wrap}
.topbar h1{font-family:var(--font-display);font-size:40px;font-weight:560;letter-spacing:-.03em;min-width:0;overflow-wrap:anywhere}
.topbar .sub{color:var(--ink-2);margin-top:2px;display:flex;align-items:center;gap:8px}
.dot{width:7px;height:7px;border-radius:999px;background:var(--good);display:inline-block}
.dot.amber{background:var(--attention-ink)}
.dot.sample{background:var(--ink-4)}
.btn{display:inline-flex;align-items:center;gap:8px;border-radius:var(--r-control);padding:8px 14px;font-weight:700;white-space:nowrap;max-width:100%;overflow-x:auto;transition:background var(--dur) ease,box-shadow var(--dur) ease,color var(--dur) ease;min-height:44px}
/* One skip link, first in the body, off screen until it takes focus. */
.skip-link{position:absolute;left:8px;top:-56px;z-index:30;background:var(--accent);color:var(--on-accent);padding:10px 14px;border-radius:var(--r-control);font-weight:700;transition:top var(--dur) ease}
.skip-link:focus{top:8px}
/* The outcome line F5 asks for, where the reader is already looking. */
.page-status{margin:0 0 16px;padding:10px 14px;border:1px solid var(--hairline);border-left:3px solid var(--accent);border-radius:var(--r-control);background:var(--surface);color:var(--ink-1);font-size:14px}
.page-status.alert{border-left-color:var(--bad)}
.btn-primary{background:var(--accent);color:var(--on-accent);box-shadow:none;border:1px solid var(--accent)}
.btn-secondary{background:var(--surface);color:var(--ink-1);box-shadow:inset 0 0 0 1px var(--hairline)}
.btn-secondary:hover:not(:disabled){background:var(--surface-2)}
.btn-danger{background:var(--surface);color:var(--bad);border:1px solid var(--bad)}
.btn-danger:hover:not(:disabled){background:var(--surface-2)}
.icon-btn{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:var(--r-inner);color:var(--ink-3);transition:background var(--dur) ease,color var(--dur) ease}
.icon-btn:hover{background:var(--surface-2);color:var(--ink-1)}
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:16px}
.widget{background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow-card);padding:18px 18px 14px;transition:box-shadow 200ms ease;display:flex;flex-direction:column;gap:12px}
.widget:hover{box-shadow:var(--shadow-card-hover)}
.col-7{grid-column:span 7}.col-5{grid-column:span 5}.col-8{grid-column:span 8}.col-4{grid-column:span 4}
.w-head{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.w-head h2{font-size:16px;font-weight:700;letter-spacing:-.01em;flex:1 1 120px;min-width:0;overflow-wrap:anywhere}
/* The thread name in a mail card is the header's text beside its stamp,
   so it takes the title's flexible column. The inbox kind label keeps
   its one line inside its own scroller instead of widening the header. */
.stamp{margin-left:auto;display:flex;align-items:center;gap:7px;flex:none;max-width:100%;overflow-x:auto;white-space:nowrap;font-size:13px;color:var(--ink-2);font-weight:600}
.w-head .badge-pilot,.w-head .icon-btn{flex:none;max-width:100%}
.w-foot{display:flex;align-items:flex-start;gap:10px;border-top:1px solid var(--hairline);padding-top:12px;font-size:12px;line-height:1.5;color:var(--ink-3)}
.kpi{display:flex;flex-direction:column;gap:6px;min-width:0}
.kpi .label{font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em}
.kpi .value{font-family:var(--font-mono);font-size:64px;font-weight:500;letter-spacing:-.03em;color:var(--good);margin-top:2px;white-space:nowrap}
.kpi .sub{font-size:12px;color:var(--ink-3);margin-top:2px}
table.rows{width:100%;border-collapse:collapse;font-size:13px}
table.rows th{text-align:left;font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em;padding:4px 8px 8px 0;border-bottom:1px solid var(--hairline);overflow-wrap:break-word}
/* A cell breaks only a word that cannot fit its column. The floor stays
   the word's own width (unlike anywhere, which lets the auto layout
   crush a column to one character and break every word in it); a table
   whose words still cannot fit scrolls inside .table-scroll. */
table.rows td{padding:9px 8px 9px 0;border-bottom:1px solid var(--hairline);overflow-wrap:break-word}
table.rows tr:last-child td{border-bottom:none}
table.rows .num{text-align:right;font-family:var(--font-mono);font-variant-numeric:tabular-nums;white-space:nowrap}
table.rows td.neg{color:var(--bad)}
.settings-search{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.settings-search input{font:inherit;font-size:14px;color:var(--ink-1);background:var(--surface);border:1px solid var(--hairline);border-radius:var(--r-inner);padding:8px 10px;flex:1 1 220px;min-width:0;max-width:100%}
.settings-search input:focus{outline:2px solid var(--primary);outline-offset:1px}
.sent-reveal summary{cursor:pointer;color:var(--ink-2);font-size:13px;margin-top:6px}
.sent-copy{white-space:pre-wrap;overflow-wrap:anywhere;font-family:var(--font-mono);font-size:12px;color:var(--ink-2);border-left:2px solid var(--hairline);padding:6px 0 6px 10px;margin:4px 0 0}
.delta{display:inline-flex;align-items:center;gap:4px;font-family:var(--font-mono);font-size:12px;font-weight:600}
.delta.up{color:var(--good)} .delta.down{color:var(--bad)}
.event{display:flex;gap:12px;background:var(--surface-2);border-radius:var(--r-inner);padding:12px}
.event .when{font-family:var(--font-mono);font-size:13px;font-weight:600;color:var(--primary);white-space:nowrap;padding-top:2px}
.event b{display:block}
.event small{color:var(--ink-3)}
.subhead{font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em}
.subhead-tight{margin-bottom:4px}
.check{display:flex;gap:10px;align-items:flex-start;padding:7px 0;font-size:14px}
.check .box{width:18px;height:18px;border-radius:5px;border:1.5px solid var(--ink-4);display:grid;place-items:center;color:transparent;transition:all var(--dur) ease;margin-top:1px}
.check[aria-checked="true"] .box{background:var(--primary);border-color:var(--primary);color:var(--primary-ink)}
.check[aria-checked="true"] span:not(.box){text-decoration:line-through;color:var(--ink-3)}
.follow{display:inline-flex;align-items:center;gap:8px;max-width:100%;background:var(--attention-bg);color:var(--attention-ink);border-radius:999px;padding:5px 12px;font-size:12px;font-weight:600}
.well{display:flex;gap:10px;align-items:flex-start;flex-wrap:wrap;background:var(--surface-2);border:1px solid var(--hairline);border-radius:var(--r-control);padding:12px}
.well .q{flex:1 1 220px;min-width:0;color:var(--ink-3)}
.well-input{flex:1 1 220px;min-width:0;font:inherit;color:var(--ink-1);background:var(--surface);border:1px solid var(--hairline);border-radius:var(--r-inner);padding:8px 10px;resize:vertical}
.well > .btn{flex:none;max-width:100%}
.well-input:focus{outline:2px solid var(--primary);outline-offset:1px}
.grow{flex:1}
.thread{display:flex;flex-direction:column;gap:12px;margin:14px 0}
.thread .ask{background:var(--surface-2);border-radius:var(--r-inner);padding:12px 14px}
.thread .ask .who{font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em;margin-bottom:4px}
.thread .reply p{margin:4px 0 0}
.thread .who{font-size:12px;font-weight:700;color:var(--primary);letter-spacing:.06em}
.thread p{color:var(--ink-1);font-size:14px}
.answer{background:var(--surface-2);border-radius:var(--r-inner);padding:14px;font-size:14px;display:flex;flex-direction:column;gap:8px}
.answer p{margin:0}
.answer .aq{font-weight:700}
.answer .well-input{width:100%}
.src{display:inline-flex;align-items:center;gap:6px;max-width:100%;font-family:var(--font-mono);font-size:12px;color:var(--ink-2);background:var(--surface);border:1px solid var(--hairline);border-radius:999px;padding:3px 10px;margin:10px 8px 0 0}
.tag-sample{font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.08em}
.widget.amber{background:var(--surface);box-shadow:inset 2px 0 0 var(--accent)}
.alert{display:flex;gap:10px;align-items:flex-start;color:var(--attention-ink);font-size:14px}
.badge-pilot{flex:none;font-size:12px;font-weight:700;color:var(--attention-ink);background:var(--attention-bg);border-radius:999px;padding:2px 9px}
.btn-start{align-self:flex-start}
.empty{color:var(--ink-3);font-size:13px}
.decisions{list-style:none;margin:0;padding:0}
.decisions li{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;padding:12px 0;border-top:1px solid var(--hairline)}
.decisions li:first-child{border-top:none;padding-top:0}
.decision-text{display:flex;flex:1 1 220px;flex-direction:column;gap:2px;min-width:0}
.decision-title{font-weight:600;color:var(--ink-1);font-size:14px}
.decision-why{font-size:12.5px;color:var(--ink-3);line-height:1.4}
.decision-actions{display:flex;flex:0 0 auto;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:8px;margin-left:auto;max-width:100%}
.decision-actions form{margin:0}
.btn-sm{min-height:44px;padding:8px 10px;font-size:12.5px}
.doc{max-width:720px;margin:32px auto;padding:0 16px}
.doc.doc-wide{max-width:1160px}
.doc h1{font-size:20px;font-weight:700;margin-bottom:6px;letter-spacing:-.01em}
.doc > h2{font-size:16px;font-weight:700;margin:24px 0 0;letter-spacing:-.01em}
.doc p{color:var(--ink-2);font-size:14px;margin:8px 0}
.doc ol{margin:12px 0;padding-left:20px;color:var(--ink-2);font-size:14px;display:flex;flex-direction:column;gap:8px}
/* A long line in a pre scrolls inside the block instead of breaking a
   path or a JSON token across lines. */
.doc pre{background:var(--surface-2);border:1px solid var(--hairline);border-radius:var(--r-control);padding:12px;font-family:var(--font-mono);font-size:12px;overflow:auto;white-space:pre;overflow-wrap:normal;color:var(--ink-1)}
.doc .cardrow{display:flex;gap:10px;margin-top:18px;flex-wrap:wrap}
.doc a.btn{text-decoration:none}
.page-foot{margin-top:48px;color:var(--ink-3);font-size:12px;border-top:1px solid var(--hairline);padding-top:12px;display:flex;gap:16px;flex-wrap:wrap}
.page-foot a{color:var(--primary);font-weight:700;text-decoration:none}
.page-foot a:hover{text-decoration:underline}
.touches td{vertical-align:top;font-size:13px}
.touch-badge{display:inline-flex;max-width:100%;white-space:nowrap;background:var(--surface-2);color:var(--ink-3);border:1px solid var(--hairline);border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700}
.touch-badge.on{background:var(--primary-soft);color:var(--primary);border-color:transparent}
.error-card{max-width:460px;margin:18vh auto 0;background:var(--surface);border-radius:var(--r-card);box-shadow:var(--shadow-card);padding:28px;display:flex;flex-direction:column;gap:8px}
.error-card h1{font-size:20px;font-weight:800}
.error-card p{color:var(--ink-2);font-size:14px}
@media (max-width:980px){
  /* The single-column shell becomes a block, matching the dashboard
     SPA: a sticky grid item inside its own auto-sized row has no
     travel, so the strip would still scroll away. */
  .app{display:block}
  /* The strip stays pinned while the page scrolls and its entries wrap
     instead of clipping, matching the dashboard SPA's behavior. */
  .phone-bar{display:flex;align-items:center;gap:12px;width:100%}
  .rail{position:sticky;top:0;height:auto;z-index:20;flex-direction:row;flex-wrap:wrap;align-items:center;border-right:none;border-bottom:1px solid var(--hairline);padding:8px 12px}
  .rail > a,.rail .brand,.rail .user{display:none}
  .rail a{min-height:44px}
  html{scroll-padding-top:64px}
  .topbar h1{font-size:32px}
  .grid{grid-template-columns:1fr}
  .col-7,.col-5,.col-8,.col-4{grid-column:auto}
  main{padding:20px 16px 40px}
  /* The strip already carries every entry; collapse is a tall-rail
     control and does nothing on the wrapping strip. */
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{transition-duration:0.01ms!important}
  /* The busy-dot pulse and every placeholder freeze to a still state. */
}

/* Appearance: three theme tiles. Each swatch is drawn from the tile's
   own theme scope, so no colour is written here. */
.theme-tiles{display:grid;grid-template-columns:repeat(3,minmax(0,200px));gap:12px;margin:8px 0 4px}
.theme-tile{display:flex;flex-direction:column;align-items:stretch;gap:8px;padding:10px;border:1px solid var(--hairline);border-radius:var(--r-card);background:var(--surface);color:var(--ink-1);text-align:left}
.theme-tile:hover{border-color:var(--ink-3)}
.theme-tile[aria-checked="true"]{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
.theme-tile .tile-sw{display:grid;grid-template-columns:1fr 1fr;grid-template-rows:38px 14px;gap:4px;padding:8px;border-radius:var(--r-inner);background:var(--bg);border:1px solid var(--hairline)}
.theme-tile .tile-sw i{border-radius:2px;background:var(--surface)}
.theme-tile .tile-sw i:first-child{grid-row:span 2;border:1px solid var(--hairline)}
.theme-tile .tile-sw i:last-child{background:var(--accent)}
.theme-tile b{font-size:13px;font-weight:650;color:var(--ink-1)}
.theme-tile small{font-size:12px;color:var(--ink-3);font-weight:400}
.theme-tile .tile-sw,.theme-tile .tile-sw i{transition:none}
select,.cardform select{appearance:none;-webkit-appearance:none;padding-right:30px;background:var(--surface) var(--chevron) no-repeat right 10px center;cursor:pointer}
input[type="checkbox"],input[type="radio"]{appearance:none;-webkit-appearance:none;width:16px;height:16px;margin:0;display:inline-grid;place-items:center;border:1px solid var(--ink-4);border-radius:3px;background:var(--surface);vertical-align:middle;cursor:pointer}
input[type="radio"]{border-radius:50%}
input[type="checkbox"]:checked{background:var(--accent);border-color:var(--accent)}
input[type="checkbox"]:checked::after{content:"";width:8px;height:4px;border-left:2px solid var(--on-accent);border-bottom:2px solid var(--on-accent);transform:translateY(-1px) rotate(-45deg)}
input[type="radio"]:checked{border-color:var(--accent)}
input[type="radio"]:checked::after{content:"";width:8px;height:8px;border-radius:50%;background:var(--accent)}
@media (max-width:560px){.theme-tiles{grid-template-columns:1fr}}

/* Settings: one card per concern, a single width and one gap rhythm, so
   the page reads as a stack of live state rather than a pile of forms.
   Every rule is scoped to .doc so it wins over the generic card rules. */
.settings-stack{display:flex;flex-direction:column;gap:16px;margin-top:16px}
.doc .settings-card{margin:0}
/* Settings sections (spec 022): the bar names six sections. The page is
   rendered whole, so with no script it is an index of six titled groups;
   with script one section shows at a time and the titles step aside. A
   control that needs script is hidden until the script runs, so the page
   never offers a button that cannot work. */
.settings-bar{display:flex;flex-wrap:wrap;gap:4px;margin-top:16px;margin-bottom:16px;border-bottom:1px solid var(--hairline)}
.settings-bar a{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border-bottom:2px solid transparent;margin-bottom:-1px;border-radius:var(--r-inner) var(--r-inner) 0 0;color:var(--ink-2);font-size:14px;font-weight:600;text-decoration:none}
.settings-bar a:hover{background:var(--surface-2);color:var(--ink-1)}
.settings-bar a[aria-current="page"]{color:var(--accent-text);border-bottom-color:var(--accent-text);background:var(--surface)}
.settings-section{display:flex;flex-direction:column;gap:16px}
.settings-section[hidden]{display:none}
.settings-section-title{margin:8px 0 0;font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em;text-transform:uppercase}
.settings-status{margin:0 0 -8px;font-size:15px}
.app:has(.settings-stack) .rail a{min-height:44px}
.doc .settings-card .btn{min-height:44px}
.doc .settings-card .cardform input:not([type="checkbox"]):not([type="radio"]),.doc .settings-card .cardform select,.doc .settings-card .cardform textarea{min-height:44px}
.settings-disclosure>summary,.console-links summary{display:inline-flex;align-items:center;min-height:44px}
.settings-run-alert{border:1px solid var(--hairline);border-left:3px solid var(--bad);border-radius:var(--r-control);background:var(--surface);color:var(--ink-1);padding:10px 14px}
.doc .settings-card .settings-run-alert p{margin:0}
.needs-script{display:none}
.settings-disclosure{margin-top:4px}
.settings-disclosure>summary{cursor:pointer;font-weight:600;color:var(--ink-2);width:fit-content}
.settings-disclosure>summary:hover{color:var(--ink-1)}
.settings-disclosure[open]>summary{margin-bottom:12px}
.doc .settings-card h3{font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em;text-transform:uppercase;margin:6px 0 0}
.doc .settings-card .settings-block{max-width:none}
.settings-links{display:flex;flex-wrap:wrap;gap:8px;margin:2px 0 4px}
/* The console deep-links fold into a native details disclosure (spec
   019 #259): the summary carries the block-label style of the h3 it
   replaced, and the open and close are the browser's own, no script. */
.console-links summary{cursor:pointer;font-size:12px;font-weight:700;color:var(--ink-3);letter-spacing:.06em;text-transform:uppercase;margin:6px 0 0;width:fit-content}
.settings-skill{display:flex;flex-direction:column;gap:6px;padding-top:12px;border-top:1px solid var(--hairline)}
.settings-skill:first-of-type{border-top:none;padding-top:0}
/* Connections (spec 018): a row's Delete form sits inline with its
   Edit link instead of stacking. The provider picker is a native
   select since #263, so it shares the .cardform select styling above
   and needs no rules of its own. */
.inlineform{display:inline-block;margin:0 0 0 6px}
/* A row scans one line tall (spec 019): the base URL wraps anywhere so
   a mono URL cannot dictate the column widths. The three actions wrap
   together inside their cell when the table is narrow, so the buttons
   are never squeezed and the page never scrolls sideways. */
.conn-url{overflow-wrap:anywhere}
/* The health badge (spec 018): one pill per state, colored like the
   delta arrows (good, bad) with unknown in the quiet ink; the inline
   cause under it is plain text, not part of the pill. The failure
   token (bad) stays a chromatic step apart from every quiet ink of
   its theme and 4.5:1 on the surface, so error, unknown and ok read
   as three colors in all three themes (spec 019). */
.conn-status{display:inline-block;font-size:12px;font-weight:700;border-radius:999px;padding:2px 9px;background:var(--surface);box-shadow:inset 0 0 0 1px var(--hairline);color:var(--ink-3)}
/* The status cell's lines stay whole; the table scrolls inside its own
   wrapper when the columns cannot share the reading width. */
.conn-state,.conn-state span{white-space:nowrap}
.conn-ok{color:var(--good)}
.conn-error{color:var(--bad)}
/* 035-20 inline source editors: the native disclosure is the row's
   secondary button. Opening it gives the forms the row's full width. */
.source-row-controls{display:flex;align-items:center;justify-content:flex-end;gap:8px;flex-wrap:wrap;min-width:0;max-width:100%}
.source-editor{min-width:0;max-width:100%}
.source-editor-summary{list-style:none;cursor:pointer;justify-content:center}
.source-editor-summary::-webkit-details-marker{display:none}
.source-editor-mark{display:inline-block;margin-left:8px;color:var(--ink-3);font-size:16px;line-height:1;transition:transform var(--dur) ease}
.source-editor[open] .source-editor-mark{transform:rotate(45deg)}
.source-editor-panel{display:flex;flex-direction:column;gap:12px;width:100%;max-width:560px;margin-top:12px;padding-top:12px;border-top:1px solid var(--hairline);text-align:left;font-weight:400}
.source-editor-form{margin:0;max-width:none;gap:6px}
.source-editor-form input,.source-editor-form select{width:100%}
.source-editor-actions{display:flex;flex-wrap:wrap;gap:8px;margin:0}
.source-editor-actions form{margin:0}
.source-mapping{display:flex;flex-direction:column;gap:8px}
.source-row-controls:has(.source-editor[open]){flex:1 1 100%;justify-content:flex-start}
@media (max-width:560px){.source-row-controls{flex:1 1 100%;justify-content:flex-start}}
"""

# The scripts the shell ships: the workbook picker flow, the Re-test
# calls for the live widgets, and the card actions. Same-origin only;
# no frameworks.
# The desk theme, applied before first paint. A byte-for-byte copy of
# frontend/public/theme-boot.js (a test holds them equal), so pages work
# with or without a built SPA.
THEME_BOOT_JS = """\
// Applies the stored desk theme before the first paint, so a page never
// flashes the default theme first. Loaded as a plain blocking script in
// <head> (the CSP allows scripts from 'self' only, never inline).
(function () {
  var themes = { unkey: 1, coforge: 1, momentuum: 1 };
  var id = 'unkey';
  try {
    var stored = window.localStorage.getItem('agentdesk.theme');
    if (stored && Object.prototype.hasOwnProperty.call(themes, stored)) id = stored;
  } catch (e) {
    // Storage unavailable: the default theme.
  }
  document.documentElement.setAttribute('data-theme', id);
  document.documentElement.setAttribute('data-scripted', '');
  try {
    document.documentElement.classList.toggle('rail-collapsed',
      window.localStorage.getItem('agentdesk.railCollapsed') === '1');
  } catch (e) {
    // Storage unavailable: the expanded rail.
  }
})();
"""

_DOT_CLASS = {FRESH: "dot", ATTENTION: "dot amber", SAMPLE: "dot sample"}


def _stamp_html(widget: Widget) -> str:
    """The freshness contract, rendered and exposed as data attributes."""
    f = widget.freshness
    dot = _DOT_CLASS[f.status]
    return (
        f'<span class="stamp" data-freshness data-status="{f.status}" '
        f'data-updated-iso="{html.escape(f.updated_iso)}">'
        f'<span class="{dot}" aria-hidden="true"></span>{html.escape(f.stamp)}</span>'
    )


def _widget_html(widget: Widget) -> str:
    """One dashboard widget's article markup, header chrome included.

    body_html, foot_html and the column class are inserted as the widget rendered them;
    the id, title and badge are escaped here. The widget id appears again as a data
    attribute for the client's sparkline and freshness code, which reads the freshness
    status off the same element.
    """
    badge = f'<span class="badge-pilot">{html.escape(widget.badge)}</span>' if widget.badge else ""
    extra = f" {widget.extra_classes}" if widget.extra_classes else ""
    return (
        f'<article class="widget {widget.col}{extra}" id="widget-{html.escape(widget.id)}" '
        f'data-widget-id="{html.escape(widget.id)}" data-freshness-status="{widget.freshness.status}">'
        f'<div class="w-head"><h2>{html.escape(widget.title)}</h2>{badge}'
        f"{_stamp_html(widget)}{ICON_OPTIONS}</div>"
        f"{widget.body_html}"
        f'<div class="w-foot">{widget.foot_html}</div></article>'
    )


_NAVIGATION = tuple(json.loads(
    (Path(__file__).with_name("static") / "navigation.json").read_text(encoding="utf-8")
))


def _is_current_path(address: str, active: str) -> bool:
    """One path rule for the shell and fallback, ignoring query and hash."""
    path = active.split("?", 1)[0].split("#", 1)[0]
    return path == address if address == "/" else path == address or path.startswith(f"{address}/")


def _rail_entries(active: str, inbox_count: int) -> str:
    """The static entry markup shared with the shell's RailEntries component."""
    badge = f'<span class="sh-count">{inbox_count}</span>' if inbox_count else ""
    links = []
    for item in _NAVIGATION:
        href, label, icon = item["href"], item["label"], item["icon"]
        current = ' aria-current="page"' if _is_current_path(href, active) else ""
        name = f"Inbox, {inbox_count} waiting" if href == "/inbox" and inbox_count else label
        extra = badge if href == "/inbox" else ""
        links.append(
            f'<a href="{html.escape(href)}"{current} aria-label="{html.escape(name)}" '
            f'title="{html.escape(label)}">'
            '<svg class="sh-rail-icon" width="16" height="16" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
            f'aria-hidden="true"><path d="{html.escape(icon)}"></path></svg>'
            f'<span class="sh-rail-label">{html.escape(label)}</span>{extra}</a>'
        )
    return "".join(links)


def _rail(active: str = "/", inbox_count: int = 0) -> str:
    """The rail every server-rendered page carries, drawn from the one
    navigation definition."""
    current = next((item["label"] for item in _NAVIGATION
                    if _is_current_path(item["href"], active)), PRODUCT_NAME)
    phone = (
        '<div class="phone-bar">'
        f'<b class="brand-name">{PRODUCT_NAME}</b>'
        f'<span class="phone-current">{current}</span></div>'
    )
    return (
        f'<nav class="rail" id="main-rail" aria-label="Main">{phone}'
        f'<div class="brand"><b class="brand-name">{PRODUCT_NAME}</b></div>'
        f'{_rail_entries(active, inbox_count)}'
        f'<div class="user"><span class="avatar" aria-hidden="true" title="{PRODUCT_NAME}">{PRODUCT_INITIALS}</span>'
        f'<div><b class="user-name">{PRODUCT_NAME}</b><small>local only</small></div></div>'
        "</nav>"
    )


def document_head(title: str) -> str:
    """The head every server-rendered document shares, through the four
    shells: local stylesheet and theme boot only, nothing fetched from
    the network, no inline script. The CSP story (script-src 'self', the
    bundled .woff2 fonts, the hashed SPA bundles) is told here, once.

    `title` is the raw document title; it is escaped here.
    """
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<script src="/static/theme-boot.js"></script>
<link rel="stylesheet" href="/static/app.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to main content</a>"""


def page_footer(version: str, note: str = "", touches: bool = True) -> str:
    """The shared footer line: the version, an optional page note, and
    the what-this-touches link unless `touches` is False (the shells
    that are not full app pages keep the version line only).
    """
    note_html = f"<span>{html.escape(note)}</span>" if note else ""
    link = '<a href="/what-this-touches">What this app touches</a>' if touches else ""
    return (
        '<footer class="page-foot">'
        f'<span>{PRODUCT_NAME} <span class="mono">{html.escape(version)}</span>.</span>'
        f"{note_html}{link}</footer>"
    )


NOTICE_MAX_CHARS = 300


def status_line(text: str, kind: str = "status",
                href: str = "", label: str = "") -> str:
    """The one line that names an outcome where the reader is looking.

    `kind` is "status" for a success and "alert" for a failure. The role
    is chosen from an allow-list, never taken from the caller's string,
    because a handler forwards `notice_kind` straight from the URL: a
    crafted link must not close the attribute and inject markup. The line
    is escaped here and omitted when `text` is empty; a notice longer
    than NOTICE_MAX_CHARS is cut, so a URL cannot paste a wall of text.
    `href` and `label` add the one next step as a link inside the line,
    and only a same-desk path qualifies: an outcome line never becomes an
    open redirect.
    """
    if not text:
        return ""
    text = str(text)
    if len(text) > NOTICE_MAX_CHARS:
        text = text[:NOTICE_MAX_CHARS].rstrip()
    role = "alert" if kind == "alert" else "status"
    outcome = "failure" if role == "alert" else "success"
    link = ""
    if (label and href.startswith("/")
            and not href.startswith(("//", "/\\"))):
        link = (f' <a href="{html.escape(href, quote=True)}">'
                f"{html.escape(label)}</a>")
    return (
        f'<p class="page-status" role="{role}" data-outcome="{outcome}">'
        f'{html.escape(text)}{link}</p>'
    )


def page_shell(
    title: str,
    active: str,
    content_html: str,
    version: str,
    inbox_count: int = 0,
    wide: bool = False,
) -> str:
    """The shared document shell for the server-rendered pages: the rail
    beside the content column, a breadcrumb naming where you are, then
    the footer inside the same column that owns the version and the
    what-this-touches link. Navigation lives in the rail, so no page
    carries a dangling back-link.

    `content_html` is authored by the caller (each view escapes its own
    dynamic values) and sits inside the .doc column. `wide` widens the
    column for a page laid out as a grid of tiles (the Memory page).
    """
    esc_title = html.escape(title)
    return f"""{document_head(f"{title}, {PRODUCT_NAME}")}
<div class="app">{_rail(active, inbox_count)}
<main id="main"><p class="page-status" id="page-note" role="status" hidden></p><div class="{'doc doc-wide' if wide else 'doc'}">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">{PRODUCT_NAME}</a><span class="crumb-sep" aria-hidden="true">/</span><span aria-current="page">{esc_title}</span></nav>
{content_html}
{page_footer(version)}
</div>
</main>
</body>
</html>
"""


def render_decisions_widget(recommendations: list[dict], now, setup: list[dict] | None = None) -> Widget:
    """The Decisions card for the server-rendered dashboard.

    Shows the three soonest recommendations, each quoting the rule's own title
    and why line, with Not now as a plain form post so the card is dismissible
    without JavaScript. With no recommendations and a desk that is not set up
    yet, it shows the same setup rows as the SPA; with neither, it says so in
    the same words as the SPA: nothing is invented to fill it.
    """
    items = list(recommendations)
    rows = []
    for item in items[:3]:
        sample = '<span class="tag-sample">SAMPLE DATA</span>' if item.get("sample") else ""
        title = html.escape(str(item.get("title") or "A recommendation"))
        why_text = str(item.get("why") or "")
        if item.get("whySource") == "model":
            why_text += " · ranked by your endpoint"
        why = html.escape(why_text)
        href = html.escape(str(item.get("href") or "/agents"))
        label = html.escape(str(item.get("actionLabel") or "Open Agents"))
        card_id = html.escape(str(item.get("cardId") or ""))
        rows.append(
            "<li><div class=\"decision-text\">"
            f'<span class="decision-title">{title} {sample}</span>'
            f'<span class="decision-why">{why}</span></div>'
            '<span class="decision-actions">'
            f'<a class="btn btn-secondary btn-sm" href="{href}">{label}</a>'
            f'<form method="post" action="/inbox/cards/{card_id}/dismiss">'
            '<input type="hidden" name="reason" value="not-now">'
            '<button class="btn btn-secondary btn-sm" type="submit">Not now</button>'
            "</form></span></li>"
        )
    setup_rows = []
    if not rows:
        for item in list(setup or [])[:4]:
            title = html.escape(str(item.get("title") or ""))
            why = html.escape(str(item.get("why") or ""))
            href = html.escape(str(item.get("href") or "/settings"))
            label = html.escape(str(item.get("actionLabel") or "Open settings"))
            setup_rows.append(
                "<li><div class=\"decision-text\">"
                f'<span class="decision-title">{title}</span>'
                f'<span class="decision-why">{why}</span></div>'
                '<span class="decision-actions">'
                f'<a class="btn btn-secondary btn-sm" href="{href}">{label}</a>'
                "</span></li>"
            )
    if rows:
        body = '<ul class="decisions">' + "".join(rows) + "</ul>"
        extra = len(items) - len(rows)
        if extra > 0:
            body += f'<p class="empty">{extra} more in inbox.</p>'
    elif setup_rows:
        body = '<ul class="decisions">' + "".join(setup_rows) + "</ul>"
    else:
        body = '<div class="well"><p class="q">Nothing needs a decision.</p></div>'
    status = SAMPLE if any(item.get("sample") for item in items) else FRESH
    if items:
        stamp = f"{len(items)} waiting"
    elif setup_rows:
        stamp = "Getting set up"
    else:
        stamp = "Up to date"
    return Widget(
        id="decisions",
        title="Decisions",
        col="col-5",
        freshness=Freshness(status, stamp, now.strftime("%Y-%m-%dT%H:%M:%S")),
        body_html=body,
        foot_html="Built from facts you saved. Nothing leaves this machine.",
    )


def render_dashboard(widgets: Iterable[Widget], version: str, greeting: str, date_line: str, inbox_count: int = 0, skills: Iterable[dict] | None = None, connected_sources: int = 0, banner: str = "", sample: bool = False, notice: str = "", notice_kind: str = "status") -> str:
    """The full dashboard document: rail, greeting, skills, widgets, footer.

    The one source line is only ever the truth: nothing connected gets a
    gentle pointer to each card's connect step, anything connected gets a
    live count, and the labelled sample set is named as sample and never
    counted among the live sources. No card carries invented values.
    """
    cards = "".join(_widget_html(w) for w in widgets)
    strip = ""
    if skills:
        # Each button rides in its own form: the plain post answers with
        # the notice redirect.
        buttons = "".join(
            f"<form method='post' action='/skills/{html.escape(str(s['id']))}/run'>"
            f"<button class='skill-btn' data-skill-run='{html.escape(str(s['id']))}'>"
            f"{html.escape(s['name'])}</button></form>"
            for s in skills
        )
        strip = f"<div class='skills-strip' aria-label='Your skills'>{buttons}</div>"
    if connected_sources > 0:
        dot_class, source_line = "dot", f"Live: {connected_sources} of {len(SOURCE_IDS)} sources connected."
    elif sample:
        dot_class, source_line = "dot sample", "Sample data is on: nothing here is from your own files yet."
    else:
        dot_class, source_line = "dot sample", "Not connected yet: each card below has its own one-step connect."
    banner_html = (
        f"<div class='alert' role='status'>{html.escape(banner)}</div>"
        if banner else ""
    )
    return f"""{document_head(PRODUCT_NAME)}
<div class="app">
{_rail("/", inbox_count)}
<main id="main">
<p class="page-status" id="page-note" role="status" hidden></p>
{status_line(notice, notice_kind)}
<div class="topbar">
  <div>
    <h1>{html.escape(greeting)}</h1>
    <p class="sub"><span class="{dot_class}" aria-hidden="true"></span>{html.escape(date_line)} {html.escape(source_line)}</p>
  </div>
</div>
{banner_html}
{strip}
<section class="grid" aria-label="Dashboard">
{cards}
</section>
{page_footer(version, note="Cards show only what their connected sources report.")}
</main>
</div>
</body>
</html>
"""


def render_error_page(
    title: str, message: str, recovery_href: str = "",
) -> str:
    """The minimal same-language page for 401/403 answers.

    A 401 may carry one same-origin recovery link. The skip link still reaches a
    main region, so the error page obeys the same keyboard contract as every page.
    """
    recovery = ""
    if recovery_href:
        recovery = (
            f'<a class="btn btn-primary" href="{html.escape(recovery_href, quote=True)}">'
            "Reconnect</a>"
        )
    return f"""{document_head(f"{title}, {PRODUCT_NAME}")}
<main id="main" class="error-card">
<h1>{html.escape(title)}</h1>
<p>{html.escape(message)}</p>
{recovery}
</main>
</body>
</html>
"""


def render_not_found_page(message: str, version: str) -> str:
    """The 404 as a full app page: the shared shell keeps the navigation,
    and one Home link gives a wrong address a way back.

    `message` names what was not found; it is escaped here.
    """
    content = (
        "<h1>Nothing here</h1>"
        f"<p>{html.escape(message)}</p>"
        '<p><a class="btn btn-primary" href="/">Home</a></p>'
    )
    return page_shell("Nothing here", "", content, version)


def render_plain_fallback(
    title: str,
    active: str,
    version: str,
    inbox_count: int = 0,
    notice: str = "",
    notice_kind: str = "status",
    notice_href: str = "",
    notice_label: str = "",
) -> str:
    """The one plain page a migrated address answers with no interface build.

    Spec 036: a fallback only when the committed bundle is absent, with no
    per-surface no-script markup to maintain. The page keeps the rail (so
    every tab is reachable), the address's own title as its heading, and one
    sentence saying why the content is not here; it mounts no island and
    loads no page script. `notice` is a form post's outcome, shown when the
    post lands back on the address.
    """
    esc_title = html.escape(title)
    line = status_line(notice, notice_kind, notice_href, notice_label)
    return f"""{document_head(f"{title}, {PRODUCT_NAME}")}
<div class="app">{_rail(active, inbox_count)}
<main id="main"><div class="doc">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">{PRODUCT_NAME}</a><span class="crumb-sep" aria-hidden="true">/</span><span aria-current="page">{esc_title}</span></nav>
<h1>{esc_title}</h1>
{line}
<p class="empty">The interface files are not built in this checkout, so this page cannot show its content. Build the interface to use it.</p>
{page_footer(version)}
</div></main>
</div>
</body>
</html>
"""


def render_press_page(
    label: str,
    disclosure: list[str],
    version: str,
    text: str = "",
    source: str = "",
    note: str = "",
    refusal: str = "",
    stage_html: str = "",
    staged_id: str = "",
    inbox_count: int = 0,
) -> str:
    """What one pressed card answered, as a page of its own.

    The disclosure comes first and the answer second, because the promise
    and the result are read together: a person decides whether to press
    again from the same screen that shows what the press sent. A refusal
    is the whole answer when it happens: the page keeps the sentence and
    offers nothing to press.
    """
    lines = "".join(
        '<li>' + html.escape(str(line)) + "</li>" for line in disclosure
    )
    disclosed = f'<ul class="empty" aria-label="What this press sends">{lines}</ul>' if lines else ""
    if refusal:
        answer_html = '<div class="alert"><p>' + html.escape(refusal) + "</p></div>"
    else:
        answer_html = '<pre class="press-draft">' + html.escape(text) + "</pre>"
        if note:
            answer_html += '<p class="empty">' + html.escape(note) + "</p>"
        if source:
            answer_html += (
                '<p class="empty">Source: <span class="mono">'
                + html.escape(source)
                + "</span></p>"
            )
    staged = ""
    if staged_id:
        staged = (
            '<p class="empty">Staged as a card: <span class="mono">'
            + html.escape(staged_id)
            + '</span>. <a href="/inbox">Open the inbox</a> to accept or edit it.</p>'
        )
    content = (
        '<section class="card">'
        "<h2>" + html.escape(label) + "</h2>"
        + disclosed
        + answer_html
        + stage_html
        + staged
        + "</section>"
    )
    return page_shell(label, "/", content, version, inbox_count=inbox_count)


def render_walkthrough(watch_hint: str, explicit_path: str, version: str,
                       inbox_count: int = 0, calendar_off: bool = False,
                       platform: str | None = None,
                       outlook_html: str = "") -> str:
    """The Connect Outlook page, with the older ways folded under it.

    `outlook_html` is the one Connect Outlook control (sign in once, the
    desk reads the calendar and mail headers itself). "Other ways" keeps
    what still works without a sign-in: the Power Automate flow file, a
    calendar file picked, pasted or uploaded by hand, and saved .eml mail.
    An .ics export works on every OS; the flow is the Windows second way
    in, never the only way. The Check-now button re-reads, so the moment
    data arrives, the dashboard confirms.

    `calendar_off` is the boot pinned to no calendar: the page says
    reading is off instead of claiming the app watches a file the pin
    ignores. `platform` is the seam tests pass; None means this host.
    """
    label = platform if platform is not None else current_platform()
    windows = label == "win32"
    hint = html.escape(watch_hint)
    if calendar_off:
        watch_line = (
            "<p>Calendar reading is off on this desk, so no calendar file is read "
            "right now. When reading is turned on, the app will look here:</p>"
        )
        reset_html = (
            '<button class="btn btn-secondary" data-calendar-reset>'
            "Reset to automatic discovery</button>"
        )
    elif explicit_path:
        watch_line = (
            "<p>You chose a specific file, so automatic discovery is set "
            "aside and the app reads exactly:</p>"
        )
        reset_html = (
            '<button class="btn btn-secondary" data-calendar-reset>'
            "Back to automatic discovery</button>"
        )
    else:
        watch_line = "<p>Once the flow has run, the app finds the file here:</p>"
        reset_html = (
            '<button class="btn btn-secondary" data-calendar-reset>'
            "Reset to automatic discovery</button>"
        )
    headline = (f"""<h1>Connect Outlook</h1>
<p>Sign in once with your work account and {PRODUCT_NAME} reads your calendar
and mail headers itself, every 15 minutes. Nothing to build, nothing to export.</p>
{outlook_html}""" if outlook_html else "")
    if windows:
        content = headline + f"""<h2>Other ways</h2>
<p>For a desk that cannot sign in (no client ID, or the organisation will not
approve the app), these still work: the Power Automate flow below, a calendar
file picked or uploaded by hand, and saved .eml mail. Mail: save messages with
Save as into the mail folder chosen in <a href="/settings#sources">Settings</a>;
only their headers are read.</p>
<h3>A Power Automate flow</h3>
<p>{PRODUCT_NAME} reads one file that a small Power Automate flow keeps fresh
in your OneDrive. You create that flow once, in your browser: no admin,
no terminal, nothing installed. On any computer you can also upload the
.ics file your calendar app exports, just below.</p>
<ol>
<li>Open <b>make.powerautomate.com</b> in your browser and sign in with
your work account. Choose <b>Create</b>, then <b>Scheduled cloud flow</b>,
and let it run <b>every 30 minutes</b>.</li>
<li>Add the action <b>Get calendar view of events (V3)</b>. Point it at
your calendar, with today as the start date.</li>
<li>Add the action <b>Create file</b> (OneDrive for Business). Set the
folder path to <b>/agent-desk</b> (create it), the file name to
<b>calendar_sync.json</b>, and File Content to the calendar events value
from the previous step. Save the flow.</li>
</ol>
""" + watch_line + """
<pre>""" + hint + """</pre>
<p>The file looks like this (the flow builds it; this is only the shape):</p>
<pre>{
  "generatedAt": "2026-11-11T08:00:00",
  "events": [
    {"id": "evt-1", "subject": "Q4 pipeline review",
     "start": "2026-11-11T14:00:00", "end": "2026-11-11T15:00:00",
     "location": "Room Beaufort", "attendees": 6}
  ]
}</pre>
<h3>A calendar file</h3>
<p>If your data lands somewhere else, choose the file here: pick it with
the file dialog, paste its full path, or upload it by hand. Your choice
wins over automatic discovery, survives restarts, and the card refreshes
immediately. Reset returns to automatic.</p>"""
        flow_note = """<p>If your tenant blocks personal flows, ask the
technical owner: the same file can be produced any way IT prefers. The
app only ever reads it.</p>"""
    else:
        content = headline + f"""<h2>Other ways</h2>
<p>For a desk that cannot sign in (no client ID, or the organisation will not
approve the app), a calendar file still works: pick or upload it below. Mail:
save messages with Save as into the mail folder chosen in
<a href="/settings#sources">Settings</a>; only their headers are read.</p>
<h3>A calendar file</h3>
<p>{PRODUCT_NAME} reads one file: the .ics export from your calendar app.
Export it once from Google Calendar, Apple Calendar or Outlook, then
upload it here or pick it with the file dialog. No admin, no terminal,
nothing installed, and the page works the same on macOS and Linux.</p>"""
        if calendar_off:
            content += (
                "<p>Calendar reading is off on this desk, so no calendar file is "
                "read right now. Turn reading on in Settings, then upload the "
                "file here.</p>"
            )
        elif explicit_path:
            content += watch_line + "<pre>" + hint + "</pre>"
        flow_note = ""
    content += f"""
<div class="cardrow">
<button class="btn btn-secondary" data-calendar-pick>Pick a file</button>
""" + reset_html + """
</div>
<div class="well">
<input id="calendar-path" class="well-input" type="text"
placeholder="Full path to the calendar file" aria-label="Calendar file path">
<button class="btn btn-secondary" data-calendar-path>Use this path</button>
</div>
<div class="well">
<input id="calendar-file" type="file" accept=".ics,.json,text/calendar,application/json"
aria-label="Calendar file to upload">
<button class="btn btn-secondary" data-calendar-upload>Upload this file</button>
</div>
<div class="alert" id="calendar-note" hidden></div>
<div class="cardrow">
<form method="post" action="/sources/calendar-bridge/retest">
<button class="btn btn-primary" data-calendar-retest>Check for calendar data now</button>
</form>
</div>
{flow_note}
"""
    return page_shell("Connect Outlook", "", content, version, inbox_count=inbox_count)
