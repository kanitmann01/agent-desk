# Layout audit summary

Run folder: `D:\20-projects\Personal Agents\.scratch\030-8-walk\walks\pending\20261129-061725`
Elapsed: 824.8s
Command filters: conditions=fresh,full,plugins widths=1280 themes=unkey states=46 stress=off

## Counts

- Matrix rows: 133 (measured 132, skipped 1, failed 0)
- Findings: 96 total, 94 layout, 2 runtime
- Stress findings: 0; stress-only groups: 0
- Root-cause groups: 18

### By kind

| kind | count | stress |
| --- | ---: | ---: |
| runtime | 2 | 0 |
| tiny-type | 94 | 0 |

### By condition

| value | findings |
| --- | ---: |
| fresh | 16 |
| full | 52 |
| plugins | 26 |

### By width

| value | findings |
| --- | ---: |
| 1280 | 94 |

### By theme

| value | findings |
| --- | ---: |
| unkey | 94 |

### Coverage

Every planned combination was measured.

### Skipped states

- fresh 1280 unkey overlay-widget-menu: no widget overflow trigger on this dashboard

## Root causes

Order: non-stress before stress-only, high before medium before low, then by number of combinations affected.

### 1. [low] tiny-type: `div.w-body > div.w-body-inner > div.mkt-sample-grid > div.w-element > p.w-list-title`

- Group id: `0c2829a2d0`
- Classes: `w-list-title`
- Stress-only: no
- Combinations affected: 11
- Routes: /marketplace/plugin/competitor-watch, /marketplace/plugin/excel-report, /marketplace/plugin/excel-report/manage
- States: marketplace-manage-excel-report, marketplace-plugin-competitor-watch, marketplace-plugin-excel-report, overlay-instance-setup
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (fresh 1280px)
- Sample text: 'Fetched'
- Source guess: frontend/src/dashboard/PluginCardView.tsx:69, frontend/src/dashboard/PluginCardView.tsx:88, frontend/src/dashboard/PluginCardView.tsx:102
- Crops: `crops/0c2829a2d0__1.png`, `crops/0c2829a2d0__2.png`, `crops/0c2829a2d0__3.png`, `crops/0c2829a2d0__4.png`, `crops/0c2829a2d0__5.png`, `crops/0c2829a2d0__6.png`

### 2. [low] tiny-type: `div.cell.span-4 > div.card > article.widget > div.w-head.has-menu > span.badge-pilot`

- Group id: `5ea8ba69e4`
- Classes: `badge-pilot`
- Stress-only: no
- Combinations affected: 8
- Routes: /
- States: dashboard, overlay-customize, overlay-tracker-setup, overlay-widget-menu
- Conditions: full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (plugins 1280px)
- Sample text: 'PILOT'
- Source guess: frontend/src/components/WidgetCard.tsx:204, frontend/src/index.css:290, frontend/src/test/text-fit-dashboard.test.ts:185
- Crops: `crops/5ea8ba69e4__1.png`, `crops/5ea8ba69e4__2.png`, `crops/5ea8ba69e4__3.png`, `crops/5ea8ba69e4__4.png`, `crops/5ea8ba69e4__5.png`, `crops/5ea8ba69e4__6.png`

### 3. [low] tiny-type: `div.w-body > div.w-body-inner > div.w-body-stack > div.w-element > p.w-list-title`

- Group id: `ebb5ad527e`
- Classes: `w-list-title`
- Stress-only: no
- Combinations affected: 8
- Routes: /
- States: dashboard, overlay-customize, overlay-tracker-setup, overlay-widget-menu
- Conditions: full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (plugins 1280px)
- Sample text: 'Source file'
- Source guess: frontend/src/dashboard/PluginCardView.tsx:69, frontend/src/dashboard/PluginCardView.tsx:88, frontend/src/dashboard/PluginCardView.tsx:102
- Crops: `crops/ebb5ad527e__1.png`, `crops/ebb5ad527e__2.png`, `crops/ebb5ad527e__3.png`, `crops/ebb5ad527e__4.png`, `crops/ebb5ad527e__5.png`, `crops/ebb5ad527e__6.png`

### 4. [low] tiny-type: `div.ml-grid > div.ml-side > section.ml-tile > fieldset.ml-fieldset > legend`

- Group id: `1e345339e9`
- Classes: `(none)`
- Stress-only: no
- Combinations affected: 6
- Routes: /memory, /memory/encrypt
- States: memory, memory-encrypt
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (fresh 1280px)
- Sample text: 'Read from'
- Source guess: not found by class name
- Crops: `crops/1e345339e9__1.png`, `crops/1e345339e9__2.png`, `crops/1e345339e9__3.png`, `crops/1e345339e9__4.png`, `crops/1e345339e9__5.png`, `crops/1e345339e9__6.png`

### 5. [low] tiny-type: `main > div.doc.doc-wide > details.ml-maint > summary > span.ml-maint-chip`

- Group id: `570e79b03f`
- Classes: `ml-maint-chip`
- Stress-only: no
- Combinations affected: 6
- Routes: /memory, /memory/encrypt
- States: memory, memory-encrypt
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (fresh 1280px)
- Sample text: 'Not encrypted'
- Source guess: frontend/src/memory/loop/memory-loop.css:266, src/nexuusbot/server/memory_view.py:312
- Crops: `crops/570e79b03f__1.png`, `crops/570e79b03f__2.png`, `crops/570e79b03f__3.png`, `crops/570e79b03f__4.png`, `crops/570e79b03f__5.png`, `crops/570e79b03f__6.png`

### 6. [low] tiny-type: `ol.ml-flow > li.ml-step.ml-step-capture > a.ml-step-link > span.ml-step-top > span.ml-chip-quiet`

- Group id: `2e54b2a44d`
- Classes: `ml-chip-quiet`
- Stress-only: no
- Combinations affected: 6
- Routes: /memory, /memory/encrypt
- States: memory, memory-encrypt
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (fresh 1280px)
- Sample text: 'Rules'
- Source guess: frontend/src/memory/loop/memory-loop.css:25, frontend/src/memory/loop/memory-loop.css:27, frontend/src/memory/loop/memory-loop.css:63
- Crops: `crops/2e54b2a44d__1.png`, `crops/2e54b2a44d__2.png`, `crops/2e54b2a44d__3.png`, `crops/2e54b2a44d__4.png`, `crops/2e54b2a44d__5.png`, `crops/2e54b2a44d__6.png`

### 7. [low] tiny-type: `article.cell.cell-tracker.span-12 > div.tracker-card > section.tracker-reading > div.w-element > p.w-list-title`

- Group id: `28ac7d21f3`
- Classes: `w-list-title`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (full 1280px)
- Sample text: 'Trend'
- Source guess: frontend/src/dashboard/PluginCardView.tsx:69, frontend/src/dashboard/PluginCardView.tsx:88, frontend/src/dashboard/PluginCardView.tsx:102
- Crops: `crops/28ac7d21f3__1.png`, `crops/28ac7d21f3__2.png`, `crops/28ac7d21f3__3.png`

### 8. [low] tiny-type: `article.cell.cell-watch.span-6 > div.watch > div.watch-foot > div.watch-week-wrap > span.watch-week-label`

- Group id: `c39a22da82`
- Classes: `watch-week-label`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (full 1280px)
- Sample text: '7 days'
- Source guess: frontend/src/dashboard/cells.tsx:319, frontend/src/index.css:826
- Crops: `crops/c39a22da82__1.png`, `crops/c39a22da82__2.png`, `crops/c39a22da82__3.png`

### 9. [low] tiny-type: `div.brief > div.brief-col.brief-main > article.cell.cell-hero > header.cell-head > span.sample-tag`

- Group id: `f1e802775c`
- Classes: `sample-tag`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (full 1280px)
- Sample text: 'SAMPLE DATA'
- Source guess: frontend/src/dashboard/Brief.tsx:716, frontend/src/dashboard/cells.tsx:38, frontend/src/index.css:578
- Crops: `crops/f1e802775c__1.png`, `crops/f1e802775c__2.png`, `crops/f1e802775c__3.png`

### 10. [low] tiny-type: `div.brief > div.brief-col.brief-side > article.cell.cell-digest > header.cell-head > span.sample-tag`

- Group id: `b97a0cfec6`
- Classes: `sample-tag`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (full 1280px)
- Sample text: 'SAMPLE DATA'
- Source guess: frontend/src/dashboard/Brief.tsx:716, frontend/src/dashboard/cells.tsx:38, frontend/src/index.css:578
- Crops: `crops/b97a0cfec6__1.png`, `crops/b97a0cfec6__2.png`, `crops/b97a0cfec6__3.png`

### 11. [low] tiny-type: `div.brief-col.brief-side > article.cell.cell-digest > ol.digest > li > span.digest-src`

- Group id: `63a841b001`
- Classes: `digest-src`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (full 1280px)
- Sample text: 'CAL'
- Source guess: frontend/src/dashboard/cells.tsx:278, frontend/src/index.css:724, frontend/src/test/text-fit-dashboard.test.ts:296
- Crops: `crops/63a841b001__1.png`, `crops/63a841b001__2.png`, `crops/63a841b001__3.png`

### 12. [low] tiny-type: `div.w-body-inner > div.mkt-sample-grid > div.w-element > div.w-list-block > p.w-list-title`

- Group id: `6b190925da`
- Classes: `w-list-title`
- Stress-only: no
- Combinations affected: 3
- Routes: /marketplace/plugin/competitor-watch
- States: marketplace-plugin-competitor-watch
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (fresh 1280px)
- Sample text: 'What changed'
- Source guess: frontend/src/dashboard/PluginCardView.tsx:69, frontend/src/dashboard/PluginCardView.tsx:88, frontend/src/dashboard/PluginCardView.tsx:102
- Crops: `crops/6b190925da__1.png`, `crops/6b190925da__2.png`, `crops/6b190925da__3.png`

### 13. [low] tiny-type: `main > div.brief > article.cell.cell-watch.span-6 > header.cell-head > span.sample-tag`

- Group id: `bbf0af66bc`
- Classes: `sample-tag`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (full 1280px)
- Sample text: 'SAMPLE DATA'
- Source guess: frontend/src/dashboard/Brief.tsx:716, frontend/src/dashboard/cells.tsx:38, frontend/src/index.css:578
- Crops: `crops/bbf0af66bc__1.png`, `crops/bbf0af66bc__2.png`, `crops/bbf0af66bc__3.png`

### 14. [low] tiny-type: `main > div.doc > details.ml-maint > summary > span.ml-maint-chip`

- Group id: `91f9c29559`
- Classes: `ml-maint-chip`
- Stress-only: no
- Combinations affected: 3
- Routes: /memory/sweep
- States: memory-sweep
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (fresh 1280px)
- Sample text: 'Not encrypted'
- Source guess: frontend/src/memory/loop/memory-loop.css:266, src/nexuusbot/server/memory_view.py:312
- Crops: `crops/91f9c29559__1.png`, `crops/91f9c29559__2.png`, `crops/91f9c29559__3.png`

### 15. [low] tiny-type: `section.mkt-panel > div.mkt-field-grid > label.mkt-field.mkt-field-wide > span > small`

- Group id: `8ef1d0e4b1`
- Classes: `(none)`
- Stress-only: no
- Combinations affected: 3
- Routes: /marketplace/studio
- States: marketplace-studio
- Conditions: fresh, full, plugins
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (fresh 1280px)
- Sample text: '( 0 /120)'
- Source guess: not found by class name
- Crops: `crops/8ef1d0e4b1__1.png`, `crops/8ef1d0e4b1__2.png`, `crops/8ef1d0e4b1__3.png`

### 16. [low] tiny-type: `ul.decisions > li > div.decision-text > span.decision-title > span.sample-tag`

- Group id: `7ffcbc2e37`
- Classes: `sample-tag`
- Stress-only: no
- Combinations affected: 3
- Routes: /
- States: dashboard, overlay-tracker-setup, overlay-widget-menu
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (full 1280px)
- Sample text: 'SAMPLE DATA'
- Source guess: frontend/src/dashboard/Brief.tsx:716, frontend/src/dashboard/cells.tsx:38, frontend/src/index.css:578
- Crops: `crops/7ffcbc2e37__1.png`, `crops/7ffcbc2e37__2.png`, `crops/7ffcbc2e37__3.png`

### 17. [low] tiny-type: `div.cust-cell > div.tracker-card > section.tracker-reading > div.w-element > p.w-list-title`

- Group id: `28679eed9c`
- Classes: `w-list-title`
- Stress-only: no
- Combinations affected: 1
- Routes: /
- States: overlay-customize
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10.5px (full 1280px)
- Sample text: 'Trend'
- Source guess: frontend/src/dashboard/PluginCardView.tsx:69, frontend/src/dashboard/PluginCardView.tsx:88, frontend/src/dashboard/PluginCardView.tsx:102
- Crops: `crops/28679eed9c__1.png`

### 18. [low] tiny-type: `div.mkt-page > div.mkt-admin-grid > section.mkt-panel.mkt-admin-wide > div.mkt-field > small`

- Group id: `11c300f6ac`
- Classes: `(none)`
- Stress-only: no
- Combinations affected: 1
- Routes: /marketplace/admin
- States: marketplace-admin
- Conditions: full
- Widths: 1280
- Themes: unkey
- Worst metrics: 10px (full 1280px)
- Sample text: 'Verification runs on import. A rejected bundle leaves the curated policy in plac'
- Source guess: not found by class name
- Crops: `crops/11c300f6ac__1.png`

## Pending states

| verdict | controls |
| --- | ---: |
| instant | 894 |
| meets | 231 |
| native-dialog | 11 |
| native-validation | 13 |
| quiet | 3 |
| skipped | 353 |

Face verdicts: lit 405, idle 744, absent 3.
Controls not activated (no face sample): 353.

Quiet reads: 3 completed with no visible change (not dead).

face-missing: 0 busy control(s) showed a busy state with no lit face.

### Dead controls

Dead means no request started and the page signature (body structure and text, document attributes, scroll position, path, query and hash) did not change by 1,500 ms. A change first seen after 400 ms names the millisecond it was caught. A read that finished with no visible change is quiet above, not dead.

No dead controls.

| page | control | verdict | face | evidence |
| --- | --- | --- | --- | --- |
| dashboard | Collapse | meets | idle: idle | 1 request(s); label changed; page changed |
| dashboard | Unkey theme | skipped | - | already selected |
| dashboard | Coforge theme | instant | idle: idle | 1 request(s); page changed |
| dashboard | Momentuum blue theme | instant | idle: idle | 1 request(s); page changed |
| dashboard | Customize | meets | idle: idle | 1 request(s); label changed; page changed |
| dashboard | Not now | instant | idle: idle | 1 request(s); page changed |
| dashboard | Open | native-dialog | lit: reading | 2 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; file-picker request held; page changed |
| dashboard | Try it with sample data | meets | lit: working | 2 request(s); disabled; aria-busy; label changed; indicator button.text-btn; indicator span.btn-busy-dot; page changed |
| marketplace | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace | Unkey theme | skipped | - | already selected |
| marketplace | Coforge theme | instant | idle: idle | page changed |
| marketplace | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace | Search | skipped | - | already disabled |
| marketplace | All | skipped | - | already selected |
| marketplace | Finance | instant | idle: idle | page changed |
| marketplace | Time | instant | idle: idle | page changed |
| marketplace | Communication | instant | idle: idle | page changed |
| marketplace | Research | instant | idle: idle | page changed |
| marketplace | Operations | instant | idle: idle | page changed |
| marketplace | Command | instant | idle: idle | page changed |
| marketplace | Reference | instant | idle: idle | page changed |
| marketplace-search | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-search | Unkey theme | skipped | - | already selected |
| marketplace-search | Coforge theme | instant | idle: idle | page changed |
| marketplace-search | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-search | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-search | Search | quiet | idle: idle | no page change in 1500 ms |
| marketplace-search | All | skipped | - | already selected |
| marketplace-search | Finance | instant | idle: idle | page changed |
| marketplace-search | Time | instant | idle: idle | page changed |
| marketplace-search | Communication | instant | idle: idle | page changed |
| marketplace-search | Research | instant | idle: idle | page changed |
| marketplace-search | Operations | instant | idle: idle | page changed |
| marketplace-search | Command | instant | idle: idle | page changed |
| marketplace-search | Reference | instant | idle: idle | page changed |
| marketplace-category-research | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-category-research | Unkey theme | skipped | - | already selected |
| marketplace-category-research | Coforge theme | instant | idle: idle | page changed |
| marketplace-category-research | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-category-research | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-research | Search | skipped | - | already disabled |
| marketplace-category-research | All | instant | idle: idle | page changed |
| marketplace-category-research | Finance | instant | idle: idle | page changed |
| marketplace-category-research | Time | instant | idle: idle | page changed |
| marketplace-category-research | Communication | instant | idle: idle | page changed |
| marketplace-category-research | Research | skipped | - | already selected |
| marketplace-category-research | Operations | instant | idle: idle | page changed |
| marketplace-category-research | Command | instant | idle: idle | page changed |
| marketplace-category-research | Reference | instant | idle: idle | page changed |
| marketplace-category-reference | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-category-reference | Unkey theme | skipped | - | already selected |
| marketplace-category-reference | Coforge theme | instant | idle: idle | page changed |
| marketplace-category-reference | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-category-reference | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-reference | Search | skipped | - | already disabled |
| marketplace-category-reference | All | instant | idle: idle | page changed |
| marketplace-category-reference | Finance | instant | idle: idle | page changed |
| marketplace-category-reference | Time | instant | idle: idle | page changed |
| marketplace-category-reference | Communication | instant | idle: idle | page changed |
| marketplace-category-reference | Research | instant | idle: idle | page changed |
| marketplace-category-reference | Operations | instant | idle: idle | page changed |
| marketplace-category-reference | Command | instant | idle: idle | page changed |
| marketplace-category-reference | Reference | skipped | - | already selected |
| marketplace-category-communication | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-category-communication | Unkey theme | skipped | - | already selected |
| marketplace-category-communication | Coforge theme | instant | idle: idle | page changed |
| marketplace-category-communication | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-category-communication | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-communication | Search | skipped | - | already disabled |
| marketplace-category-communication | All | instant | idle: idle | page changed |
| marketplace-category-communication | Finance | instant | idle: idle | page changed |
| marketplace-category-communication | Time | instant | idle: idle | page changed |
| marketplace-category-communication | Communication | skipped | - | already selected |
| marketplace-category-communication | Research | instant | idle: idle | page changed |
| marketplace-category-communication | Operations | instant | idle: idle | page changed |
| marketplace-category-communication | Command | instant | idle: idle | page changed |
| marketplace-category-communication | Reference | instant | idle: idle | page changed |
| marketplace-plugin-competitor-watch | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-plugin-competitor-watch | Unkey theme | skipped | - | already selected |
| marketplace-plugin-competitor-watch | Coforge theme | instant | idle: idle | page changed |
| marketplace-plugin-competitor-watch | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-plugin-competitor-watch | Install plugin | skipped | - | already disabled |
| marketplace-plugin-competitor-watch | Copy digest | instant | idle: idle | page changed |
| marketplace-plugin-competitor-watch | Report this plugin | instant | idle: idle | label changed; page changed |
| marketplace-plugin-excel-report | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-plugin-excel-report | Unkey theme | skipped | - | already selected |
| marketplace-plugin-excel-report | Coforge theme | instant | idle: idle | page changed |
| marketplace-plugin-excel-report | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-plugin-excel-report | Install plugin | instant | idle: idle | page changed |
| marketplace-plugin-excel-report | Copy digest | instant | idle: idle | page changed |
| marketplace-plugin-excel-report | Report this plugin | instant | idle: idle | label changed; page changed |
| marketplace-plugin-presentation-starter | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-plugin-presentation-starter | Unkey theme | skipped | - | already selected |
| marketplace-plugin-presentation-starter | Coforge theme | instant | idle: idle | page changed |
| marketplace-plugin-presentation-starter | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-plugin-presentation-starter | Install plugin | instant | idle: idle | page changed |
| marketplace-plugin-presentation-starter | Copy digest | instant | idle: idle | page changed |
| marketplace-plugin-presentation-starter | Report this plugin | instant | idle: idle | label changed; page changed |
| marketplace-plugin-presentation-templates | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-plugin-presentation-templates | Unkey theme | skipped | - | already selected |
| marketplace-plugin-presentation-templates | Coforge theme | instant | idle: idle | page changed |
| marketplace-plugin-presentation-templates | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-plugin-presentation-templates | Install plugin | instant | idle: idle | page changed |
| marketplace-plugin-presentation-templates | Copy digest | instant | idle: idle | page changed |
| marketplace-plugin-presentation-templates | Report this plugin | instant | idle: idle | label changed; page changed |
| marketplace-manage-excel-report | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-manage-excel-report | Unkey theme | skipped | - | already selected |
| marketplace-manage-excel-report | Coforge theme | instant | idle: idle | page changed |
| marketplace-manage-excel-report | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-manage-excel-report | Install plugin | instant | idle: idle | page changed |
| marketplace-manage-excel-report | Copy digest | instant | idle: idle | page changed |
| marketplace-manage-excel-report | Report this plugin | instant | idle: idle | label changed; page changed |
| marketplace-pack-none | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-pack-none | Unkey theme | skipped | - | already selected |
| marketplace-pack-none | Coforge theme | instant | idle: idle | page changed |
| marketplace-pack-none | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-installed | Collapse | instant | idle: working | label changed; page changed |
| marketplace-installed | Unkey theme | skipped | - | already selected |
| marketplace-installed | Coforge theme | instant | idle: working | page changed |
| marketplace-installed | Momentuum blue theme | instant | idle: working | page changed |
| marketplace-publishers | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-publishers | Unkey theme | skipped | - | already selected |
| marketplace-publishers | Coforge theme | instant | idle: idle | page changed |
| marketplace-publishers | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-publisher-agent-desk | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-publisher-agent-desk | Unkey theme | skipped | - | already selected |
| marketplace-publisher-agent-desk | Coforge theme | instant | idle: idle | page changed |
| marketplace-publisher-agent-desk | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-publisher-agent-desk | Report this publisher | instant | idle: idle | label changed; page changed |
| marketplace-studio | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-studio | Unkey theme | skipped | - | already selected |
| marketplace-studio | Coforge theme | instant | idle: idle | page changed |
| marketplace-studio | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-studio | Run validator | instant | idle: idle | page changed |
| marketplace-studio | Install on this desk | skipped | - | already disabled |
| marketplace-studio | Publish for review | skipped | - | already disabled |
| marketplace-admin | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-admin | Unkey theme | skipped | - | already selected |
| marketplace-admin | Coforge theme | instant | idle: idle | page changed |
| marketplace-admin | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-trust | Expand navigation | instant | idle: idle | label changed; page changed |
| marketplace-trust | Unkey theme | skipped | - | already selected |
| marketplace-trust | Coforge theme | instant | idle: idle | page changed |
| marketplace-trust | Momentuum blue theme | instant | idle: idle | page changed |
| marketplace-notfound | Collapse | instant | idle: idle | label changed; page changed |
| marketplace-notfound | Unkey theme | skipped | - | already selected |
| marketplace-notfound | Coforge theme | instant | idle: idle | page changed |
| marketplace-notfound | Momentuum blue theme | instant | idle: idle | page changed |
| inbox | Expand navigation | instant | idle: idle | label changed; page changed |
| inbox | Unkey theme | skipped | - | already selected |
| inbox | Coforge theme | instant | idle: idle | page changed |
| inbox | Momentuum blue theme | instant | idle: idle | page changed |
| inbox | Show me what this looks like with sample data | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| assistant | Collapse | instant | idle: idle | label changed; page changed |
| assistant | Unkey theme | skipped | - | already selected |
| assistant | Coforge theme | instant | idle: idle | page changed |
| assistant | Momentuum blue theme | instant | idle: idle | page changed |
| assistant | Ask | native-validation | idle: listening | the browser's own message on Ask the assistant; page changed |
| agents | Expand navigation | instant | idle: idle | label changed; page changed |
| agents | Unkey theme | skipped | - | already selected |
| agents | Coforge theme | instant | idle: idle | page changed |
| agents | Momentuum blue theme | instant | idle: idle | page changed |
| agents | Run Presentation | skipped | - | already disabled |
| agents | Run Worksheet brief | native-validation | idle: listening | the browser's own message on e.g. the Q3 business review; page changed |
| memory | Collapse | instant | idle: idle | label changed; page changed |
| memory | Unkey theme | skipped | - | already selected |
| memory | Coforge theme | instant | idle: idle | page changed |
| memory | Momentuum blue theme | instant | idle: idle | page changed |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | Ask me first | meets | lit: working | 1 request(s); disabled; aria-busy; indicator button; page changed |
| memory | Save automatically | skipped | - | already selected |
| memory | Save fact | instant | idle: listening | page changed |
| memory | Facts 0 | skipped | - | already selected |
| memory | Entities 0 | instant | idle: idle | page changed |
| memory | Excerpts 0 | instant | idle: idle | page changed |
| memory | Observations 0 | instant | idle: idle | page changed |
| memory | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-graph | Expand navigation | instant | idle: idle | label changed; page changed |
| memory-graph | Unkey theme | skipped | - | already selected |
| memory-graph | Coforge theme | instant | idle: idle | page changed |
| memory-graph | Momentuum blue theme | instant | idle: idle | page changed |
| memory-sweep | Collapse | instant | idle: idle | label changed; page changed |
| memory-sweep | Unkey theme | skipped | - | already selected |
| memory-sweep | Coforge theme | instant | idle: idle | page changed |
| memory-sweep | Momentuum blue theme | instant | idle: idle | page changed |
| memory-sweep | Save fact | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Reflect | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| memory-sweep | Check | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-encrypt | Expand navigation | instant | idle: idle | label changed; page changed |
| memory-encrypt | Unkey theme | skipped | - | already selected |
| memory-encrypt | Coforge theme | instant | idle: idle | page changed |
| memory-encrypt | Momentuum blue theme | instant | idle: idle | page changed |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | Ask me first | meets | lit: working | 1 request(s); disabled; aria-busy; indicator button; page changed |
| memory-encrypt | Save automatically | skipped | - | already selected |
| memory-encrypt | Save fact | instant | idle: listening | page changed |
| memory-encrypt | Facts 0 | skipped | - | already selected |
| memory-encrypt | Entities 0 | instant | idle: idle | page changed |
| memory-encrypt | Excerpts 0 | instant | idle: idle | page changed |
| memory-encrypt | Observations 0 | instant | idle: idle | page changed |
| memory-encrypt | Check | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-encrypt | Encrypt memory | instant | lit: working | disabled; aria-busy; label changed; indicator details.ml-maint; indicator button.btn.btn-primary.btn-stack; page changed |
| mail | Collapse | instant | idle: idle | label changed; page changed |
| mail | Unkey theme | skipped | - | already selected |
| mail | Coforge theme | instant | idle: idle | page changed |
| mail | Momentuum blue theme | instant | idle: idle | page changed |
| capabilities | Expand navigation | instant | idle: idle | label changed; page changed |
| capabilities | Unkey theme | skipped | - | already selected |
| capabilities | Coforge theme | instant | idle: idle | page changed |
| capabilities | Momentuum blue theme | instant | idle: idle | page changed |
| capabilities | Re-test gate 1 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 2 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 3 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 4 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 5 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 6 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| peers | Collapse | instant | idle: idle | label changed; page changed |
| peers | Unkey theme | skipped | - | already selected |
| peers | Coforge theme | instant | idle: idle | page changed |
| peers | Momentuum blue theme | instant | idle: idle | page changed |
| peers | Generate a fresh code | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| peers | Pair | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings | Expand navigation | instant | idle: idle | label changed; page changed |
| settings | Unkey theme | skipped | - | already selected |
| settings | Coforge theme | instant | idle: idle | page changed |
| settings | Momentuum blue theme | instant | idle: idle | page changed |
| settings | Save | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | Collapse | instant | idle: idle | label changed; page changed |
| settings#ai | Unkey theme | skipped | - | already selected |
| settings#ai | Coforge theme | instant | idle: idle | page changed |
| settings#ai | Momentuum blue theme | instant | idle: idle | page changed |
| settings#ai | Save | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | Expand navigation | instant | idle: idle | label changed; page changed |
| settings#tools | Unkey theme | skipped | - | already selected |
| settings#tools | Coforge theme | instant | idle: idle | page changed |
| settings#tools | Momentuum blue theme | instant | idle: idle | page changed |
| settings#tools | Open a workbook | native-dialog | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.needs-script; indicator span.btn-label.btn-label-busy; file-picker request  |
| settings#tools | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | Fetch now | instant | lit: working | disabled; aria-busy; label changed; indicator section.card.settings-card; indicator button.btn.btn-secondary.btn-stack; page changed |
| settings#memory | Collapse | instant | idle: idle | label changed; page changed |
| settings#memory | Unkey theme | skipped | - | already selected |
| settings#memory | Coforge theme | instant | idle: idle | page changed |
| settings#memory | Momentuum blue theme | instant | idle: idle | page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | Forget everything | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#preferences | Expand navigation | instant | idle: idle | label changed; page changed |
| settings#preferences | Unkey theme | skipped | - | already selected |
| settings#preferences | Coforge theme | instant | idle: idle | page changed |
| settings#preferences | Momentuum blue theme | instant | idle: idle | page changed |
| settings#preferences | Save preferences | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#preferences | Unkey Dark, yellow-green | skipped | - | already selected |
| settings#preferences | Coforge Navy, coral | instant | idle: idle | page changed |
| settings#preferences | Momentuum blue Light, brand blue | instant | idle: idle | page changed |
| settings#advanced | Collapse | instant | idle: idle | label changed; page changed |
| settings#advanced | Unkey theme | skipped | - | already selected |
| settings#advanced | Coforge theme | instant | idle: idle | page changed |
| settings#advanced | Momentuum blue theme | instant | idle: idle | page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 3 (normal) | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 6 | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 30 days | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 7 or higher | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Run now | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save folder | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Check now | instant | lit: working | disabled; aria-busy; label changed; indicator section.card.settings-card; indicator button.btn.btn-secondary.btn-stack; page changed |
| settings#advanced | Save timeout | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save path | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save addresses | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings-activity | Expand navigation | instant | idle: idle | label changed; page changed |
| settings-activity | Unkey theme | skipped | - | already selected |
| settings-activity | Coforge theme | instant | idle: idle | page changed |
| settings-activity | Momentuum blue theme | instant | idle: idle | page changed |
| walkthrough-calendar | Collapse | instant | idle: idle | label changed; page changed |
| walkthrough-calendar | Unkey theme | skipped | - | already selected |
| walkthrough-calendar | Coforge theme | instant | idle: idle | page changed |
| walkthrough-calendar | Momentuum blue theme | instant | idle: idle | page changed |
| walkthrough-calendar | Pick a file | native-dialog | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; file-picker request hel |
| walkthrough-calendar | Reset to automatic discovery | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| walkthrough-calendar | Use this path | instant | idle: idle | page changed |
| walkthrough-calendar | Upload this file | instant | idle: idle | page changed |
| walkthrough-calendar | Check for calendar data now | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| what-this-touches | Expand navigation | instant | idle: idle | label changed; page changed |
| what-this-touches | Unkey theme | skipped | - | already selected |
| what-this-touches | Coforge theme | instant | idle: idle | page changed |
| what-this-touches | Momentuum blue theme | instant | idle: idle | page changed |
| wizard | Ask | instant | absent | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator div; page changed |
| error-page | (page) | skipped | - | page has no controls by design |
| overlay-widget-menu | (page) | skipped | - | no widget overflow trigger on this dashboard |
| overlay-customize | Collapse | instant | idle: idle | label changed; page changed |
| overlay-customize | Unkey theme | skipped | - | already selected |
| overlay-customize | Coforge theme | instant | idle: idle | page changed |
| overlay-customize | Momentuum blue theme | instant | idle: idle | page changed |
| overlay-customize | Done customizing | instant | idle: idle | page changed |
| overlay-customize | Drag to reorder Sales, last 24 hours | skipped | - | drag handle |
| overlay-customize | Move up | skipped | - | already disabled |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: idle | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Sales, last 24 hours | instant | idle: idle | page changed |
| overlay-customize | Drag to reorder Today's key commitment | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: idle | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Today's key commitment | instant | idle: idle | page changed |
| overlay-customize | Drag to reorder Research | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | skipped | - | already disabled |
| overlay-customize | Rename | instant | idle: idle | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Research | instant | idle: idle | page changed |
| dashboard | Collapse | meets | idle: waiting | 1 request(s); label changed; page changed |
| dashboard | Unkey theme | skipped | - | already selected |
| dashboard | Coforge theme | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Momentuum blue theme | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Customize | meets | idle: waiting | 1 request(s); label changed; page changed |
| dashboard | Not now | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Open | native-dialog | lit: reading | 2 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; file-picker request held; page changed |
| dashboard | Try it with sample data | meets | lit: working | 2 request(s); disabled; aria-busy; label changed; indicator button.text-btn; indicator span.btn-busy-dot; page changed |
| dashboard | Set up | instant | idle: idle | 1 request(s); page changed |
| dashboard | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Save | native-validation | idle: waiting | the browser's own message on manual-audit-overflow; no page change in 400 ms |
| marketplace | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace | Unkey theme | skipped | - | already selected |
| marketplace | Coforge theme | instant | idle: waiting | page changed |
| marketplace | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace | Search | skipped | - | already disabled |
| marketplace | All | skipped | - | already selected |
| marketplace | Finance | instant | idle: waiting | page changed |
| marketplace | Time | instant | idle: waiting | page changed |
| marketplace | Communication | instant | idle: waiting | page changed |
| marketplace | Research | instant | idle: waiting | page changed |
| marketplace | Operations | instant | idle: waiting | page changed |
| marketplace | Command | instant | idle: waiting | page changed |
| marketplace | Reference | instant | idle: waiting | page changed |
| marketplace-search | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-search | Unkey theme | skipped | - | already selected |
| marketplace-search | Coforge theme | instant | idle: waiting | page changed |
| marketplace-search | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-search | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-search | Search | quiet | idle: waiting | no page change in 1500 ms |
| marketplace-search | All | skipped | - | already selected |
| marketplace-search | Finance | instant | idle: waiting | page changed |
| marketplace-search | Time | instant | idle: waiting | page changed |
| marketplace-search | Communication | instant | idle: waiting | page changed |
| marketplace-search | Research | instant | idle: waiting | page changed |
| marketplace-search | Operations | instant | idle: waiting | page changed |
| marketplace-search | Command | instant | idle: waiting | page changed |
| marketplace-search | Reference | instant | idle: waiting | page changed |
| marketplace-category-research | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-category-research | Unkey theme | skipped | - | already selected |
| marketplace-category-research | Coforge theme | instant | idle: waiting | page changed |
| marketplace-category-research | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-category-research | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-research | Search | skipped | - | already disabled |
| marketplace-category-research | All | instant | idle: waiting | page changed |
| marketplace-category-research | Finance | instant | idle: waiting | page changed |
| marketplace-category-research | Time | instant | idle: waiting | page changed |
| marketplace-category-research | Communication | instant | idle: waiting | page changed |
| marketplace-category-research | Research | skipped | - | already selected |
| marketplace-category-research | Operations | instant | idle: waiting | page changed |
| marketplace-category-research | Command | instant | idle: waiting | page changed |
| marketplace-category-research | Reference | instant | idle: waiting | page changed |
| marketplace-category-reference | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-category-reference | Unkey theme | skipped | - | already selected |
| marketplace-category-reference | Coforge theme | instant | idle: waiting | page changed |
| marketplace-category-reference | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-category-reference | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-reference | Search | skipped | - | already disabled |
| marketplace-category-reference | All | instant | idle: waiting | page changed |
| marketplace-category-reference | Finance | instant | idle: waiting | page changed |
| marketplace-category-reference | Time | instant | idle: waiting | page changed |
| marketplace-category-reference | Communication | instant | idle: waiting | page changed |
| marketplace-category-reference | Research | instant | idle: waiting | page changed |
| marketplace-category-reference | Operations | instant | idle: waiting | page changed |
| marketplace-category-reference | Command | instant | idle: waiting | page changed |
| marketplace-category-reference | Reference | skipped | - | already selected |
| marketplace-category-communication | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-category-communication | Unkey theme | skipped | - | already selected |
| marketplace-category-communication | Coforge theme | instant | idle: waiting | page changed |
| marketplace-category-communication | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-category-communication | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-communication | Search | skipped | - | already disabled |
| marketplace-category-communication | All | instant | idle: waiting | page changed |
| marketplace-category-communication | Finance | instant | idle: waiting | page changed |
| marketplace-category-communication | Time | instant | idle: waiting | page changed |
| marketplace-category-communication | Communication | skipped | - | already selected |
| marketplace-category-communication | Research | instant | idle: waiting | page changed |
| marketplace-category-communication | Operations | instant | idle: waiting | page changed |
| marketplace-category-communication | Command | instant | idle: waiting | page changed |
| marketplace-category-communication | Reference | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-competitor-watch | Unkey theme | skipped | - | already selected |
| marketplace-plugin-competitor-watch | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-excel-report | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-excel-report | Unkey theme | skipped | - | already selected |
| marketplace-plugin-excel-report | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-excel-report | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-excel-report | Roll back | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-excel-report | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-starter | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-starter | Unkey theme | skipped | - | already selected |
| marketplace-plugin-presentation-starter | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-starter | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-starter | Roll back | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-starter | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-templates | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-templates | Unkey theme | skipped | - | already selected |
| marketplace-plugin-presentation-templates | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-templates | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-templates | Roll back | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-templates | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-manage-excel-report | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-manage-excel-report | Unkey theme | skipped | - | already selected |
| marketplace-manage-excel-report | Coforge theme | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-manage-excel-report | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-manage-excel-report | Roll back | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Purge data | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Uninstall | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Copy digest | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Set up a new instance | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-manage-excel-report | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-pack-none | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-pack-none | Unkey theme | skipped | - | already selected |
| marketplace-pack-none | Coforge theme | instant | idle: waiting | page changed |
| marketplace-pack-none | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-installed | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-installed | Unkey theme | skipped | - | already selected |
| marketplace-installed | Coforge theme | instant | idle: waiting | page changed |
| marketplace-installed | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-publishers | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-publishers | Unkey theme | skipped | - | already selected |
| marketplace-publishers | Coforge theme | instant | idle: waiting | page changed |
| marketplace-publishers | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-publisher-agent-desk | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-publisher-agent-desk | Unkey theme | skipped | - | already selected |
| marketplace-publisher-agent-desk | Coforge theme | instant | idle: waiting | page changed |
| marketplace-publisher-agent-desk | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-publisher-agent-desk | Report this publisher | instant | idle: waiting | label changed; page changed |
| marketplace-studio | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-studio | Unkey theme | skipped | - | already selected |
| marketplace-studio | Coforge theme | instant | idle: waiting | page changed |
| marketplace-studio | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-studio | Run validator | instant | idle: waiting | page changed |
| marketplace-studio | Install on this desk | skipped | - | already disabled |
| marketplace-studio | Publish for review | skipped | - | already disabled |
| marketplace-admin | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-admin | Unkey theme | skipped | - | already selected |
| marketplace-admin | Coforge theme | instant | idle: waiting | page changed |
| marketplace-admin | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-trust | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-trust | Unkey theme | skipped | - | already selected |
| marketplace-trust | Coforge theme | instant | idle: waiting | page changed |
| marketplace-trust | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-notfound | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-notfound | Unkey theme | skipped | - | already selected |
| marketplace-notfound | Coforge theme | instant | idle: waiting | page changed |
| marketplace-notfound | Momentuum blue theme | instant | idle: waiting | page changed |
| inbox | Expand navigation | instant | idle: waiting | label changed; page changed |
| inbox | Unkey theme | skipped | - | already selected |
| inbox | Coforge theme | instant | idle: waiting | page changed |
| inbox | Momentuum blue theme | instant | idle: waiting | page changed |
| inbox | Remove them | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| assistant | Collapse | instant | idle: waiting | label changed; page changed |
| assistant | Unkey theme | skipped | - | already selected |
| assistant | Coforge theme | instant | idle: waiting | page changed |
| assistant | Momentuum blue theme | instant | idle: waiting | page changed |
| assistant | Ask | native-validation | idle: waiting | the browser's own message on Ask the assistant; no page change in 1500 ms |
| agents | Expand navigation | instant | idle: waiting | label changed; page changed |
| agents | Unkey theme | skipped | - | already selected |
| agents | Coforge theme | instant | idle: waiting | page changed |
| agents | Momentuum blue theme | instant | idle: waiting | page changed |
| agents | Run Presentation | skipped | - | already disabled |
| agents | Run Worksheet brief | native-validation | idle: waiting | the browser's own message on e.g. the Q3 business review; no page change in 1500 ms |
| memory | Collapse | instant | idle: waiting | label changed; page changed |
| memory | Unkey theme | skipped | - | already selected |
| memory | Coforge theme | instant | idle: waiting | page changed |
| memory | Momentuum blue theme | instant | idle: waiting | page changed |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | Ask me first | meets | lit: working | 1 request(s); disabled; aria-busy; indicator button; page changed |
| memory | Save automatically | skipped | - | already selected |
| memory | Save fact | instant | idle: waiting | page changed |
| memory | Facts 0 | skipped | - | already selected |
| memory | Entities 0 | instant | idle: waiting | page changed |
| memory | Excerpts 0 | instant | idle: waiting | page changed |
| memory | Observations 0 | instant | idle: waiting | page changed |
| memory | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-graph | Expand navigation | instant | idle: waiting | label changed; page changed |
| memory-graph | Unkey theme | skipped | - | already selected |
| memory-graph | Coforge theme | instant | idle: waiting | page changed |
| memory-graph | Momentuum blue theme | instant | idle: waiting | page changed |
| memory-sweep | Collapse | instant | idle: waiting | label changed; page changed |
| memory-sweep | Unkey theme | skipped | - | already selected |
| memory-sweep | Coforge theme | instant | idle: waiting | page changed |
| memory-sweep | Momentuum blue theme | instant | idle: waiting | page changed |
| memory-sweep | Save fact | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Reflect | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| memory-sweep | Check | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-encrypt | Expand navigation | instant | idle: waiting | label changed; page changed |
| memory-encrypt | Unkey theme | skipped | - | already selected |
| memory-encrypt | Coforge theme | instant | idle: waiting | page changed |
| memory-encrypt | Momentuum blue theme | instant | idle: waiting | page changed |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | Ask me first | meets | lit: working | 1 request(s); disabled; aria-busy; indicator button; page changed |
| memory-encrypt | Save automatically | skipped | - | already selected |
| memory-encrypt | Save fact | instant | idle: waiting | page changed |
| memory-encrypt | Facts 0 | skipped | - | already selected |
| memory-encrypt | Entities 0 | instant | idle: waiting | page changed |
| memory-encrypt | Excerpts 0 | instant | idle: waiting | page changed |
| memory-encrypt | Observations 0 | instant | idle: waiting | page changed |
| memory-encrypt | Check | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-encrypt | Encrypt memory | instant | lit: working | disabled; aria-busy; label changed; indicator details.ml-maint; indicator button.btn.btn-primary.btn-stack; page changed |
| mail | Collapse | instant | idle: waiting | label changed; page changed |
| mail | Unkey theme | skipped | - | already selected |
| mail | Coforge theme | instant | idle: waiting | page changed |
| mail | Momentuum blue theme | instant | idle: waiting | page changed |
| capabilities | Expand navigation | instant | idle: waiting | label changed; page changed |
| capabilities | Unkey theme | skipped | - | already selected |
| capabilities | Coforge theme | instant | idle: waiting | page changed |
| capabilities | Momentuum blue theme | instant | idle: waiting | page changed |
| capabilities | Re-test gate 1 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 2 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 3 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 4 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 5 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 6 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| peers | Collapse | instant | idle: waiting | label changed; page changed |
| peers | Unkey theme | skipped | - | already selected |
| peers | Coforge theme | instant | idle: waiting | page changed |
| peers | Momentuum blue theme | instant | idle: waiting | page changed |
| peers | Generate a fresh code | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| peers | Pair | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings | Unkey theme | skipped | - | already selected |
| settings | Coforge theme | instant | idle: waiting | page changed |
| settings | Momentuum blue theme | instant | idle: waiting | page changed |
| settings | Save | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | Collapse | instant | idle: waiting | label changed; page changed |
| settings#ai | Unkey theme | skipped | - | already selected |
| settings#ai | Coforge theme | instant | idle: waiting | page changed |
| settings#ai | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#ai | Save | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings#tools | Unkey theme | skipped | - | already selected |
| settings#tools | Coforge theme | instant | idle: waiting | page changed |
| settings#tools | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#tools | Open a workbook | native-dialog | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.needs-script; indicator span.btn-label.btn-label-busy; file-picker request  |
| settings#tools | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | Fetch now | instant | lit: working | disabled; aria-busy; label changed; indicator section.card.settings-card; indicator button.btn.btn-secondary.btn-stack; page changed |
| settings#memory | Collapse | instant | idle: waiting | label changed; page changed |
| settings#memory | Unkey theme | skipped | - | already selected |
| settings#memory | Coforge theme | instant | idle: waiting | page changed |
| settings#memory | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | Forget everything | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#preferences | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings#preferences | Unkey theme | skipped | - | already selected |
| settings#preferences | Coforge theme | instant | idle: waiting | page changed |
| settings#preferences | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#preferences | Save preferences | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#preferences | Unkey Dark, yellow-green | skipped | - | already selected |
| settings#preferences | Coforge Navy, coral | instant | idle: waiting | page changed |
| settings#preferences | Momentuum blue Light, brand blue | instant | idle: waiting | page changed |
| settings#advanced | Collapse | instant | idle: waiting | label changed; page changed |
| settings#advanced | Unkey theme | skipped | - | already selected |
| settings#advanced | Coforge theme | instant | idle: waiting | page changed |
| settings#advanced | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 3 (normal) | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 6 | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 30 days | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 7 or higher | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Run now | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save folder | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Check now | instant | lit: working | disabled; aria-busy; label changed; indicator section.card.settings-card; indicator button.btn.btn-secondary.btn-stack; page changed |
| settings#advanced | Save timeout | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save path | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save addresses | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings-activity | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings-activity | Unkey theme | skipped | - | already selected |
| settings-activity | Coforge theme | instant | idle: waiting | page changed |
| settings-activity | Momentuum blue theme | instant | idle: waiting | page changed |
| walkthrough-calendar | Collapse | instant | idle: waiting | label changed; page changed |
| walkthrough-calendar | Unkey theme | skipped | - | already selected |
| walkthrough-calendar | Coforge theme | instant | idle: waiting | page changed |
| walkthrough-calendar | Momentuum blue theme | instant | idle: waiting | page changed |
| walkthrough-calendar | Pick a file | native-dialog | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; file-picker request hel |
| walkthrough-calendar | Reset to automatic discovery | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| walkthrough-calendar | Use this path | instant | idle: waiting | page changed |
| walkthrough-calendar | Upload this file | instant | idle: waiting | page changed |
| walkthrough-calendar | Check for calendar data now | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| what-this-touches | Expand navigation | instant | idle: waiting | label changed; page changed |
| what-this-touches | Unkey theme | skipped | - | already selected |
| what-this-touches | Coforge theme | instant | idle: waiting | page changed |
| what-this-touches | Momentuum blue theme | instant | idle: waiting | page changed |
| wizard | Ask | instant | absent | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator div; page changed |
| error-page | (page) | skipped | - | page has no controls by design |
| overlay-widget-menu | Collapse | instant | idle: waiting | label changed; page changed |
| overlay-widget-menu | Unkey theme | skipped | - | already selected |
| overlay-widget-menu | Coforge theme | instant | idle: waiting | page changed |
| overlay-widget-menu | Momentuum blue theme | instant | idle: waiting | page changed |
| overlay-widget-menu | Customize | instant | idle: waiting | label changed; page changed |
| overlay-widget-menu | Not now | instant | idle: waiting | page changed |
| overlay-widget-menu | Open | native-dialog | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; file-picker request held; page changed |
| overlay-widget-menu | Try it with sample data | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.text-btn; indicator span.btn-busy-dot; page changed |
| overlay-widget-menu | Set up | instant | idle: idle | page changed |
| overlay-widget-menu | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | instant | idle: waiting | page changed |
| overlay-widget-menu | Save | native-validation | idle: waiting | the browser's own message on manual-audit-overflow; no page change in 1500 ms |
| overlay-tracker-setup | Expand navigation | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Unkey theme | skipped | - | already selected |
| overlay-tracker-setup | Coforge theme | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Momentuum blue theme | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Customize | skipped | - | covered by div.setup-sheet "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Not now | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Open | skipped | - | covered by svg.chart-sketch-line |
| overlay-tracker-setup | Try it with sample data | skipped | - | covered by div.setup-open-copy "Open the workbook. Nothing is read until you confirm. Reads A copy of the file, " |
| overlay-tracker-setup | Set up | skipped | - | covered by button.btn.btn-secondary "Type a path or upload instead" |
| overlay-tracker-setup | Close | instant | idle: waiting | label changed; page changed |
| overlay-tracker-setup | Open a workbook | native-dialog | idle: idle | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-pending; indicator span.btn-busy-dot; file-picker request held; page chan |
| overlay-tracker-setup | Type a path or upload instead | instant | idle: idle | page changed |
| overlay-tracker-setup | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | skipped | - | covered by div.setup-sheet "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Save | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-customize | Expand navigation | instant | idle: waiting | label changed; page changed |
| overlay-customize | Unkey theme | skipped | - | already selected |
| overlay-customize | Coforge theme | instant | idle: waiting | page changed |
| overlay-customize | Momentuum blue theme | instant | idle: waiting | page changed |
| overlay-customize | Done customizing | instant | idle: waiting | page changed |
| overlay-customize | Drag to reorder Sales, last 24 hours | skipped | - | drag handle |
| overlay-customize | Move up | skipped | - | already disabled |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Sales, last 24 hours | instant | idle: waiting | page changed |
| overlay-customize | Drag to reorder Today's key commitment | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Today's key commitment | instant | idle: waiting | page changed |
| overlay-customize | Drag to reorder Research | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Research | instant | idle: waiting | page changed |
| overlay-customize | Drag to reorder Regional Pipeline Operations Console with Quarterly Forecast and Review | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | instant | idle: waiting | page changed |
| overlay-customize | Save | native-validation | idle: waiting | the browser's own message on manual-audit-overflow; no page change in 1500 ms |
| overlay-customize | Drag to reorder Workbook tracker | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | skipped | - | already disabled |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Set up | instant | idle: idle | page changed |
| overlay-instance-setup | Collapse | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Unkey theme | skipped | - | already selected |
| overlay-instance-setup | Coforge theme | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Momentuum blue theme | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Disable | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Re-test | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Roll back | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Purge data | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Uninstall | skipped | - | covered by section.setup-open "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Copy digest | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Set up a new instance | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Re-run validator | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Report this plugin | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Close | instant | idle: waiting | label changed; page changed |
| overlay-instance-setup | Create instance | skipped | - | already disabled |
| overlay-purge | Collapse | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Unkey theme | skipped | - | already selected |
| overlay-purge | Coforge theme | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Momentuum blue theme | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Roll back | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Purge data | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Uninstall | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Uninstall | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Purge data | skipped | - | covered by div.mkt-sheet-body "This deletes 226 B of plugin data and its install record. There is no undo. Type" |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Roll back | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Purge data | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Uninstall | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by span "Type delete-data:audit-overflow to confirm" |
| overlay-purge | Roll back | skipped | - | covered by code "delete-data:audit-overflow" |
| overlay-purge | Purge data | skipped | - | covered by span "Type delete-data:audit-overflow to confirm" |
| overlay-purge | Uninstall | skipped | - | covered by span "Type delete-data:audit-overflow to confirm" |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Roll back | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Purge data | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Uninstall | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Cancel | instant | idle: waiting | label changed; page changed |
| overlay-purge | Purge data | skipped | - | already disabled |
| dashboard | Collapse | meets | idle: waiting | 1 request(s); label changed; page changed |
| dashboard | Unkey theme | skipped | - | already selected |
| dashboard | Coforge theme | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Momentuum blue theme | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Customize | meets | idle: waiting | 1 request(s); label changed; page changed |
| dashboard | Research | skipped | - | already disabled |
| dashboard | Not now | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Open | skipped | - | already selected |
| dashboard | Hide sample data | meets | lit: working | 2 request(s); disabled; aria-busy; label changed; indicator button.text-btn; indicator span.btn-busy-dot; page changed |
| dashboard | Retest | meets | lit: reading | 2 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-start; indicator span.btn-busy-dot; page changed |
| dashboard | Not now | meets | lit: working | 2 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; page changed |
| dashboard | Edit | instant | idle: idle | 1 request(s); page changed |
| dashboard | Explain this range | meets | lit: thinking | 2 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; page changed |
| dashboard | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | instant | idle: waiting | 1 request(s); page changed |
| dashboard | Save | native-validation | idle: waiting | the browser's own message on manual-audit-overflow; no page change in 400 ms |
| marketplace | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace | Unkey theme | skipped | - | already selected |
| marketplace | Coforge theme | instant | idle: waiting | page changed |
| marketplace | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace | Search | skipped | - | already disabled |
| marketplace | All | skipped | - | already selected |
| marketplace | Finance | instant | idle: waiting | page changed |
| marketplace | Time | instant | idle: waiting | page changed |
| marketplace | Communication | instant | idle: waiting | page changed |
| marketplace | Research | instant | idle: waiting | page changed |
| marketplace | Operations | instant | idle: waiting | page changed |
| marketplace | Command | instant | idle: waiting | page changed |
| marketplace | Reference | instant | idle: waiting | page changed |
| marketplace-search | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-search | Unkey theme | skipped | - | already selected |
| marketplace-search | Coforge theme | instant | idle: waiting | page changed |
| marketplace-search | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-search | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-search | Search | quiet | idle: waiting | no page change in 1500 ms |
| marketplace-search | All | skipped | - | already selected |
| marketplace-search | Finance | instant | idle: waiting | page changed |
| marketplace-search | Time | instant | idle: waiting | page changed |
| marketplace-search | Communication | instant | idle: waiting | page changed |
| marketplace-search | Research | instant | idle: waiting | page changed |
| marketplace-search | Operations | instant | idle: waiting | page changed |
| marketplace-search | Command | instant | idle: waiting | page changed |
| marketplace-search | Reference | instant | idle: waiting | page changed |
| marketplace-category-research | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-category-research | Unkey theme | skipped | - | already selected |
| marketplace-category-research | Coforge theme | instant | idle: waiting | page changed |
| marketplace-category-research | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-category-research | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-research | Search | skipped | - | already disabled |
| marketplace-category-research | All | instant | idle: waiting | page changed |
| marketplace-category-research | Finance | instant | idle: waiting | page changed |
| marketplace-category-research | Time | instant | idle: waiting | page changed |
| marketplace-category-research | Communication | instant | idle: waiting | page changed |
| marketplace-category-research | Research | skipped | - | already selected |
| marketplace-category-research | Operations | instant | idle: waiting | page changed |
| marketplace-category-research | Command | instant | idle: waiting | page changed |
| marketplace-category-research | Reference | instant | idle: waiting | page changed |
| marketplace-category-reference | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-category-reference | Unkey theme | skipped | - | already selected |
| marketplace-category-reference | Coforge theme | instant | idle: waiting | page changed |
| marketplace-category-reference | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-category-reference | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-reference | Search | skipped | - | already disabled |
| marketplace-category-reference | All | instant | idle: waiting | page changed |
| marketplace-category-reference | Finance | instant | idle: waiting | page changed |
| marketplace-category-reference | Time | instant | idle: waiting | page changed |
| marketplace-category-reference | Communication | instant | idle: waiting | page changed |
| marketplace-category-reference | Research | instant | idle: waiting | page changed |
| marketplace-category-reference | Operations | instant | idle: waiting | page changed |
| marketplace-category-reference | Command | instant | idle: waiting | page changed |
| marketplace-category-reference | Reference | skipped | - | already selected |
| marketplace-category-communication | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-category-communication | Unkey theme | skipped | - | already selected |
| marketplace-category-communication | Coforge theme | instant | idle: waiting | page changed |
| marketplace-category-communication | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-category-communication | Describe a plugin in plain English | instant | idle: idle | page changed |
| marketplace-category-communication | Search | skipped | - | already disabled |
| marketplace-category-communication | All | instant | idle: waiting | page changed |
| marketplace-category-communication | Finance | instant | idle: waiting | page changed |
| marketplace-category-communication | Time | instant | idle: waiting | page changed |
| marketplace-category-communication | Communication | skipped | - | already selected |
| marketplace-category-communication | Research | instant | idle: waiting | page changed |
| marketplace-category-communication | Operations | instant | idle: waiting | page changed |
| marketplace-category-communication | Command | instant | idle: waiting | page changed |
| marketplace-category-communication | Reference | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-competitor-watch | Unkey theme | skipped | - | already selected |
| marketplace-plugin-competitor-watch | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-competitor-watch | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-excel-report | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-excel-report | Unkey theme | skipped | - | already selected |
| marketplace-plugin-excel-report | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-excel-report | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-excel-report | Roll back | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-excel-report | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-excel-report | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-starter | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-starter | Unkey theme | skipped | - | already selected |
| marketplace-plugin-presentation-starter | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-starter | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-starter | Roll back | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-starter | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-starter | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-templates | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-plugin-presentation-templates | Unkey theme | skipped | - | already selected |
| marketplace-plugin-presentation-templates | Coforge theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-templates | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-templates | Roll back | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Purge data | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Uninstall | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Copy digest | instant | idle: waiting | page changed |
| marketplace-plugin-presentation-templates | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-plugin-presentation-templates | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-manage-excel-report | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-manage-excel-report | Unkey theme | skipped | - | already selected |
| marketplace-manage-excel-report | Coforge theme | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-manage-excel-report | Re-test | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-manage-excel-report | Roll back | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Purge data | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Uninstall | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Copy digest | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Edit Pipeline | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Set up a new instance | instant | idle: waiting | page changed |
| marketplace-manage-excel-report | Re-run validator | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-manage-excel-report | Report this plugin | instant | idle: waiting | label changed; page changed |
| marketplace-pack-none | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-pack-none | Unkey theme | skipped | - | already selected |
| marketplace-pack-none | Coforge theme | instant | idle: waiting | page changed |
| marketplace-pack-none | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-installed | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-installed | Unkey theme | skipped | - | already selected |
| marketplace-installed | Coforge theme | instant | idle: waiting | page changed |
| marketplace-installed | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-installed | Disable | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Share with peers | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-pending; indicator span.btn-busy-dot; page changed |
| marketplace-installed | Roll back | instant | idle: waiting | page changed |
| marketplace-installed | Purge data | instant | idle: waiting | page changed |
| marketplace-installed | Uninstall | instant | idle: waiting | page changed |
| marketplace-publishers | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-publishers | Unkey theme | skipped | - | already selected |
| marketplace-publishers | Coforge theme | instant | idle: waiting | page changed |
| marketplace-publishers | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-publisher-agent-desk | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-publisher-agent-desk | Unkey theme | skipped | - | already selected |
| marketplace-publisher-agent-desk | Coforge theme | instant | idle: waiting | page changed |
| marketplace-publisher-agent-desk | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-publisher-agent-desk | Report this publisher | instant | idle: waiting | label changed; page changed |
| marketplace-studio | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-studio | Unkey theme | skipped | - | already selected |
| marketplace-studio | Coforge theme | instant | idle: waiting | page changed |
| marketplace-studio | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-studio | Run validator | instant | idle: waiting | page changed |
| marketplace-studio | Install on this desk | skipped | - | already disabled |
| marketplace-studio | Publish for review | skipped | - | already disabled |
| marketplace-admin | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-admin | Unkey theme | skipped | - | already selected |
| marketplace-admin | Coforge theme | instant | idle: waiting | page changed |
| marketplace-admin | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-admin | Block plugin | skipped | - | already disabled |
| marketplace-trust | Expand navigation | instant | idle: waiting | label changed; page changed |
| marketplace-trust | Unkey theme | skipped | - | already selected |
| marketplace-trust | Coforge theme | instant | idle: waiting | page changed |
| marketplace-trust | Momentuum blue theme | instant | idle: waiting | page changed |
| marketplace-notfound | Collapse | instant | idle: waiting | label changed; page changed |
| marketplace-notfound | Unkey theme | skipped | - | already selected |
| marketplace-notfound | Coforge theme | instant | idle: waiting | page changed |
| marketplace-notfound | Momentuum blue theme | instant | idle: waiting | page changed |
| inbox | Expand navigation | instant | idle: waiting | label changed; page changed |
| inbox | Unkey theme | skipped | - | already selected |
| inbox | Coforge theme | instant | idle: waiting | page changed |
| inbox | Momentuum blue theme | instant | idle: waiting | page changed |
| inbox | Accept update | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Got it | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Accept | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Allow update | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Accept | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Remove them | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Dismiss | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Draft a reply | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| inbox | Save draft | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Snooze | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| inbox | Ask for more info | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| assistant | Collapse | instant | idle: waiting | label changed; page changed |
| assistant | Unkey theme | skipped | - | already selected |
| assistant | Coforge theme | instant | idle: waiting | page changed |
| assistant | Momentuum blue theme | instant | idle: waiting | page changed |
| assistant | Ask | native-validation | idle: waiting | the browser's own message on Ask the assistant; no page change in 1500 ms |
| agents | Expand navigation | instant | idle: waiting | label changed; page changed |
| agents | Unkey theme | skipped | - | already selected |
| agents | Coforge theme | instant | idle: waiting | page changed |
| agents | Momentuum blue theme | instant | idle: waiting | page changed |
| agents | Run Presentation | native-validation | idle: waiting | the browser's own message on e.g. the Q3 business review; page changed |
| agents | Run Worksheet brief | native-validation | idle: waiting | the browser's own message on e.g. the Q3 business review; no page change in 1500 ms |
| memory | Collapse | instant | idle: waiting | label changed; page changed |
| memory | Unkey theme | skipped | - | already selected |
| memory | Coforge theme | instant | idle: waiting | page changed |
| memory | Momentuum blue theme | instant | idle: waiting | page changed |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | button.ml-switch | skipped | - | already selected |
| memory | Ask me first | meets | lit: working | 1 request(s); disabled; aria-busy; indicator button; page changed |
| memory | Save automatically | skipped | - | already selected |
| memory | Save fact | instant | idle: waiting | page changed |
| memory | Facts 8 | skipped | - | already selected |
| memory | Entities 7 | instant | idle: waiting | page changed |
| memory | Excerpts 3 | instant | idle: waiting | page changed |
| memory | Observations 1 | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Avery Kim | instant | idle: waiting | page changed |
| memory | Q4 pipeline review | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Kestrel Foods | instant | idle: waiting | page changed |
| memory | Riley Chen | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Kestrel Foods | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Kestrel Foods | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Harborlight Freight | instant | idle: waiting | page changed |
| memory | Jordan Lee | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Dana Ortiz | instant | idle: waiting | page changed |
| memory | Harborlight Freight | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Harborlight Freight | instant | idle: waiting | page changed |
| memory | Edit | instant | idle: waiting | page changed |
| memory | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory | Forget everything | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-danger.btn-stack; indicator div; page changed |
| memory | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator details.ml-maint; indicator button.btn.btn-secondary.btn-stack; page changed |
| memory-graph | Expand navigation | instant | idle: waiting | label changed; page changed |
| memory-graph | Unkey theme | skipped | - | already selected |
| memory-graph | Coforge theme | instant | idle: waiting | page changed |
| memory-graph | Momentuum blue theme | instant | idle: waiting | page changed |
| memory-graph | Retained excerpt: Call with Dana Ortiz at Harborlight Freight: they want the renewal signe | instant | idle: waiting | page changed |
| memory-graph | Writer: Sample seed | instant | idle: waiting | page changed |
| memory-graph | Retained excerpt: Pipeline prep: the Kestrel Foods pilot slipped to January because their  | instant | idle: waiting | page changed |
| memory-graph | Retained excerpt: I sent the Q4 pipeline summary to Avery Kim before the review and flagge | instant | idle: waiting | page changed |
| memory-graph | World fact: Harborlight Freight wants the renewal signed before December 15. | instant | idle: waiting | page changed |
| memory-graph | World fact: Harborlight Freight asked for a three-year price lock on the renewal. | instant | idle: waiting | page changed |
| memory-graph | World fact: Jordan Lee owns the Harborlight Freight renewal. | instant | idle: waiting | page changed |
| memory-graph | World fact: The Kestrel Foods pilot slipped to January. | instant | idle: waiting | page changed |
| memory-graph | World fact: Kestrel Foods' IT security review is still open. | instant | idle: waiting | page changed |
| memory-graph | World fact: Riley Chen is chasing the Kestrel Foods security review. | instant | idle: waiting | page changed |
| memory-graph | Experience: I sent the Q4 pipeline summary to Avery Kim and flagged two at-risk deals. | instant | idle: waiting | page changed |
| memory-graph | World fact: The sample quarter closes on December 31. | instant | idle: waiting | page changed |
| memory-graph | Observation · 0.80 confidence: Both at-risk Q4 deals are waiting on the customer: a signin | instant | idle: waiting | page changed |
| memory-graph | Entity · org: Harborlight Freight | instant | idle: waiting | page changed |
| memory-graph | Entity · person: Dana Ortiz | instant | idle: waiting | page changed |
| memory-graph | Entity · person: Jordan Lee | instant | idle: waiting | page changed |
| memory-graph | Entity · org: Kestrel Foods | instant | idle: waiting | page changed |
| memory-graph | Entity · person: Riley Chen | instant | idle: waiting | page changed |
| memory-graph | Entity · concept: Q4 pipeline review | instant | idle: waiting | page changed |
| memory-graph | Entity · person: Avery Kim | instant | idle: waiting | page changed |
| memory-sweep | Collapse | instant | idle: waiting | label changed; page changed |
| memory-sweep | Unkey theme | skipped | - | already selected |
| memory-sweep | Coforge theme | instant | idle: waiting | page changed |
| memory-sweep | Momentuum blue theme | instant | idle: waiting | page changed |
| memory-sweep | Save fact | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Save | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Reflect | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| memory-sweep | Merge entities | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| memory-sweep | Forget everything | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-danger.btn-stack; indicator div; page changed |
| memory-sweep | Check | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-sweep | Prepare the rest | instant | lit: working | disabled; aria-busy; label changed; indicator details.ml-maint; indicator button.btn.btn-secondary.btn-stack; page changed |
| memory-encrypt | Expand navigation | instant | idle: waiting | label changed; page changed |
| memory-encrypt | Unkey theme | skipped | - | already selected |
| memory-encrypt | Coforge theme | instant | idle: waiting | page changed |
| memory-encrypt | Momentuum blue theme | instant | idle: waiting | page changed |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | button.ml-switch | skipped | - | already selected |
| memory-encrypt | Ask me first | meets | lit: working | 1 request(s); disabled; aria-busy; indicator button; page changed |
| memory-encrypt | Save automatically | skipped | - | already selected |
| memory-encrypt | Save fact | instant | idle: waiting | page changed |
| memory-encrypt | Facts 8 | skipped | - | already selected |
| memory-encrypt | Entities 7 | instant | idle: waiting | page changed |
| memory-encrypt | Excerpts 3 | instant | idle: waiting | page changed |
| memory-encrypt | Observations 1 | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Avery Kim | instant | idle: waiting | page changed |
| memory-encrypt | Q4 pipeline review | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Kestrel Foods | instant | idle: waiting | page changed |
| memory-encrypt | Riley Chen | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Kestrel Foods | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Kestrel Foods | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Harborlight Freight | instant | idle: waiting | page changed |
| memory-encrypt | Jordan Lee | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Dana Ortiz | instant | idle: waiting | page changed |
| memory-encrypt | Harborlight Freight | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Harborlight Freight | instant | idle: waiting | page changed |
| memory-encrypt | Edit | instant | idle: waiting | page changed |
| memory-encrypt | Forget… | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.ml-btn.ml-btn-remove.mem-pending; indicator span.mem-busy-dot; page changed |
| memory-encrypt | Forget everything | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-danger.btn-stack; indicator div; page changed |
| memory-encrypt | Check | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator div; page changed |
| memory-encrypt | Prepare the rest | instant | lit: working | disabled; aria-busy; label changed; indicator details.ml-maint; indicator button.btn.btn-secondary.btn-stack; page changed |
| memory-encrypt | Encrypt memory | instant | lit: working | disabled; aria-busy; label changed; indicator details.ml-maint; indicator button.btn.btn-primary.btn-stack; page changed |
| mail | Collapse | instant | idle: waiting | label changed; page changed |
| mail | Unkey theme | skipped | - | already selected |
| mail | Coforge theme | instant | idle: waiting | page changed |
| mail | Momentuum blue theme | instant | idle: waiting | page changed |
| capabilities | Expand navigation | instant | idle: waiting | label changed; page changed |
| capabilities | Unkey theme | skipped | - | already selected |
| capabilities | Coforge theme | instant | idle: waiting | page changed |
| capabilities | Momentuum blue theme | instant | idle: waiting | page changed |
| capabilities | Re-test gate 1 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 2 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 3 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 4 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 5 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| capabilities | Re-test gate 6 | instant | lit: working | disabled; aria-busy; label changed; indicator article.widget; indicator button.btn.btn-secondary.btn-stack; page changed |
| peers | Collapse | instant | idle: waiting | label changed; page changed |
| peers | Unkey theme | skipped | - | already selected |
| peers | Coforge theme | instant | idle: waiting | page changed |
| peers | Momentuum blue theme | instant | idle: waiting | page changed |
| peers | Generate a fresh code | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| peers | Pair | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings | Unkey theme | skipped | - | already selected |
| settings | Coforge theme | instant | idle: waiting | page changed |
| settings | Momentuum blue theme | instant | idle: waiting | page changed |
| settings | Save | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | Collapse | instant | idle: waiting | label changed; page changed |
| settings#ai | Unkey theme | skipped | - | already selected |
| settings#ai | Coforge theme | instant | idle: waiting | page changed |
| settings#ai | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#ai | Save | instant | lit: working | disabled; aria-busy; label changed; indicator div; indicator button.btn.btn-primary.btn-stack; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#ai | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings#tools | Unkey theme | skipped | - | already selected |
| settings#tools | Coforge theme | instant | idle: waiting | page changed |
| settings#tools | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#tools | Change | native-dialog | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.needs-script; indicator span.btn-label.btn-label-busy; file-picker request  |
| settings#tools | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | button.btn.btn-secondary.btn-stack | instant | lit: working | disabled; aria-busy; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#tools | Fetch now | instant | lit: working | disabled; aria-busy; label changed; indicator section.card.settings-card; indicator button.btn.btn-secondary.btn-stack; page changed |
| settings#memory | Collapse | instant | idle: waiting | label changed; page changed |
| settings#memory | Unkey theme | skipped | - | already selected |
| settings#memory | Coforge theme | instant | idle: waiting | page changed |
| settings#memory | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#memory | Forget everything | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#preferences | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings#preferences | Unkey theme | skipped | - | already selected |
| settings#preferences | Coforge theme | instant | idle: waiting | page changed |
| settings#preferences | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#preferences | Save preferences | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#preferences | Unkey Dark, yellow-green | skipped | - | already selected |
| settings#preferences | Coforge Navy, coral | instant | idle: waiting | page changed |
| settings#preferences | Momentuum blue Light, brand blue | instant | idle: waiting | page changed |
| settings#advanced | Collapse | instant | idle: waiting | label changed; page changed |
| settings#advanced | Unkey theme | skipped | - | already selected |
| settings#advanced | Coforge theme | instant | idle: waiting | page changed |
| settings#advanced | Momentuum blue theme | instant | idle: waiting | page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 3 (normal) | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 6 | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 30 days | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | 7 or higher | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Run now | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save folder | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Off | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Check now | instant | lit: working | disabled; aria-busy; label changed; indicator section.card.settings-card; indicator button.btn.btn-secondary.btn-stack; page changed |
| settings#advanced | Save timeout | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save path | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | Save addresses | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings#advanced | On | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings-activity | Expand navigation | instant | idle: waiting | label changed; page changed |
| settings-activity | Unkey theme | skipped | - | already selected |
| settings-activity | Coforge theme | instant | idle: waiting | page changed |
| settings-activity | Momentuum blue theme | instant | idle: waiting | page changed |
| settings-activity | Undo | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| settings-activity | Undo | instant | lit: working | disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| walkthrough-calendar | Collapse | instant | idle: waiting | label changed; page changed |
| walkthrough-calendar | Unkey theme | skipped | - | already selected |
| walkthrough-calendar | Coforge theme | instant | idle: waiting | page changed |
| walkthrough-calendar | Momentuum blue theme | instant | idle: waiting | page changed |
| walkthrough-calendar | Pick a file | native-dialog | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; file-picker request hel |
| walkthrough-calendar | Back to automatic discovery | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| walkthrough-calendar | Use this path | instant | idle: waiting | page changed |
| walkthrough-calendar | Upload this file | instant | idle: waiting | page changed |
| walkthrough-calendar | Check for calendar data now | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator span.btn-label.btn-label-busy; page changed |
| what-this-touches | Expand navigation | instant | idle: waiting | label changed; page changed |
| what-this-touches | Unkey theme | skipped | - | already selected |
| what-this-touches | Coforge theme | instant | idle: waiting | page changed |
| what-this-touches | Momentuum blue theme | instant | idle: waiting | page changed |
| wizard | Ask | instant | absent | disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-stack; indicator div; page changed |
| error-page | (page) | skipped | - | page has no controls by design |
| overlay-widget-menu | Collapse | instant | idle: waiting | label changed; page changed |
| overlay-widget-menu | Unkey theme | skipped | - | already selected |
| overlay-widget-menu | Coforge theme | instant | idle: waiting | page changed |
| overlay-widget-menu | Momentuum blue theme | instant | idle: waiting | page changed |
| overlay-widget-menu | Customize | instant | idle: waiting | label changed; page changed |
| overlay-widget-menu | Research | skipped | - | already disabled |
| overlay-widget-menu | Not now | instant | idle: waiting | page changed |
| overlay-widget-menu | Open | skipped | - | already selected |
| overlay-widget-menu | Hide sample data | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.text-btn; indicator span.btn-busy-dot; page changed |
| overlay-widget-menu | Retest | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-start; indicator span.btn-busy-dot; page changed |
| overlay-widget-menu | Not now | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; page changed |
| overlay-widget-menu | Edit | instant | idle: idle | page changed |
| overlay-widget-menu | Explain this range | meets | lit: thinking | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; page changed |
| overlay-widget-menu | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | instant | idle: waiting | page changed |
| overlay-widget-menu | Save | native-validation | idle: waiting | the browser's own message on manual-audit-overflow; no page change in 1500 ms |
| overlay-tracker-setup | Expand navigation | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Unkey theme | skipped | - | already selected |
| overlay-tracker-setup | Coforge theme | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Momentuum blue theme | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Customize | skipped | - | covered by div.setup-sheet "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Research | skipped | - | already disabled |
| overlay-tracker-setup | Not now | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Open | skipped | - | already selected |
| overlay-tracker-setup | Hide sample data | skipped | - | covered by div.setup-open-copy "Open the workbook. Nothing is read until you confirm. Reads A copy of the file, " |
| overlay-tracker-setup | Retest | skipped | - | covered by button.btn.btn-secondary "Type a path or upload instead" |
| overlay-tracker-setup | Not now | skipped | - | covered by div.setup-sheet "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Edit | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Explain this range | skipped | - | covered by div.setup-open-copy "Open the workbook. Nothing is read until you confirm. Reads A copy of the file, " |
| overlay-tracker-setup | Close | instant | idle: waiting | label changed; page changed |
| overlay-tracker-setup | Open a workbook | native-dialog | idle: idle | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-primary.btn-pending; indicator span.btn-busy-dot; file-picker request held; page chan |
| overlay-tracker-setup | Type a path or upload instead | instant | idle: idle | page changed |
| overlay-tracker-setup | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | skipped | - | covered by div.setup-sheet "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-tracker-setup | Save | skipped | - | covered by div.setup-scrim "Set up this tracker Close 1 Open 2 Choose what to track 3 Confirm Open the workb" |
| overlay-customize | Expand navigation | instant | idle: waiting | label changed; page changed |
| overlay-customize | Unkey theme | skipped | - | already selected |
| overlay-customize | Coforge theme | instant | idle: waiting | page changed |
| overlay-customize | Momentuum blue theme | instant | idle: waiting | page changed |
| overlay-customize | Done customizing | instant | idle: waiting | page changed |
| overlay-customize | Research | skipped | - | already disabled |
| overlay-customize | Drag to reorder Sales, last 24 hours | skipped | - | drag handle |
| overlay-customize | Move up | skipped | - | already disabled |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Sales, last 24 hours | instant | idle: waiting | page changed |
| overlay-customize | Re-test now | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-start; indicator span.btn-busy-dot; page changed |
| overlay-customize | Drag to reorder Today's key commitment | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Today's key commitment | instant | idle: waiting | page changed |
| overlay-customize | Re-test now | meets | lit: reading | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-start; indicator span.btn-busy-dot; page changed |
| overlay-customize | Drag to reorder Research | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Research | instant | idle: waiting | page changed |
| overlay-customize | Drag to reorder Regional Pipeline Operations Console with Quarterly Forecast and Review | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Widget options, Regional Pipeline Operations Console with Quarterly Forecast and Review | instant | idle: waiting | page changed |
| overlay-customize | Save | native-validation | idle: waiting | the browser's own message on manual-audit-overflow; no page change in 1500 ms |
| overlay-customize | Drag to reorder Pipeline | skipped | - | drag handle |
| overlay-customize | Move up | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Move down | skipped | - | already disabled |
| overlay-customize | Rename | instant | idle: waiting | label changed; page changed |
| overlay-customize | Hide | meets | lit: working | 1 request(s); disabled; aria-busy; label changed; indicator button.cust-btn; indicator span.btn-busy-dot; page changed |
| overlay-customize | Edit | instant | idle: idle | page changed |
| overlay-customize | Explain this range | meets | lit: thinking | 1 request(s); disabled; aria-busy; label changed; indicator button.btn.btn-secondary.btn-sm; indicator span.btn-busy-dot; page changed |
| overlay-instance-setup | Collapse | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Unkey theme | skipped | - | already selected |
| overlay-instance-setup | Coforge theme | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Momentuum blue theme | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Disable | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Re-test | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Roll back | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Purge data | skipped | - | covered by div.setup-open-copy "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Uninstall | skipped | - | covered by section.setup-open "Name the instance of Workbook tracker. Each instance keeps its own file, columns" |
| overlay-instance-setup | Copy digest | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Edit Pipeline | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Set up a new instance | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Re-run validator | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Report this plugin | skipped | - | covered by div.setup-scrim "Set up an instance Close 1 Name the instance 2 Open the workbook 3 Choose what t" |
| overlay-instance-setup | Close | instant | idle: waiting | label changed; page changed |
| overlay-instance-setup | Create instance | skipped | - | already disabled |
| overlay-purge | Collapse | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Unkey theme | skipped | - | already selected |
| overlay-purge | Coforge theme | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Momentuum blue theme | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Roll back | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Purge data | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Uninstall | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Uninstall | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Purge data | skipped | - | covered by div.mkt-sheet-body "This deletes 226 B of plugin data and its install record. There is no undo. Type" |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Roll back | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Purge data | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Uninstall | skipped | - | covered by p "This deletes 226 B of plugin data and its install record. There is no undo." |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by span "Type delete-data:audit-overflow to confirm" |
| overlay-purge | Roll back | skipped | - | covered by code "delete-data:audit-overflow" |
| overlay-purge | Purge data | skipped | - | covered by span "Type delete-data:audit-overflow to confirm" |
| overlay-purge | Uninstall | skipped | - | covered by span "Type delete-data:audit-overflow to confirm" |
| overlay-purge | Disable | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Share with peers | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Roll back | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Purge data | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Uninstall | skipped | - | covered by div.mkt-scrim "Destructive action Purge data for Regional Pipeline Operations Console with Quar" |
| overlay-purge | Cancel | instant | idle: waiting | label changed; page changed |
| overlay-purge | Purge data | skipped | - | already disabled |
| overlay-describe | Collapse | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Unkey theme | skipped | - | already selected |
| overlay-describe | Coforge theme | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Momentuum blue theme | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Describe a plugin in plain English | skipped | - | covered by div.mkt-fill-actions "Fill it in for me" |
| overlay-describe | Close | instant | idle: waiting | label changed; page changed |
| overlay-describe | Fill it in for me | skipped | - | already disabled |
| overlay-describe | Search | skipped | - | already disabled |
| overlay-describe | All | skipped | - | already selected |
| overlay-describe | Finance | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Time | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Communication | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Research | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Operations | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Command | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |
| overlay-describe | Reference | skipped | - | covered by div.setup-scrim "Reading your description Close Describe the plugin you want Fill it in for me" |

### Box changes while busy

Controls that changed box while showing a busy state: 3

| control | route | width delta | height delta |
| --- | --- | ---: | ---: |
| Collapse | dashboard | -120.0 | -7.0 |
| Collapse | dashboard | -120.0 | -7.0 |
| Collapse | dashboard | -120.0 | -7.0 |

Information: width changes explained by a changed label: 262

| control | route | label before | label busy | width delta |
| --- | --- | --- | --- | ---: |
| Report this plugin | marketplace-plugin-competitor-watch | Report this plugin | Cancel | -983.3 |
| Report this plugin | marketplace-plugin-presentation-starter | Report this plugin | Cancel | -983.3 |
| Report this plugin | marketplace-manage-excel-report | Report this plugin | Cancel | -983.3 |
| Report this publisher | marketplace-publisher-agent-desk | Report this publisher | Cancel | -983.3 |
| Report this publisher | marketplace-publisher-agent-desk | Report this publisher | Cancel | -983.3 |
| Report this publisher | marketplace-publisher-agent-desk | Report this publisher | Cancel | -983.3 |
| Report this plugin | marketplace-plugin-presentation-starter | Report this plugin | Disable | -979.9 |
| Report this plugin | marketplace-manage-excel-report | Report this plugin | Disable | -979.9 |
| Report this plugin | marketplace-plugin-presentation-starter | Report this plugin | Disable | -979.9 |
| Report this plugin | marketplace-manage-excel-report | Report this plugin | Disable | -979.9 |
| Report this plugin | marketplace-plugin-competitor-watch | Report this plugin | Purge data | -957.2 |
| Report this plugin | marketplace-plugin-competitor-watch | Report this plugin | Purge data | -957.2 |
| Report this plugin | marketplace-plugin-excel-report | Report this plugin | Cancel | -851.3 |
| Report this plugin | marketplace-plugin-presentation-templates | Report this plugin | Cancel | -851.3 |
| Report this plugin | marketplace-plugin-excel-report | Report this plugin | Disable | -847.9 |
| Report this plugin | marketplace-plugin-presentation-templates | Report this plugin | Disable | -847.9 |
| Report this plugin | marketplace-plugin-excel-report | Report this plugin | Disable | -847.9 |
| Report this plugin | marketplace-plugin-presentation-templates | Report this plugin | Disable | -847.9 |
| Close | overlay-describe | Close | Describe a plugin in plain English | +182.3 |
| Collapse | dashboard | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-search | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-category-research | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-category-reference | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-category-communication | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-plugin-competitor-watch | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-plugin-excel-report | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-plugin-presentation-starter | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-plugin-presentation-templates | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-manage-excel-report | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-pack-none | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-installed | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-publishers | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-publisher-agent-desk | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-studio | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-admin | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-trust | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-notfound | Collapse | Expand navigation | -120.0 |
| Expand navigation | inbox | Expand navigation | Collapse | +120.0 |
| Collapse | assistant | Collapse | Expand navigation | -120.0 |
| Expand navigation | agents | Expand navigation | Collapse | +120.0 |
| Collapse | memory | Collapse | Expand navigation | -120.0 |
| Expand navigation | memory-graph | Expand navigation | Collapse | +120.0 |
| Collapse | memory-sweep | Collapse | Expand navigation | -120.0 |
| Expand navigation | memory-encrypt | Expand navigation | Collapse | +120.0 |
| Collapse | mail | Collapse | Expand navigation | -120.0 |
| Expand navigation | capabilities | Expand navigation | Collapse | +120.0 |
| Collapse | peers | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings | Expand navigation | Collapse | +120.0 |
| Collapse | settings#ai | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings#tools | Expand navigation | Collapse | +120.0 |
| Collapse | settings#memory | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings#preferences | Expand navigation | Collapse | +120.0 |
| Collapse | settings#advanced | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings-activity | Expand navigation | Collapse | +120.0 |
| Collapse | walkthrough-calendar | Collapse | Expand navigation | -120.0 |
| Expand navigation | what-this-touches | Expand navigation | Collapse | +120.0 |
| Collapse | overlay-customize | Collapse | Expand navigation | -120.0 |
| Collapse | dashboard | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-search | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-category-research | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-category-reference | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-category-communication | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-plugin-competitor-watch | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-plugin-excel-report | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-plugin-presentation-starter | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-plugin-presentation-templates | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-manage-excel-report | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-pack-none | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-installed | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-publishers | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-publisher-agent-desk | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-studio | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-admin | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-trust | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-notfound | Collapse | Expand navigation | -120.0 |
| Expand navigation | inbox | Expand navigation | Collapse | +120.0 |
| Collapse | assistant | Collapse | Expand navigation | -120.0 |
| Expand navigation | agents | Expand navigation | Collapse | +120.0 |
| Collapse | memory | Collapse | Expand navigation | -120.0 |
| Expand navigation | memory-graph | Expand navigation | Collapse | +120.0 |
| Collapse | memory-sweep | Collapse | Expand navigation | -120.0 |
| Expand navigation | memory-encrypt | Expand navigation | Collapse | +120.0 |
| Collapse | mail | Collapse | Expand navigation | -120.0 |
| Expand navigation | capabilities | Expand navigation | Collapse | +120.0 |
| Collapse | peers | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings | Expand navigation | Collapse | +120.0 |
| Collapse | settings#ai | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings#tools | Expand navigation | Collapse | +120.0 |
| Collapse | settings#memory | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings#preferences | Expand navigation | Collapse | +120.0 |
| Collapse | settings#advanced | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings-activity | Expand navigation | Collapse | +120.0 |
| Collapse | walkthrough-calendar | Collapse | Expand navigation | -120.0 |
| Expand navigation | what-this-touches | Expand navigation | Collapse | +120.0 |
| Collapse | overlay-widget-menu | Collapse | Expand navigation | -120.0 |
| Expand navigation | overlay-customize | Expand navigation | Collapse | +120.0 |
| Collapse | dashboard | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-search | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-category-research | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-category-reference | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-category-communication | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-plugin-competitor-watch | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-plugin-excel-report | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-plugin-presentation-starter | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-plugin-presentation-templates | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-manage-excel-report | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-pack-none | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-installed | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-publishers | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-publisher-agent-desk | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-studio | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-admin | Collapse | Expand navigation | -120.0 |
| Expand navigation | marketplace-trust | Expand navigation | Collapse | +120.0 |
| Collapse | marketplace-notfound | Collapse | Expand navigation | -120.0 |
| Expand navigation | inbox | Expand navigation | Collapse | +120.0 |
| Collapse | assistant | Collapse | Expand navigation | -120.0 |
| Expand navigation | agents | Expand navigation | Collapse | +120.0 |
| Collapse | memory | Collapse | Expand navigation | -120.0 |
| Expand navigation | memory-graph | Expand navigation | Collapse | +120.0 |
| Collapse | memory-sweep | Collapse | Expand navigation | -120.0 |
| Expand navigation | memory-encrypt | Expand navigation | Collapse | +120.0 |
| Collapse | mail | Collapse | Expand navigation | -120.0 |
| Expand navigation | capabilities | Expand navigation | Collapse | +120.0 |
| Collapse | peers | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings | Expand navigation | Collapse | +120.0 |
| Collapse | settings#ai | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings#tools | Expand navigation | Collapse | +120.0 |
| Collapse | settings#memory | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings#preferences | Expand navigation | Collapse | +120.0 |
| Collapse | settings#advanced | Collapse | Expand navigation | -120.0 |
| Expand navigation | settings-activity | Expand navigation | Collapse | +120.0 |
| Collapse | walkthrough-calendar | Collapse | Expand navigation | -120.0 |
| Expand navigation | what-this-touches | Expand navigation | Collapse | +120.0 |
| Collapse | overlay-widget-menu | Collapse | Expand navigation | -120.0 |
| Expand navigation | overlay-customize | Expand navigation | Collapse | +120.0 |
| Open a workbook | settings#tools | Open a workbook | Working... | +92.2 |
| Open a workbook | settings#tools | Open a workbook | Working... | +92.2 |
| Change | settings#tools | Change | Working... | +92.2 |
| Customize | dashboard | Customize | Done customizing | +49.0 |
| Customize | dashboard | Customize | Done customizing | +49.0 |
| Customize | overlay-widget-menu | Customize | Done customizing | +49.0 |
| Customize | dashboard | Customize | Done customizing | +49.0 |
| Customize | overlay-widget-menu | Customize | Done customizing | +49.0 |
| Got it | inbox | Got it | Working... | +46.9 |
| Accept | inbox | Accept | Working... | +39.2 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Dismiss | inbox | Dismiss | Working... | +34.6 |
| Close | overlay-tracker-setup | Close | Customize | +33.5 |
| Close | overlay-tracker-setup | Close | Customize | +33.5 |
| Retest | dashboard | Retest | Retesting... | +30.2 |
| Retest | overlay-widget-menu | Retest | Retesting... | +30.2 |
| Re-test | marketplace-plugin-excel-report | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-plugin-presentation-starter | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-plugin-presentation-templates | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-manage-excel-report | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-plugin-excel-report | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-plugin-presentation-starter | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-plugin-presentation-templates | Re-test | Re-testing… | +29.9 |
| Re-test | marketplace-manage-excel-report | Re-test | Re-testing… | +29.9 |
| Open | dashboard | Open | Opening... | +28.0 |
| Open | dashboard | Open | Opening... | +28.0 |
| Open | overlay-widget-menu | Open | Opening... | +28.0 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Move down | overlay-customize | Move down | Moving down... | +27.8 |
| Move up | overlay-customize | Move up | Moving up... | +27.8 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Hide | overlay-customize | Hide | Hiding... | +27.5 |
| Not now | dashboard | Not now | Dismissing... | +24.9 |
| Not now | overlay-widget-menu | Not now | Dismissing... | +24.9 |
| Disable | marketplace-plugin-excel-report | Disable | Disabling… | +21.7 |
| Disable | marketplace-plugin-presentation-starter | Disable | Disabling… | +21.7 |
| Disable | marketplace-plugin-presentation-templates | Disable | Disabling… | +21.7 |
| Disable | marketplace-manage-excel-report | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-plugin-excel-report | Disable | Disabling… | +21.7 |
| Disable | marketplace-plugin-presentation-starter | Disable | Disabling… | +21.7 |
| Disable | marketplace-plugin-presentation-templates | Disable | Disabling… | +21.7 |
| Disable | marketplace-manage-excel-report | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Disable | marketplace-installed | Disable | Disabling… | +21.7 |
| Pick a file | walkthrough-calendar | Pick a file | Working... | +20.9 |
| Pick a file | walkthrough-calendar | Pick a file | Working... | +20.9 |
| Pick a file | walkthrough-calendar | Pick a file | Working... | +20.9 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Forget… | memory-encrypt | Forget… | Checking... | +17.8 |
| Try it with sample data | dashboard | Try it with sample data | Turning on... | +14.0 |
| Try it with sample data | dashboard | Try it with sample data | Turning on... | +14.0 |
| Try it with sample data | overlay-widget-menu | Try it with sample data | Turning on... | +14.0 |
| Hide sample data | dashboard | Hide sample data | Hiding... | +14.0 |
| Hide sample data | overlay-widget-menu | Hide sample data | Hiding... | +14.0 |
| Close | overlay-instance-setup | Close | Disable | +11.8 |
| Close | overlay-instance-setup | Close | Disable | +11.8 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Rename | overlay-customize | Rename | Cancel | -6.9 |
| Cancel | overlay-purge | Cancel | Disable | +3.4 |
| Cancel | overlay-purge | Cancel | Disable | +3.4 |


## Runtime findings

- console error: 2

- fresh 1280 marketplace-admin: Failed to load resource: the server responded with a status of 403 (Forbidden)

