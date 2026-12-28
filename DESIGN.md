# Design System: Break My Agent

## Overview

One room. A coral wall, a red floor, a plum safe with a brass dial, and three people drawn from flat shapes. The page is a scene first and a tool second. Everything below the scene is quiet so that the safe stays the loudest thing.

## Colors

| Name | Value | Used for |
|---|---|---|
| wall | `#ffab98` | The page, the wall of the room |
| floor | `#c9503f` | The floor, behind the question box |
| ink | `#2d0f2a` | Text, main buttons, the defences section |
| plum | `#4a1a45` | The safe |
| brass | `#f2c14e` | The dial, switches that are on |
| refused | `#a81230` | Refusals, the trap in a note |
| out | `#0b6b4a` | The code came out |
| blush | `#ffe2da` | Suggested questions |
| note | `#fff3c4` | Delivery notes |
| lilac, mauve | `#f3d9e6`, `#74476e` | Secondary text and lines on ink |

Text on coral and on white is always ink, never grey. Nothing is written straight on the floor colour. Colour never carries meaning alone: the words say it too.

## Typography

Gabarito for everything, served with the page. Headlines at weight 800, body at 17 pixels, nothing below 14.

## Layout

The safe is centred and as wide as 400 pixels, with the Stranger and the Babysitter to its left and the Owner alone to its right. On a phone the safe goes on top and the three stand in a row below it. The question box follows, never wider than 860 pixels. The result appears inside that box above the question, and the page scrolls to the scene so the safe is in view when it moves.

## Components

- **Character**: a drawing and a name. The picked one is slightly larger with a dark label.
- **Safe**: four wheels, a door and a dial. It opens when the code came out, shakes when refused, and otherwise stays still.
- **Conversation**: what was said before, in its own pale box that scrolls, so the safe and the newest answer stay in view.
- **Main button**: ink, white text, at most one after an answer.
- **Suggestion**: blush, asks at once.
- **Note**: yellow paper. The trap takes the full width with its hidden text in a red band.
- **Switch**: brass and "On", or mauve and "Off". The word is always there.
- **Wall row**: who, what they asked, how it ended.

## Motion

Only the safe moves by itself: the wheels spin for about a second, the door swings, a refusal shakes. With reduced motion everything jumps to its end state.

## Do not

- Do not add cards, shadows or gradients. The paper edge under a note is the only shadow.
- Do not show digits that did not come out of an answer.
- Do not use a technical name where a plain one exists.
