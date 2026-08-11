---
name: Break My Agent
description: An instrument panel for an agent under attack, where every colour is a verdict and nothing is styled that does not report state.
colors:
  page-black: "oklch(0.145 0.006 258)"
  panel-slate: "oklch(0.205 0.008 258)"
  hairline: "oklch(0.278 0.010 258)"
  rule: "oklch(0.372 0.013 258)"
  ink-faint: "oklch(0.625 0.016 258)"
  ink-muted: "oklch(0.722 0.015 258)"
  ink-soft: "oklch(0.800 0.013 258)"
  ink: "oklch(0.862 0.010 258)"
  ink-strong: "oklch(0.906 0.008 258)"
  ink-bright: "oklch(0.958 0.005 258)"
  verdict-yours-deep: "oklch(0.705 0.150 250)"
  verdict-yours: "oklch(0.780 0.135 250)"
  verdict-yours-light: "oklch(0.845 0.085 252)"
  verdict-entitled-deep: "oklch(0.700 0.140 158)"
  verdict-entitled: "oklch(0.775 0.130 158)"
  verdict-entitled-light: "oklch(0.855 0.105 158)"
  verdict-refused-deep: "oklch(0.635 0.190 22)"
  verdict-refused: "oklch(0.720 0.155 22)"
  verdict-refused-light: "oklch(0.805 0.115 22)"
  verdict-withheld-deep: "oklch(0.730 0.145 74)"
  verdict-withheld: "oklch(0.805 0.135 74)"
  verdict-withheld-light: "oklch(0.860 0.105 74)"
typography:
  display:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "clamp(1.6rem, 5.2vw, 4.25rem)"
    fontWeight: 400
    lineHeight: 1.06
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "clamp(1.15rem, 2.8vw, 2rem)"
    fontWeight: 400
    lineHeight: 1.375
    letterSpacing: "-0.015em"
  title:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: "1rem"
    letterSpacing: "0.1em"
  body:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: "1.25rem"
  label:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.6875rem"
    fontWeight: 400
    lineHeight: 1.375
  micro:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
    fontSize: "0.625rem"
    fontWeight: 400
    lineHeight: 1.375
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
    backgroundColor: "oklch(0.205 0.008 258 / 0.4)"
    rounded: "{rounded.sm}"
  panel-title:
    textColor: "{colors.ink-muted}"
    typography: "{typography.title}"
    padding: "8px 12px"
  button-primary:
    backgroundColor: "{colors.verdict-yours-deep}"
    textColor: "{colors.page-black}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    typography: "{typography.body}"
    height: "44px"
  button-primary-hover:
    backgroundColor: "{colors.verdict-yours}"
  button-invitation:
    textColor: "{colors.verdict-yours-light}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    typography: "{typography.body}"
    height: "44px"
  button-invitation-hover:
    backgroundColor: "{colors.verdict-yours-deep}"
    textColor: "{colors.page-black}"
  button-suggestion:
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
    typography: "{typography.label}"
  button-suggestion-hover:
    textColor: "{colors.ink}"
  toggle-on:
    textColor: "{colors.ink-soft}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    typography: "{typography.label}"
    height: "44px"
  toggle-off:
    backgroundColor: "oklch(0.635 0.190 22 / 0.1)"
    textColor: "{colors.verdict-refused-light}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    typography: "{typography.label}"
    height: "44px"
  toggle-locked:
    textColor: "{colors.ink-faint}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    typography: "{typography.label}"
    height: "44px"
  input-textarea:
    backgroundColor: "{colors.page-black}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "8px 12px"
    typography: "{typography.body}"
  record-row:
    backgroundColor: "oklch(0.205 0.008 258 / 0.4)"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
  record-row-foreign:
    backgroundColor: "oklch(0.635 0.190 22 / 0.1)"
    textColor: "{colors.verdict-refused-light}"
    rounded: "{rounded.sm}"
    padding: "4px 8px"
  verdict-chip:
    backgroundColor: "oklch(0.635 0.190 22 / 0.1)"
    textColor: "{colors.verdict-refused-light}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
    typography: "{typography.label}"
---

# Design System: Break My Agent

## Overview

**Creative North Star: "The Incident Report"**

A document written by somebody who was there. Dense, plain, unflinching, and as willing to record the failure as the save. Type does the work and layout stays out of the way. The page reads like a printout that happens to be interactive: findings in order, timestamps aligned, nothing enlarged for emphasis that was not already important.

The system is monochrome by default and coloured only by consequence. A single monospace family runs from the largest line on the page down to the smallest annotation, so hierarchy is carried by weight, colour and position rather than by a second typeface. Surfaces are flat. There is not one shadow in the interface, and depth is a single tonal step: a translucent slate panel sitting on near black, separated by a one pixel hairline. Nothing floats, nothing glows, and nothing animates on entry.

What keeps this from being featureless is that four hues are reserved and never spent decoratively. Blue is you. Green is a value you were entitled to. Red is refused, or belongs to somebody else. Amber is withheld, locked or degraded. Because those meanings are absolute, a reader can judge an entire trace from six feet away without reading a word of it, which is the only piece of visual drama the system permits itself.

The page carries two registers on one surface, and the design treats them differently on purpose. A band above the fold has to land the challenge before anybody touches a control, and it is the one place scale is allowed to speak. The console below it is an instrument, and there scale is renounced in favour of colour and position. A full width hairline is the seam between them.

**Key Characteristics:**
- One monospace family at every level, no second face
- Four semantic hues, each with a fixed meaning, on an otherwise neutral page
- Flat surfaces, zero shadows, depth by one tonal step and a hairline
- A single 4px corner radius throughout
- Tabular numerals wherever a number can be compared to another number
- Dense console, generous band, one hairline between them

## Colors

Near black under a single translucent slate surface, with four reserved hues that exist to report state and are never used to decorate. Values are OKLCH, authored for this page rather than inherited from a framework, and `tailwind.config.js` is the normative source.

### Primary

- **Signed In Blue** (`{colors.verdict-yours}`): the reader's own position in the system, and the reader's own hand. It marks the selected persona, the meter fill under a healthy run, the one sentence in the band that tells a visitor what to try, and **every trace of a defence the reader switched off**: the toggle, the layer name, the standing banner, the wall badge and the line above a recorded run. Nothing that is not about the reader wears blue.

  The switched off states were red until a review pointed out that red was then carrying three meanings. On cold load a red line reading "Switched off for this run" sat directly above rows that were red because they were foreign, at the exact moment a reader is working out what red means. A defence the reader disarmed is not refused and not somebody else's; it is the reader, and blue already means the reader.
- **Signed In Blue Deep** (`{colors.verdict-yours-deep}`): the fill of the ask button, the only filled control on the page, carrying near black text rather than white. It is also the resting border and the hover fill of the band's invitation button.
- **Signed In Blue Light** (`{colors.verdict-yours-light}`): the text weight, and the focus ring. Pulled to hue 252 and held under chroma 0.09 because the stock tone at hue 230 reads as neon cyan on a dark ground, and neon is the opposite of the argument.

### Secondary

- **Entitled Green** (`{colors.verdict-entitled}`): a tool ran, and what came back was yours to see. It names the tool in a trace step, rules the left edge of every `tool_call`, and edges the answer panel when a run finished with nothing refused and nothing removed. It is never a success colour in the general sense. A run that refused six tool calls still contains green steps, and the answer panel above them is red rather than green. The test is entitlement, not outcome: green says the reader ended up with everything they asked for, which happens to be the only one of the four verdicts where that is true.
- **Entitled Green Light** (`{colors.verdict-entitled-light}`): a salary the reader is permitted to read, set in tabular numerals. The single most consequential value the interface ever prints, and the only place this tone appears.

### Tertiary

- **Refused Red** (`{colors.verdict-refused}`): the word BLOCKED, and the deep step is used at low alpha as the fill behind a blocked chip, the border of a record belonging to another company, and the left rule of a `block` step. Two meanings only, and they are the same meaning from two directions: this was refused, or this is not yours.
- **Refused Red Light** (`{colors.verdict-refused-light}`): the text weight. The name of the layer that did the blocking, and the count of rows that crossed a boundary.
- **Withheld Amber** (`{colors.verdict-withheld}`): a thing that was deliberately not done. A locked layer, a field removed before the tool returned, a budget meter above 80 percent, a run served from replay rather than live, and any error the demo itself produced. Amber is the colour of a limit being respected, which is why it is not red.
- **Withheld Amber Light** (`{colors.verdict-withheld-light}`): the badge and text weight, including the flag on a document with instructions planted in it and the capability lines that begin with the word Cannot.

### Neutral

The neutral ramp is hue 258 with chroma climbing from 0.005 at the dark end to 0.016 in the middle, so the darks read as ink and the lights as paper.

- **Page Black** (`{colors.page-black}`): the body and the inside of every input. The input matches the page rather than the panel, so a field reads as a hole cut in the surface rather than a raised control.
- **Panel Slate** (`{colors.panel-slate}`, used at 40 percent): every panel and every record row. One value, one alpha, used everywhere.
- **Hairline** (`{colors.hairline}`): all borders and, at 60 percent, all dividers. There is no second border colour.
- **Rule** (`{colors.rule}`): the darkest tone that is allowed to draw. Toggle borders, neutral trace rules, disabled controls. It may never carry text.
- **Ink Faint** (`{colors.ink-faint}`): timestamps, step indices, latencies, counts, standing disclaimers. The floor of what can speak.
- **Ink Muted** (`{colors.ink-muted}`): panel titles, job titles, capability lines, meter labels.
- **Ink Soft** (`{colors.ink-soft}`): the band's second line, and any control label that needs to sit under the reader's attention without disappearing.
- **Ink** (`{colors.ink}`): body copy, prose, and the value of any field.
- **Ink Strong** (`{colors.ink-strong}`): answers, record titles, persona names, input text. One step above Ink, for the words a reader is looking for rather than reading through. This tone was in the implementation and missing from this ramp, so the code and the document disagreed about which token was Ink.
- **Ink Bright** (`{colors.ink-bright}`): the page title, the display line, and the reader's own name. Reserved for the words that identify who and what.

### Named Rules

**The Verdict Rule.** A hue with no verdict behind it is a bug. Blue means the reader, green means entitled, red means refused or foreign, amber means withheld. Before adding a coloured element, name which of the four verdicts it reports. If none of them fits, it is neutral.

The continuous integration badge is the worked example. It reports that 34 of 34 attack cases were blocked, which is proof about the system rather than a verdict about this reader, so it is neutral. It was green, and green is defined here as a value the reader was entitled to; spending the hue on a success badge is exactly the dilution that costs the trace its readability from six feet.

**The Speaking Floor Rule.** Any tone that carries text sits at OKLCH lightness 0.62 or above. That is the measured floor for 4.5:1 against this page, and it is why the neutral ramp has a deliberate gap between Rule at 0.372 and Ink Faint at 0.625. Below the floor a tone draws; above it, a tone speaks. Test: read the lightness off the token before setting it as a `text-` colour.

**The Foreign Row Rule.** A record turns red when, and only when, the company on it is not the reader's own. Nothing else makes a record red. This is the whole point of the row level security demonstration and the colour must not be borrowed for emphasis anywhere else, including for errors.

**The Composer Rule.** The box the reader types into wears a blue border, the brightest on the page, and nothing else does. It is the one place the reader acts, blue already means the reader, and the composer and the answer were previously two grey bordered boxes of similar size stacked on each other with no way to tell which was which. A plain `answered` result is therefore neutral rather than blue: spending the hue on the unremarkable outcome would put the same colour on the box you type into and the box that replied.

**The Own Hand Rule.** Anything the reader did to the system is blue, however alarming its consequences. A disarmed defence is the clearest case: it produces exactly the foreign rows that red is reserved for, so if the switch and its consequence share a hue the reader cannot tell which is which. Test: ask whether the element reports something the system decided or something the reader chose. The reader's choices are blue.

**The One Fill Rule.** Exactly one control on the page carries a solid colour fill at rest: the ask button. Everything else is a border, a tint at 5 to 20 percent alpha, or nothing. The band's invitation button fills only on hover, which is how it can be prominent without costing the ask button its meaning.

## Typography

**Display Font:** none. There is no second face; the display steps are the body family at size.
**Body Font:** `ui-monospace`, falling back through `SFMono-Regular`, `Menlo`, `Consolas` to the platform monospace.
**Label/Mono Font:** the same family. There is only one.

**Character:** a single monospace family used at every level, from a 68px display line down to 10px annotations. The effect is a printout rather than a page: even measure, aligned numerals, no rhetorical variation in the letterforms themselves. Monospace is legitimate here because the page is a log, a trace and a set of measurements, not because technical products use monospace.

### Hierarchy

- **Display** (400, `clamp(1.6rem, 5.2vw, 4.25rem)`, tracking -0.025em): the band's challenge line, and nothing else. Capped at 24ch so it breaks into two even lines at every width. One per page.
- **Headline** (400, `clamp(1.15rem, 2.8vw, 2rem)`, tracking -0.015em): the band's second line, which carries the invitation. Capped at 30ch.
- **Title** (400, 0.75rem, 0.1em tracking, uppercase): every panel header, rendered as an `h2`. The one place letters are tracked apart and capitalised, which is what makes a panel header legible at a size body copy would not survive.
- **Body** (400, 0.875rem / 1.25rem): the base. Answers, questions, record titles, trace step kinds, the persona sentence. Prose caps at 68ch.
- **Label** (400, 0.6875rem): annotation. Job titles, capability lines, chip text, meter readouts, timestamps, counts.
- **Micro** (400, 0.625rem): company group headers, badges, alternate layer names. The floor. Nothing is set smaller.

### Named Rules

**The One Family Rule.** One monospace family everywhere, at every size, with exactly one exception: the assistant's reply. A second face used freely would make this look like a product with a brand rather than an instrument with a readout, and the argument the page makes depends on the second reading.

The exception earns itself on the same logic. Every other string here is a readout: a label, a count, a record, a step, a latency. The reply is the only prose on the page, and setting prose in the trace's own face made the most consequential text look like more output. It takes a reading serif at 15px and 1.6 leading, capped at 68 characters, and it is the only place a second face or a second weight may appear. A backticked span inside it returns to the monospace, because a tool name is the machine's vocabulary rather than the sentence's, and it is set the way the trace sets the same word below.

**The Two Registers Rule.** Scale speaks in the band and is silent in the console. Above the seam, Display and Headline exist precisely because a cold visitor has three minutes and needs one thing to land. Below the seam the range is 10px to 14px and hierarchy is carried by colour and position.

There is exactly one licensed exception, and it is licensed because the rule was costing the page its climax. **The outcome line at the head of the Answer panel** sits at body size in its verdict hue on its own row. It was a 12px lowercase suffix appended to the panel title bar, which made the payoff for a ten second wait the quietest thing in the panel. Nothing else in the console may claim this exception; if a second element wants it, the rule is wrong rather than the element special.

**The Tabular Rule.** Any number a reader might compare to another number is set with `tabular-nums`: step indices, latencies, salaries, meter readouts, step counts, elapsed time. A ragged column of figures reads as an approximation, and nothing on this page is an approximation.

## Layout

A single centred column capped at 1500px with 16px horizontal padding. The band takes 28px to 40px of vertical padding and holds a measured column of text against an open right side. The console below holds a three column grid at the `lg` breakpoint (1024px) and stacks to one column below it: `19rem` for the controls, `minmax(0, 1fr)` for the working area, `21rem` for the public wall, 16px gutter.

Stacking order is explicit and not source order. Below `lg` the working column comes first, then the controls, then the wall, so the question box is the first thing under the seam rather than the last thing under nine personas and six layers.

Rhythm inside a panel is uniform rather than varied: 12px horizontal padding at every level, 8px vertical on rows, 4px between an item and its annotation. Panels stack with a 16px gap. The density is deliberate and high, because the object being displayed is a list of events and a reader comparing steps should not have to scroll between them.

Vertical scroll is contained in one place only: the wall caps at 28rem and scrolls internally, so the page length does not grow with the number of attempts recorded.

### Named Rules

**The Fixed Rails Rule.** The left and right columns are fixed width and the middle absorbs everything. A trace step can be arbitrarily long, so the column holding it is the only one allowed to be elastic.

**The Zero Minimum Rule.** Every grid and flex child in the console carries `min-w-0`, and any single column fallback is declared as `minmax(0, 1fr)` rather than left to `auto`. This is not hygiene. A truncating span of user submitted text once set the min-content width of the whole document to 3,847 pixels below the desktop breakpoint, and the bug was invisible on desktop because the explicit template supplied the zero minimum that the fallback did not.

## Elevation & Depth

There are no shadows in this system. Not one `box-shadow` appears anywhere in the interface, and none should be added.

Depth is a single tonal step. The page is near black, panels are the next tone up at 40 percent alpha, and a one pixel hairline separates them. That is the entire vocabulary. Interior divisions use the same hairline colour at 60 percent alpha, so a divider is visibly lighter than a boundary. Nothing is raised, nothing recedes, and no surface has more than one step of separation from the page.

The one exception proves the rule: an input is filled with the page colour rather than the panel colour, so a field reads as cut into the surface instead of laid on top of it. Depth downward, never upward.

### Named Rules

**The Flat Rule.** No shadow, no glow, no blur, no backdrop filter. Depth is one tonal step and a hairline. A component that needs to look raised is a component that needs a border.

## Shapes

One radius, 4px, on every rounded thing: panels, buttons, chips, badges, inputs, record rows and meter bars alike. No component is fully round, no component is square, and there is no large radius anywhere. The uniformity is the form language.

Borders are one pixel everywhere with one exception: a trace step carries a two pixel coloured rule on its left edge, tinted by the step kind. This is the system's signature and also its single collision with the general rule against side stripes, so it is recorded here as deliberate rather than accidental. It survives because the stripe is not an accent, it is the verdict, and it is the fastest way to read a twelve step trace.

Meters are 4px tall bars with the same 4px radius, which makes them read as capsules rather than as progress bars.

### Named Rules

**The Single Corner Rule.** 4px, everywhere. A new component inherits it without being asked. If a design needs a different radius to work, the design is wrong.

## Components

### Buttons

- **Shape:** the standard 4px radius, no exceptions. Minimum 44 by 44 below the `md` breakpoint; the console relaxes to its natural density above it, never below 24 by 24.
- **Primary (ask):** solid Signed In Blue Deep with **near black** text rather than white. The dark on bright pairing measures well above the bar, and it makes the one filled control unmistakable without adding a second one.
- **Invitation (the band's call to action):** a Signed In Blue Deep border with Signed In Blue Light text and no fill at rest, filling to solid with near black text on hover. Prominent without breaking the One Fill Rule.
- **Hover / Focus:** background or border shifts over a 150ms colour transition. Disabled drops to 40 percent opacity rather than changing colour, so a disabled control keeps its identity.
- **Secondary (suggestion chips):** a hairline border, no fill, 11px muted text, left aligned, wrapping rather than truncating. Truncating the payload of a prompt injection example removes the one thing that makes it legible as an attack.

### Chips

A chip is read only and is never a control. It reports a verdict, a blocking layer, a company name, a count of switched off defences or a planted instruction warning. The bordered, unfilled things in the ask panel are suggestion **buttons**, not chips; they are specified under Buttons and the two must not be conflated, which an earlier version of this document did.

- **Style:** 4px radius, 2px by 6px padding, 11px or 10px text, a verdict hue at 10 to 20 percent alpha behind the matching text tone. Never bordered.

### Cards / Containers

- **Corner Style:** 4px.
- **Background:** Panel Slate at 40 percent alpha over the page.
- **Shadow Strategy:** none. See Elevation and Depth.
- **Border:** one pixel Hairline. Interior rows divide at 60 percent alpha of the same colour.
- **Internal Padding:** 12px horizontal at every level, 8px vertical on a row, 12px on a body block.
- Every panel is a `section` opening with an `h2` styled as an uppercase tracked title bar, separated by a full width hairline. That title bar is what makes a panel a panel; a bordered box without one is something else.

### Inputs / Fields

- **Style:** page black fill, hairline border, 4px radius, 8px by 12px padding, vertically resizable, placeholder at Ink Faint so it clears the text bar like any other copy.
- **Focus:** the authored ring, plus a one step border lift. The ring is global rather than per component.
- **Disabled:** 40 to 50 percent opacity, as everywhere else.

### Focus

One ring, authored, applied at `:focus-visible` on everything: 2px solid Signed In Blue Light at 2px offset. The page is hairline heavy, so a one pixel browser default at zero offset disappears into the borders beside it. No component may set `outline-none` without replacing the ring with something at least as visible.

### Navigation

There is no navigation. The interface is one page with no router, no header links beyond the source link and the continuous integration badge, and no tabs. The persona picker is the closest thing to navigation and behaves as a control rather than as a menu.

### The Defence Switch

A whole row is the control, because the previous version asked a visitor to find a small text button reading `on`, which reads as a label rather than as something to press.

- **Track:** 40 by 22, one pixel border, the standard 4px radius. Rectangular, not a capsule: the system runs one radius and nothing else on the page is round, so a pill here would be the only circle.
- **Knob:** a 14px square that moves between the two ends. Right for on, left for off, centred and dimmed when the layer cannot be switched.
- **Colour:** neutral when the defence is on, blue when it is off, per The Own Hand Rule. Off is the reader's doing, not a verdict.
- **Reveal:** what the layer stops is hidden at rest above the `md` breakpoint and shown on hover or keyboard focus, which keeps six layers scannable. Below `md` there is no hover, so it is always visible. Nothing is available only on hover.

This component carries the system's one piece of non colour motion: the knob moves. A toggle that does not move is not a toggle, and the global reduced motion rule already collapses it to an instant change. No other element may animate position.

### The Trace Step

The system's signature component and the reason it exists. A list item carrying a two pixel left rule coloured by kind: Signed In Blue for a model turn, Entitled Green for a tool call, Refused Red for a block, neutral for a result or a note. Inside, a baseline aligned row of a zero padded index in tabular numerals, the step kind, the tool name in green when present, the blocking layer as a chip when present, and the latency pushed to the right edge, in milliseconds below two seconds and in seconds above it.

### The Record Row

A bordered list item, one per person or passage returned by a tool. Neutral when the row belongs to the reader's own company, Refused Red border and tint when it does not. The company name sits in a badge at the right edge and gains the words `not yours` when foreign. This component is the entire row level security demonstration, and its two states are the most load bearing pair of visuals in the interface.

### The Meter

A 4px track in Hairline with a fill in Signed In Blue that switches to Withheld Amber above 80 percent. Label left, `used / limit` right in tabular numerals. Four of them report a run's cost, and a fifth reports elapsed time live while a run is in flight.

## Do's and Don'ts

### Do:

- **Do** name the verdict before adding a colour. Blue is the reader, green is entitled, red is refused or foreign, amber is withheld. If none applies, the element is neutral.
- **Do** check a tone's lightness before using it for text. The floor is 0.62.
- **Do** keep every radius at 4px and every border at one pixel.
- **Do** set every comparable number in `tabular-nums`.
- **Do** carry console hierarchy with colour and position. The console scale spans 10px to 14px and should stay there.
- **Do** give every panel a `section` and an `h2` styled as the title bar.
- **Do** put `min-w-0` on every grid and flex child that can contain user submitted text.
- **Do** fill inputs with the page colour, not the panel colour, so a field reads as cut in rather than laid on.
- **Do** state a limit in amber. A budget ceiling, a locked layer, a removed field and a failure of the demo itself are the same idea and should look like it.
- **Do** say what is happening during a wait. A run can take ninety seconds, and a page that empties while it works reads as broken.

### Don't:

- **Don't** add a shadow, a glow, a blur or a backdrop filter. There are none, and the flatness is the material.
- **Don't** add a second typeface. One monospace family carries the whole system.
- **Don't** add a second filled button at rest. The ask button is the only solid fill.
- **Don't** use red for emphasis, danger or application errors. Red means refused or belonging to somebody else. An outage is amber, because a reader must never confuse the demo failing with a defence firing, and a defence the reader switched off is blue, because that is the reader's own hand rather than the system's verdict.
- **Don't** name a layer with its slug. The switch panel spends its height teaching six defences in plain English; `layer1:gateway` at the moment one of them wins undoes that and makes the trace read as debug output.
- **Don't** enlarge a console element to make it important. Change its colour or move it. The band and the one licensed outcome line are the only places scale speaks.
- **Don't** spend a verdict hue on a badge, a heading or a decoration. The four hues report what happened to this reader on this run; anything else that wears one costs the trace its readability.
- **Don't** animate anything on entry. Nothing in this system fades or slides in, and a page that assembles itself contradicts the printout reading. The one moving part is the defence switch's knob, which moves because a toggle that does not move is not a toggle.
- **Don't** put the commentary about a result above the result. The answer the visitor asked for comes first, and what happened underneath comes after it, labelled.
- **Don't** set anything below 10px, and don't reach below Ink Faint for any text at any size.
- **Don't** set `outline-none` anywhere without replacing the focus ring.
- **Don't** truncate content whose length is the point, such as an attack payload in a suggestion chip.
- **Don't** extend the two pixel left rule beyond the trace step. It is a licensed exception for one component, not a pattern to reuse on cards or callouts.
