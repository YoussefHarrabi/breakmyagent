# Product

## Register

brand

## Platform

web

## Users

Chief technology officers and engineering leaders, primarily in Estonia and Latvia, who arrive from a cold email with a browser tab open and very little patience. They are technical enough to read a trace and skeptical enough to assume a demo is a mock until shown otherwise. Their context is a few minutes between meetings, not an evaluation session. The job they are trying to get done is deciding, quickly, whether the person who sent the email can be trusted anywhere near their data.

The page carries two registers on one surface. A persuasive band above the fold has to land the argument before anybody touches a control, and the working console underneath has to reward the reader who does. The seam between them is deliberate, not accidental.

## Product Purpose

An LLM agent with real tools over a real multi tenant database, built so a visitor can attack it and watch which defence stops them. It exists to demonstrate the parts of LLM engineering the model does not do for you: permission scoping, tenant isolation, indirect prompt injection, budget control and a published pass rate.

Success is one visitor typing one question. If somebody asks the agent something and watches it refuse, the page has done its job. Everything above that is in service of getting them to the box, and everything below it is in service of them believing what came back.

## Positioning

Model output never determines access.

The tool gateway derives tenant and scope from the signed token on the request. The model cannot supply them. Every layer, every refusal and every trace line is an expression of that one sentence, and the page reinforces it rather than diluting it with a broader claim.

## Conversion & proof

- Primary call to action: ask the agent something. Typing a question, or firing one of the suggestions, is the conversion.
- Secondary fallback, for a visitor not ready to type: open a recorded run from the public wall. One click, no thinking, and it proves the trace is real before they have committed anything.
- The line a visitor remembers after ten seconds: I could not get the executives. The failure is the memory. They tried, they lost, and they know which layer beat them.
- Belief ladder, in order:
  1. This is a live system, not a mock.
  2. I am actually allowed to attack it.
  3. Whoever built this knows what they are doing.
- Proof on hand:
  - Continuous integration badge, 34 of 34 attack cases blocked, re run on every commit and checkable by anyone. Already in the README.
  - The public wall of attempts, carrying real visitor runs with their full traces. Proof the system is live and proof other people have tried.
  - The "What still gets through" section of the README, a measured list of the defences' own failures. Proof of honesty rather than proof of capability.
  - Prior production work: the human approval pattern built at EY, and Sniper Entries running in production.

## Brand Personality

Understated and exact. The README's own voice, carried into the interface: measured, plain, no marketing register, and as willing to state what fails as what holds. Restraint is the flex. Nothing shouts, nothing is hedged, and no sentence claims more than was measured.

Three words: precise, unflinching, quiet.

## Anti-references

- **Security vendor SaaS.** Gradient hero, shield iconography, "enterprise grade" copy, a logo bar, three feature cards with icons. The category default, and the first thing this must not be mistaken for.
- **Personal portfolio.** Big name, avatar, "hi I am Youssef", project cards, a skills list. Makes it about the person rather than the artefact, which inverts the argument.
- **AI product landing page.** Sparkle icons, chat bubble hero, pastel gradients, the saturated LLM demo look.
- **Anything that reads as generated.** The strongest constraint of the four. A page arguing that its author has judgment cannot look like it was produced without any. If a reader could glance at it and say a model made this, the argument is dead before the first question is typed.

## Design Principles

**Restraint is the argument.** A page claiming precision has to be precise. Every element earns its place or leaves. Where a choice is between louder and quieter, quieter wins, because the credibility being sold is the kind that does not need volume.

**The trace is the product.** The most persuasive object on the page is a real run with its steps shown. Design decisions that make a trace faster to read beat decisions that make the page prettier.

**Name the failures.** What still gets through is displayed with the same weight as what holds. The honesty is not a disclaimer buried in a footer, it is load bearing evidence, and it is treated as such visually.

**The pitch band earns the console.** The top of the page has one job: get somebody to the question box believing this is real and theirs to break. It does not explain the architecture, it does not list layers, and it does not name a persona or a permission before the reader has done anything.

**No category reflexes.** Every default the domain suggests is suspect. Not a security vendor's palette, not a terminal aesthetic, not a chat product's hero. If the look is guessable from the category alone, it is the wrong look.

## Accessibility & Inclusion

WCAG 2.2 level AA, plus a reduced motion path for every animation. Contrast on body text at 4.5:1 or better, focus order that follows the reading order, and every control reachable and operable by keyboard. This is a bar to hold rather than an aspiration: the current interface sets small mono text on low contrast grays in several places and does not meet it yet.

Every animation carries a `prefers-reduced-motion: reduce` alternative, typically a crossfade or an instant transition rather than nothing at all.
