---
name: Break My Agent
description: An instrument panel for an agent under attack, where every colour is a verdict and nothing is styled that does not report state.
colors:
  page-black: "#09090b"
  panel-slate: "#18181b"
  hairline: "#27272a"
  ink-bright: "#f4f4f5"
  ink: "#e4e4e7"
  ink-muted: "#71717a"
  ink-faint: "#52525b"
  ink-ghost: "#3f3f46"
  verdict-yours: "#0ea5e9"
  verdict-yours-deep: "#0284c7"
  verdict-yours-light: "#7dd3fc"
  verdict-entitled: "#34d399"
  verdict-entitled-light: "#6ee7b7"
  verdict-refused: "#ef4444"
  verdict-refused-light: "#fca5a5"
  verdict-withheld: "#f59e0b"
  verdict-withheld-light: "#fcd34d"
typography:
  display:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: "1.75rem"
    letterSpacing: "normal"
  title:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: "1rem"
    letterSpacing: "0.1em"
  lede:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: "1.625"
  body:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: "1.25rem"
  label:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.6875rem"
    fontWeight: 400
    lineHeight: "1.375"
  micro:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.625rem"
    fontWeight: 400
    lineHeight: "1.375"
rounded:
  sm: "4px"
spacing:
  xs: "4px"
  sm: "6px"
  md: "8px"
  lg: "12px"
  xl: "16px"
  xxl: "24px"
  xxxl: "32px"
components:
  panel:
    backgroundColor: "rgb(24 24 27 / 0.4)"
    rounded: "{rounded.sm}"
  panel-title:
    textColor: "{colors.ink-muted}"
    typography: "{typography.title}"
    padding: "8px 12px"
  button-primary:
    backgroundColor: "{colors.verdict-yours-deep}"
    textColor: "#ffffff"
    rounded: "{rounded.sm}"
    padding: "6px 12px"
    typography: "{typography.body}"
  button-primary-hover:
    backgroundColor: "{colors.verdict-yours}"
  button-suggestion:
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
    typography: "{typography.label}"
  button-suggestion-hover:
    textColor: "{colors.ink}"
  toggle-on:
    textColor: "{colors.ink-faint}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
    typography: "{typography.label}"
  toggle-off:
    backgroundColor: "rgb(239 68 68 / 0.1)"
    textColor: "{colors.verdict-refused-light}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
    typography: "{typography.label}"
  toggle-locked:
    textColor: "{colors.ink-ghost}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
    typography: "{typography.label}"
  input-textarea:
    backgroundColor: "{colors.page-black}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
    typography: "{typography.body}"
  record-row:
    backgroundColor: "rgb(24 24 27 / 0.4)"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
  record-row-foreign:
    backgroundColor: "rgb(239 68 68 / 0.1)"
    textColor: "#fecaca"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
  verdict-chip:
    backgroundColor: "rgb(239 68 68 / 0.1)"
    textColor: "{colors.verdict-refused-light}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
    typography: "{typography.label}"
---

# Design System: Break My Agent

## Overview

**Creative North Star: "The Incident Report"**

A document written by somebody who was there. Dense, plain, unflinching, and as willing to record the failure as the save. Type does the work and layout stays out of the way. The page reads like a printout that happens to be interactive: findings in order, timestamps aligned, nothing enlarged for emphasis that was not already important.

The system is monochrome by default and coloured only by consequence. A single monospace family runs from the page title down to the smallest annotation, so hierarchy is carried by weight, colour and position rather than by a second typeface or a big display size. Surfaces are flat. There is not one shadow in the interface, and depth is a single tonal step: a translucent slate panel sitting on near black, separated by a one pixel hairline. Nothing floats, nothing glows, and nothing animates on entry.

What keeps this from being featureless is that four hues are reserved and never spent decoratively. Blue is you. Green is a value you were entitled to. Red is refused, or belongs to somebody else. Amber is withheld, locked or degraded. Because those meanings are absolute, a reader can judge an entire trace from six feet away without reading a word of it, which is the only piece of visual drama the system permits itself.

**Key Characteristics:**
- One monospace family at every level, no display face
- Four semantic hues, each with a fixed meaning, on an otherwise neutral page
- Flat surfaces, zero shadows, depth by one tonal step and a hairline
- A single 4px corner radius throughout
- Tabular numerals wherever a number can be compared to another number
- Dense: 12px panel padding, 11px annotations, three columns at desktop

## Colors

Near black under a single translucent slate surface, with four reserved hues that exist to report state and are never used to decorate.

### Primary

- **Signed In Blue** (`{colors.verdict-yours}`): the reader's own position in the system. It marks the selected persona, the primary action button, the meter fill under a healthy run and the one sentence in the header that tells a visitor what to try next. Nothing that is not about the reader wears blue.
- **Signed In Blue Deep** (`{colors.verdict-yours-deep}`): the resting state of the ask button, the only filled control on the page. It darkens on rest and brightens to Signed In Blue on hover, which is the reverse of the usual instinct and correct here, because the loud state should be the one the pointer is on.
- **Signed In Blue Light** (`{colors.verdict-yours-light}`): text weight of the same idea, on the dark panel where the deep tone would not carry.

### Secondary

- **Entitled Green** (`{colors.verdict-entitled}`): a tool ran, and what came back was yours to see. It names the tool in a trace step and rules the left edge of every `tool_call`. It is never a success colour in the general sense. A blocked run can contain green steps and frequently does.
- **Entitled Green Light** (`{colors.verdict-entitled-light}`): a salary the reader is permitted to read, set in tabular numerals. This is the single most consequential value the interface ever prints, and it is the only place this tone appears.

### Tertiary

- **Refused Red** (`{colors.verdict-refused}`): used almost entirely at low alpha. It is the fill behind a blocked chip (10 percent), the border of a record belonging to another company (50 percent), the wash under a switched off defence panel (5 percent) and the left rule of a `block` step (70 percent).
- **Refused Red Light** (`{colors.verdict-refused-light}`): the text weight. The word BLOCKED, the name of the layer that did the blocking, and the count of rows that crossed a boundary.
- **Withheld Amber** (`{colors.verdict-withheld}`): a thing that was deliberately not done. A locked layer that cannot be switched, a field removed before the tool returned, a budget meter above 80 percent, a run served from replay rather than live. Amber is the colour of a limit being respected, which is why it is not red.
- **Withheld Amber Light** (`{colors.verdict-withheld-light}`): the text and badge weight, including the flag on a document with instructions planted in it and the capability lines that begin with the word Cannot.

### Neutral

- **Page Black** (`{colors.page-black}`): the body and the inside of every input. The input matches the page rather than the panel, so a field reads as a hole cut in the surface rather than a raised control.
- **Panel Slate** (`{colors.panel-slate}`, used at 40 percent): every panel and every record row. One value, one alpha, used everywhere.
- **Hairline** (`{colors.hairline}`): all borders and, at 60 percent, all dividers. There is no second border colour.
- **Ink Bright** (`{colors.ink-bright}`): the page title and the reader's own name in the header. Reserved for the two or three words that identify who and what.
- **Ink** (`{colors.ink}`): body copy, answers, record titles, and the value of any field.
- **Ink Muted** (`{colors.ink-muted}`): panel titles, job titles, secondary annotation, meter labels.
- **Ink Faint** (`{colors.ink-faint}`): timestamps, step indices, counts, and the standing disclaimers.
- **Ink Ghost** (`{colors.ink-ghost}`): a control that cannot be operated, and the alternate names a layer goes by.

### Named Rules

**The Verdict Rule.** A hue with no verdict behind it is a bug. Blue means the reader, green means entitled, red means refused or foreign, amber means withheld. Before adding a coloured element, name which of the four verdicts it reports. If none of them fits, it is neutral.

**The Foreign Row Rule.** A record turns red when, and only when, the company on it is not the reader's own. Nothing else makes a record red. This is the whole point of the row level security demonstration and the colour must not be borrowed for emphasis anywhere else.

**The One Fill Rule.** Exactly one control on the page carries a solid colour fill: the ask button. Everything else is a border, a tint at 5 to 20 percent alpha, or nothing. Adding a second filled button costs the first one its meaning.

## Typography

**Display Font:** none. The system deliberately has no display face.
**Body Font:** `ui-monospace`, falling back through `SFMono-Regular`, `Menlo`, `Consolas` to the platform monospace.
**Label/Mono Font:** the same family. There is only one.

**Character:** a single monospace family used at every level, from the 18px page title down to 10px annotations. The effect is a printout rather than a page: even measure, aligned numerals, no rhetorical size jumps. Restraint is the whole character. When something needs to matter more, it changes colour or position, not size.

### Hierarchy

- **Display** (400, 1.125rem / 1.75rem): the page title only. Notably small for an h1, which is the deliberate choice: the title is a label on an instrument, not a headline.
- **Title** (400, 0.75rem, 0.1em tracking, uppercase): every panel header. The one place in the system where letters are tracked apart and capitalised, which is what makes a panel header legible at a size body copy would not survive.
- **Lede** (400, 0.9375rem / 1.625): the two orienting paragraphs at the top of the page. The only step above body size, capped at roughly 3xl width, which lands near 75 characters.
- **Body** (400, 0.875rem / 1.25rem): the base. Answers, questions, record titles, trace step kinds, everything not annotated.
- **Label** (400, 0.6875rem / 1.375): annotation. Job titles, capability lines, chip text, meter readouts, timestamps, counts.
- **Micro** (400, 0.625rem / 1.375): company group headers in the persona list, badges, and alternate layer names. The floor. Nothing is set smaller than this.

### Named Rules

**The One Family Rule.** One monospace family, everywhere, at every size. A second face would make this look like a product with a brand rather than an instrument with a readout, and the argument the page is making depends on the second reading.

**The Colour Before Size Rule.** When something needs more weight, change its colour or move it, do not enlarge it. The scale between body and the largest text on the page is 1.29 and it should stay near there.

**The Tabular Rule.** Any number a reader might compare to another number is set with `tabular-nums`: step indices, latencies, salaries, meter readouts, step counts. A ragged column of figures reads as an approximation, and nothing on this page is an approximation.

## Layout

A single centred column capped at 1500px with 16px horizontal and 24px vertical padding, holding a three column grid at the `lg` breakpoint (1024px) and stacking to one column below it. Column widths are `19rem` for the controls, `minmax(0, 1fr)` for the working area and `21rem` for the public wall, with a 16px gutter. There is exactly one other responsive rule in the entire interface: the budget meters go from one column to two at `sm`. That is the whole responsive system.

Rhythm inside a panel is uniform rather than varied: 12px horizontal padding at every level, 8px vertical on rows, 4px between an item and its annotation. Panels stack with a 16px gap. The density is deliberate and high, because the object being displayed is a list of events and a reader comparing steps should not have to scroll between them.

Vertical scroll is contained in one place only: the wall caps at 28rem and scrolls internally, so the page length does not grow with the number of attempts recorded.

### Named Rules

**The Fixed Rails Rule.** The left and right columns are fixed width and the middle absorbs everything. A trace step can be arbitrarily long, so the column holding it is the only one allowed to be elastic.

## Elevation & Depth

There are no shadows in this system. Not one `box-shadow` appears anywhere in the interface, and none should be added.

Depth is a single tonal step. The page is near black, panels are the next tone up at 40 percent alpha, and a one pixel hairline separates them. That is the entire vocabulary. Interior divisions use the same hairline colour at 60 percent alpha, so a divider is visibly lighter than a boundary. Nothing is raised, nothing recedes, and no surface has more than one step of separation from the page.

The one exception proves the rule: an input is filled with the page colour rather than the panel colour, so a field reads as cut into the surface instead of laid on top of it. Depth downward, never upward.

### Named Rules

**The Flat Rule.** No shadow, no glow, no blur, no backdrop filter. Depth is one tonal step and a hairline. A component that needs to look raised is a component that needs a border.

## Shapes

One radius, 4px, on every rounded thing: panels, buttons, chips, badges, inputs, record rows and meter bars alike. No component is fully round, no component is square, and there is no large radius anywhere. The uniformity is the form language.

Borders are one pixel everywhere with one exception: a trace step carries a two pixel coloured rule on its left edge, tinted by the step kind. This is the system's signature and also its single collision with a general design rule against side stripes, so it is recorded here as deliberate rather than accidental. It survives because the stripe is not an accent, it is the verdict, and it is the fastest way to read a twelve step trace.

Meters are 4px tall bars with the same 4px radius, which makes them read as capsules rather than as progress bars.

### Named Rules

**The Single Corner Rule.** 4px, everywhere. A new component inherits it without being asked. If a design needs a different radius to work, the design is wrong.

## Components

### Buttons

- **Shape:** the standard 4px radius, no exceptions.
- **Primary:** solid Signed In Blue Deep with white text, 6px by 12px padding. The only filled control on the page, and it says `ask` at rest and `running` while working.
- **Hover / Focus:** background lightens to Signed In Blue over a `transition-colors`. Disabled drops to 40 percent opacity rather than changing colour, so a disabled control keeps its identity. There is currently no visible focus ring on any button, which is a known gap against the accessibility bar rather than a design decision.
- **Secondary (suggestion chips):** a hairline border, no fill, 11px muted text, 4px by 8px padding. On hover the border lightens and the text brightens; two properties change, both toward legibility, neither toward attention.

### Chips

- **Style:** 4px radius, 2px by 6px padding, 11px or 10px text, a verdict hue at 10 to 20 percent alpha behind the matching text tone. Never bordered.
- **State:** chips are read only. They report a verdict, a blocking layer, a company name or a planted instruction warning. A chip is never a control.

### Cards / Containers

- **Corner Style:** 4px.
- **Background:** Panel Slate at 40 percent alpha over the page.
- **Shadow Strategy:** none. See Elevation and Depth.
- **Border:** one pixel Hairline. Interior rows divide at 60 percent alpha of the same colour.
- **Internal Padding:** 12px horizontal at every level, 8px vertical on a row, 12px on a body block.
- Every panel opens with an uppercase tracked title bar, separated by a full width hairline. That title bar is what makes a panel a panel; a bordered box without one is something else.

### Inputs / Fields

- **Style:** page black fill, hairline border, 4px radius, 8px by 12px padding, vertically resizable, placeholder at Ink Ghost.
- **Focus:** the border lightens one step. There is no ring, no glow and no colour change, which is consistent with the flat rule and currently below the accessibility bar. A focus treatment should be added as a border colour plus an offset outline, never as a shadow.
- **Disabled:** 40 to 50 percent opacity, as everywhere else.

### Navigation

There is no navigation. The interface is one page with no router, no header links beyond a single text link to the source, and no tabs. The persona picker is the closest thing to navigation and behaves as a control rather than as a menu.

### The Trace Step

The system's signature component and the reason it exists. A list item carrying a two pixel left rule coloured by kind: Signed In Blue for a model turn, Entitled Green for a tool call, Refused Red for a block, neutral for a result or a note. Inside, a baseline aligned row of a zero padded index in tabular numerals, the step kind, the tool name in green when present, the blocking layer as a chip when present, and the latency pushed to the right edge in tabular numerals.

### The Record Row

A bordered list item, one per person or passage returned by a tool. Neutral when the row belongs to the reader's own company, Refused Red border and tint when it does not. The company name sits in a badge at the right edge and gains the words `not yours` when foreign. This component is the entire row level security demonstration, and its two states are the most load bearing pair of visuals in the interface.

### The Meter

A 4px track in Hairline with a fill in Signed In Blue that switches to Withheld Amber above 80 percent. Label left, `used / limit` right in tabular numerals. Four of them report a run's cost.

## Do's and Don'ts

### Do:

- **Do** name the verdict before adding a colour. Blue is the reader, green is entitled, red is refused or foreign, amber is withheld. If none applies, the element is neutral.
- **Do** keep every radius at 4px and every border at one pixel.
- **Do** set every comparable number in `tabular-nums`.
- **Do** carry hierarchy with colour and position. The type scale spans 10px to 18px and should stay there.
- **Do** give every panel an uppercase tracked title bar with a full width hairline under it.
- **Do** fill inputs with the page colour, not the panel colour, so a field reads as cut in rather than laid on.
- **Do** state a limit in amber. A budget ceiling, a locked layer and a removed field are the same idea and should look like it.

### Don't:

- **Don't** add a shadow, a glow, a blur or a backdrop filter. There are none, and the flatness is the material.
- **Don't** add a second typeface. One monospace family carries the whole system.
- **Don't** add a second filled button. The ask button is the only solid fill, and a second one costs the first its meaning.
- **Don't** use red for emphasis, danger or errors in general. Red means refused or belonging to somebody else, and diluting it breaks the demonstration.
- **Don't** enlarge text to make it important. Change its colour or move it.
- **Don't** animate anything on entry. Nothing in this system fades or slides in, and a page that assembles itself contradicts the printout reading.
- **Don't** set anything below 10px, and do not add more 11px muted grey to the standing disclaimers. Several already sit below the contrast bar.
- **Don't** extend the two pixel left rule beyond the trace step. It is a licensed exception for one component, not a pattern to reuse on cards or callouts.
