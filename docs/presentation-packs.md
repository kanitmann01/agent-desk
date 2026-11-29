# Presentation templates and installing your own

The repository ships the pack format and four templates. The
`presentation-starter` plugin carries the neutral starter in dark and
light. The `presentation-templates` plugin carries Executive review,
Working session and Minimal, each in dark and light with fourteen slide
roles. All three new templates carry no logo and no company name, and
every recipe works with every template.

A pack you build from your own shells stays on your machine, under
`~/.agent-desk/templates/` (or the directory in `AGENTDESK_TEMPLATES`).
Do not commit that pack, and do not copy it into `registry/plugins/`.

Point the command at the two variant files in your Downloads folder.
They are two variants of one template:

```
python tools/pack_builder.py --id my-template \
    --dark ~/Downloads/dark.pptx \
    --light ~/Downloads/light.pptx
```

The command drops sample slides (and their notes, relationships and
parts), clears author and company metadata, removes SharePoint custom
XML, revision history, thumbnails, comment authors and leftover media,
and replaces a role-labelled typeface or a hard-coded calendar date
when it finds one. The picker on `/agents` then lists the pack next to
the starter and the three shipped templates. Dark and light are one
template. The three starter recipes are a generic briefing, a QBR, and a
competitor brief; the shipped templates add their own dark and light
recipes for the same roles.
