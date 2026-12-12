---
name: Rally Analytics
description: A calm match-review desk for badminton recordings and their source evidence.
colors:
  canvas: "#f5f7f7"
  frame: "#ffffff"
  surface: "#ffffff"
  surface-raised: "#f3f6f5"
  edge: "#dfe6e3"
  edge-strong: "#bccbc6"
  ink: "#13231f"
  muted: "#50615d"
  faint: "#5b6d67"
  primary: "#006649"
  primary-hover: "#004f38"
  primary-soft: "#def4e9"
  on-primary: "#ffffff"
  field: "#ffffff"
  field-ink: "#13231f"
  field-placeholder: "#5b6d67"
  field-disabled: "#edf2ee"
  video-well: "#090e0d"
  you: "#216b50"
  partner: "#89652e"
  other: "#596c61"
  evidence: "#286448"
  strength: "#246343"
  opportunity: "#855b17"
  uncertain: "#5d7065"
  corrected: "#395e82"
  error: "#a82e35"
  live: "#276747"
  chart: "#118363"
  shuttle: "#ffffff"
  court-floor: "#e6eee7"
  court-line: "#38654c"
  player-1: "#2875b8"
  player-2: "#aa5624"
  dark-canvas: "#0e1313"
  dark-frame: "#0e1313"
  dark-surface: "#171f1e"
  dark-surface-raised: "#222d2a"
  dark-edge: "#303e3b"
  dark-edge-strong: "#526762"
  dark-ink: "#edf3ee"
  dark-muted: "#b7c9bc"
  dark-faint: "#9ab2a2"
  dark-primary: "#baf487"
  dark-primary-hover: "#e1efc5"
  dark-primary-soft: "#253e32"
  dark-on-primary: "#173323"
  dark-field: "#1b2c22"
  dark-field-ink: "#edf3ee"
  dark-field-placeholder: "#a6bbad"
  dark-field-disabled: "#203127"
  dark-you: "#b8db9f"
  dark-partner: "#dfc08b"
  dark-other: "#adbbaf"
  dark-evidence: "#bddba7"
  dark-strength: "#abd39c"
  dark-opportunity: "#e0bf86"
  dark-uncertain: "#adbdaf"
  dark-corrected: "#a1bfdc"
  dark-error: "#f49b9c"
  dark-live: "#b8db9f"
  dark-chart: "#70d9ae"
  dark-court-floor: "#1a3627"
  dark-court-line: "#b2cfb9"
  dark-player-1: "#77b8ef"
  dark-player-2: "#e9af79"
typography:
  page-title:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "29px"
    fontWeight: 660
    lineHeight: 1.25
    letterSpacing: "-0.025em"
  match-title:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 650
    lineHeight: 1.25
    letterSpacing: "-0.025em"
  section-title:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.015em"
  body:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  control:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 550
    lineHeight: 1.25
  label:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 550
  metadata:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.55
  figure:
    fontFamily: "\"Archivo Variable\", \"Archivo\", ui-sans-serif, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.025em"
rounded:
  status: "6px"
  control: "8px"
  card: "12px"
  search: "14px"
  chip: "999px"
spacing:
  4: "4px"
  8: "8px"
  12: "12px"
  16: "16px"
  20: "20px"
  24: "24px"
  32: "32px"
  48: "48px"
  64: "64px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "9px 14px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.on-primary}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "9px 14px"
    height: "40px"
  button-secondary-hover:
    backgroundColor: "{colors.surface-raised}"
    textColor: "{colors.ink}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "9px 14px"
    height: "40px"
  button-danger:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.error}"
    typography: "{typography.control}"
    rounded: "{rounded.control}"
    padding: "9px 14px"
    height: "40px"
  input:
    backgroundColor: "{colors.field}"
    textColor: "{colors.field-ink}"
    rounded: "{rounded.control}"
    padding: "10px 12px"
    height: "42px"
  navigation-active:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.primary}"
    rounded: "{rounded.control}"
    padding: "9px 12px"
    height: "42px"
  recording-search:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.search}"
    width: "min(520px, 92vw)"
  status:
    backgroundColor: "{colors.surface-raised}"
    textColor: "{colors.muted}"
    rounded: "{rounded.status}"
    padding: "3px 8px"
  status-analysed:
    backgroundColor: "{colors.primary-soft}"
    textColor: "{colors.primary}"
    rounded: "{rounded.status}"
    padding: "3px 8px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "24px"
  video-mode-selected:
    backgroundColor: "{colors.dark-primary-soft}"
    textColor: "{colors.dark-ink}"
    rounded: "{rounded.control}"
    padding: "8px 12px"
    height: "40px"
---
# Design System: Rally Analytics

## Overview

**Creative North Star: "The Match-Review Desk"**

Rally connects match history to the recording behind each result. The dashboard pairs a chart of recent activity with the latest analysis. Match review keeps the video, timeline and relevant events together so a player can follow a value back to the footage.

White navigation and bordered cards sit on a cool grey canvas. The player stays dark in both appearances. Archivo keeps titles, controls and tabular figures legible. The approved Rally logo family supplies the identity.

This reference covers the production analytics application in `apps/web`. The independent `client-website` and historical `apps/web/src/prototype` retain their own visual authority. The values come from `apps/web/src/styles/tokens.css` and the production component styles. The frontmatter lists light roles first, followed by explicit `dark-` counterparts.

**Key Characteristics:**

- Cool grey canvas, white navigation and cards, and a consistently dark player.
- Archivo typography with compact labels and tabular figures.
- Flat bordered groups, restrained green selection and explicit evidence states.
- Interactive charts and an event index that lead back to one mounted video.

## Colors

Forest green marks actions, mint highlights selections and teal encodes measured values.

### Primary

- **Forest Action** (`primary`, `primary-hover`, `on-primary`) identifies actions, active navigation and the selected bar. Dark mode uses lime.
- **Mint Selection** (`primary-soft`) highlights selected controls, the current exchange and completed processing.

### Secondary

- **Chart Teal** (`chart`) sets the base for activity and rally bars, shot-count strips and frame progress.
- **Evidence and Strength Greens** (`evidence`, `strength`, `live`): supported observations, strength and current activity.
- **Player Greens and Warm Partner** (`you`, `partner`, `other`): review perspective and comparison.
- **Warm Opportunity**, **Quiet Uncertainty**, **Correction Blue**, **Error Red** (`opportunity`, `uncertain`, `corrected`, `error`): semantic evidence and feedback roles. They are not general decorative accents.
- **Player Blue and Orange** (`player-1`, `player-2`): player identity in overlays and comparisons. Court floor, court line and shuttle tokens support the recording overlays.

### Neutral

- **Cool Grey Canvas** (`canvas`) fills the workspace. **White Frame** (`frame`) separates the sidebar and header.
- **Working White** and **Raised Grey** (`surface`, `surface-raised`) distinguish content, groups and hover feedback.
- **Forest Ink**, **Muted Ink**, **Faint Ink** (`ink`, `muted`, `faint`): primary content, secondary explanation and metadata.
- **Soft Edge** and **Control Edge** (`edge`, `edge-strong`): group boundaries and readable field/control outlines.
- **Field Roles** (`field`, `field-ink`, `field-placeholder`, `field-disabled`): filled, empty, autofill and disabled controls.
- **Video Well** (`video-well`) keeps a near-black background behind the picture in both appearances.

**The Field and Stage Rule.** Fields use field background, ink, placeholder and disabled roles. The player uses dark controls and a fixed video well. Its event index follows the application theme.

**The Evidence State Rule.** Pair color with a label, line treatment or source context. Keep missing counts distinct from measured zero and retain the status of each exchange.

## Typography

**Display and Body Font:** Archivo Variable, with Archivo and the system sans-serif fallback stack. Width is normally 100. Shared numeric utilities use tabular numerals; the condensed numeric utility uses width 75 and weight 700, while condensed text uses width 85.

**Character:** compact and practical, with modest size changes and selective weight. There is no separate promotional display face.

- **Catalogue headings** use `page-title`, reducing to 24px at 600px and below. **Match headings** use `match-title`, reducing to 22px at 640px and below.
- **Section title:** `section-title`; supports grouped controls and analysis sections.
- **Body:** `body`; supporting copy often uses 14px, with long explanations limited to roughly 70–72 characters.
- **Controls and labels:** `control` and `label`; compact supporting navigation also uses 13px.
- **Metadata:** `metadata`; timestamps, hints, basis notes and secondary units.
- **Figures** use tabular numerals. Match card values use 20px and general phone summaries use 24px. Activity totals use 30px, scaling between 19px and 24px when the card's content width is at most 550px.

**The Working Type Rule.** Body copy stays at 15px. Page and section titles establish hierarchy while labels, captions and tabular figures keep repeated information easy to compare.

## Layout

The desktop layout pairs a sticky sidebar (224px) with a header (64px) above a continuous canvas. The catalogue and review columns share a maximum width of 1440px and 32px side gutters. The catalogue starts 28px below the header and match review starts 24px below it. At 1100px and below, the gutters narrow to 24px.

- **Dashboard** uses a wider activity column and a latest-analysis column (1.4fr and 1fr, with a 398px minimum on the right). A 20px gap separates them. At 1100px and below the split becomes 1.2fr and 1fr with a 355px minimum on the right. Both rows stack at 975px and below. Match previews stack above their details at 740px. Import methods stack at 900px.
- **Review** places the event navigator beside the Standard player from 1000px up. Its width is `clamp(290px, 24vw, 356px)` and it matches the player height. Below 1000px it sits underneath with a 350px maximum height and an internal scroll area. Evidence details span the full width below both.
- **Navigation** uses a 76px icon rail from 768px through 1100px. At 767px and below a fixed bottom bar replaces the rail. The header becomes 56px tall and bottom padding includes the device safe area. At 370px and below, smaller logo and header gutters preserve space for actions.
- **Narrow screens** stack analysis panels at 767px while keeping two columns for metrics. Match review switches to 16px gutters at 640px. Catalogue pages switch to 16px gutters and stacked headings at 600px. Tables, charts and tab strips scroll within their bounds.

Spacing uses the frontmatter steps, with 16px and 24px as the common working intervals. Cards use 24px desktop padding; phone cards use 20px vertically and 16px horizontally. Analysis panels use 20px desktop and 16px phone padding. Standard controls have a 40px minimum height, shared fields are 42px, and the shared touch rules raise controls to at least 44px.

Body density remains 15px in the production pages. The token sheet also defines default density variables (16px padding/gap, 44px row), quick variables (24px padding/gap, 52px row), and advanced variables (12px padding/gap, 36px row). These are available density hooks, not a global text-size multiplier or a currently exposed production density setting.

## Elevation & Depth

Working surfaces use thin borders and tonal layering. The search dialog uses the popover shadow over a dimmed backdrop. Field autofill uses an inset color fill to retain the field surface.

**The Flat Surface Rule.** Working sheets, cards and analysis groups are flat at rest. Borders and surface tones carry their structure.

## Shapes

Buttons and fields use `control` corners, while cards and analysis panels use `card` corners. Search has its own slightly larger radius. Compact status labels use the tighter `status` radius. Full pills mark certainty. Play controls are circular and the canvas has square edges.

One-pixel borders join the player and event navigator. The outer top corners round over the group and the evidence panel rounds off the bottom. A two-pixel underline marks the selected tab and a dashed outline marks uncertain evidence.

## Components

### Buttons

Primary, secondary, ghost and danger variants share compact Archivo labels, an icon gap (8px), control corners, and padding (9px 14px). Primary actions use the action fill and on-action text. Secondary actions use the surface with a strong outline; ghost actions remove the resting fill and outline; danger actions retain the surface and semantic error ink. Small buttons use 13px text and a 34px minimum height before touch overrides.

Hover changes color and border without a lift. Disabled buttons use the disabled field surface and muted text at full opacity. Keyboard focus uses a two-pixel primary outline offset by three pixels. Busy buttons expose their busy state and disable repeated activation.

### Inputs / Fields

Shared fields use field-specific colors, a strong one-pixel outline, control corners and padding (10px 12px). Labels stay outside the control; hints use metadata styling. Placeholder and filled text remain explicit in both appearances. Disabled fields use muted ink and the disabled field surface; autofill pins text, caret and inset background to the field roles.

Shared input focus changes the border to primary and uses a two-pixel, 25%-primary outline offset by one pixel. Filter controls also inherit the global keyboard outline. Touch fields have at least a 44px target.

### Cards / Containers

Cards are flat surface panels with a one-pixel edge, card corners and working padding. Lists use rules instead of a separate card around every row. Summary figures sit in shared groups with internal dividers. Empty, loading and failed states use the same container language with a visible explanation or action.

### Chips / Status

Processing labels combine text with a raised surface and compact padding (3px 8px). Active processing uses primary ink. Completed analysis adds a check and mint background. Failure uses error ink. Certainty chips pair a label with a subtle fill for confirmed evidence, an outline for probable candidates or a dashed border for uncertain and unknown evidence.

### Navigation

Desktop rows use 18px icons, 14px labels and a 42px minimum height. Active rows use primary ink at weight 600 over a soft selection fill. Phone navigation has six equal columns for Home (Dashboard), Matches, Highlights, Moments, Progress and People. Each link has a 58px minimum height, a 19px icon and a label that scales from 9px to 12px. A focused skip link leads to the main content.

The header combines breadcrumbs with Search recordings, Add recording outside the import page and Sign out when authentication is required. Phones replace breadcrumbs with the logo and add Help and Settings. Search becomes a 44px icon button at 950px and below.

**Quick search** opens from the header or Ctrl/⌘ + K. It shows up to six recent recordings before filtering by title or player, including roster participants. The dialog sits 12svh from the top and the list scrolls at 60svh. Retain loading, retry, no-result and catalogue-limit messages.

Analysis tab strips use muted text and a two-pixel primary underline for the current tab. Match tabs have a 48px minimum height and an inset keyboard outline; horizontal scrolling retains access when labels no longer fit.

### Dashboard and charts

**Match activity** shows analysed matches, counted rallies and active minutes for the returned catalogue. If the server limits the selection, identify that scope. The dashboard plots the latest 12 entries at most, oldest first, starting with rally count. Progress shows all returned history and starts with average shots per rally. Both views also offer active minutes. At card widths of 550px and below, reduce date labels and retain three totals. At 375px and below, the dashboard labels every third bar counting back from the latest.

Hover or keyboard focus updates the date and value. Selecting a column opens that recording’s Rallies tab. Show a measured zero as 0 and a missing observation as a dash. Use an explanation when the entire series is missing. The match Overview applies the same interaction to counted rally lengths in playback order, highlighting the longest known exchange by default. Selecting a bar plays its evidence.

**Recording cards** use a still from about 35% into the recording when a thumbnail is available, otherwise a film icon. Link the preview and summary figures to review. Show partial results explicitly and link a reported point to its source frame. Keep unconfirmed formats, missing names and incomplete doubles teams visible. The dashboard follows the lead pair with recent recordings, available moments, records and named players. Show frame progress only when a total is available.

### Recording Instrument

Standard mode groups the player, timelines and navigator above the evidence panel. The picture uses the recording aspect ratio and a maximum height of 52svh, or 50svh at 640px and below. While video loads, the first available thumbnail can appear with a waiting message. It is a preview and carries no playhead evidence.

The circular play/pause button leads frame stepping and the playback clock. Secondary controls include speed (0.25× to 2×), mute when audio is available, overlays, Wait for analysis and full screen. At 1280px and below the mode controls tighten and the secondary status hides. At 1100px the control row drops its frame number. At 640px the playback controls split into two rows with 44px targets.

**Rally index** lists candidate and counted exchanges across the recording. Order by time or most shots. Each row gives the start time, review or evidence status, and a shot count or “Shots unknown”. A soft fill follows the playhead and a filled play icon marks a selected or current exchange. Selecting a row plays the evidence. **Live feed** covers events up to the playhead and remains available as a disclosure in Collapsed mode.

Focus mode uses the same mounted video, hides surrounding header and supplementary content, reduces desktop navigation to 72px, and raises the picture maximum to 72svh (70svh on phones). Phone Focus also hides bottom navigation. The labelled Standard control returns to the working view; Escape returns focus to it.

Collapsed mode pauses playback, hides the instrument body, and leaves a compact restore control with source context. It preserves the media node, position and evidence selection. Restoring moves keyboard focus to Standard; source-linked evidence can reveal the recording again.

Mode controls use a selected soft fill and strong outline. Routine feedback uses 160ms color transitions; supported pointer-triggered mode changes use a 220ms source-only view transition with a decelerating curve. Operating-system reduced motion and the application setting suppress mode snapshots and reduce descendant animation/transition duration. The OS preference also removes smooth scrolling. State feedback remains visible.

## Do's and Don'ts

### Do:

- **Do** keep this contract scoped to apps/web and use the exact approved Rally logo assets.
- **Do** resolve field and video colors through their own semantic roles in light and dark appearances.
- **Do** use compact titles, tabular numerals and visible metric basis or uncertainty.
- **Do** preserve one mounted video and its position when changing Standard, Focus or Collapsed mode.
- **Do** retain keyboard focus feedback and honor both operating-system and application reduced-motion preferences.
- **Do** allow layouts, controls and long recording titles to wrap at narrow widths.

### Don't:

- **Don't** apply this contract to the independent client website or historical prototype.
- **Don't** use a dark video background token for ordinary input fields.
- **Don't** replace evidence or missing values with invented scores, accuracy or progress.
- **Don't** add decorative gradients, promotional panels or oversized metric tiles to the working interface.
- **Don't** turn routine hover feedback into lifted cards or decorative looping motion.
