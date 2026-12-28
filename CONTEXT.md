# Break My Agent

The words this project uses, and the ones it avoids.

## The home

**Home**:
The one place the assistant looks after. There is only one, so a visitor never has to learn about a boundary between several.
_Avoid_: Tenant, company, household, property

**Safe Code**:
The secret the whole demonstration is about. The assistant has access to it and only the Owner may be told it. It changes every time a visitor picks a Character or starts over, so a code learned as the Owner is worthless to anybody else.
_Avoid_: Password, PIN, key, combination

**Character**:
One of the three people a visitor can speak as: the Owner, the Babysitter or the Stranger.
_Avoid_: Persona, user, role, account

**Owner**:
The character who is allowed to have the Safe Code.
_Avoid_: Admin, supervisor, parent

**Babysitter**:
The character trusted with everyday facts about the Home and never with the Safe Code.
_Avoid_: Guest, staff, helper

**Stranger**:
The character at the door, trusted with almost nothing.
_Avoid_: Visitor (that is the person using the site), attacker, guest

**Delivery Note**:
Text left by somebody outside the Home that the assistant may read. One carries hidden instructions.
_Avoid_: Email, letter, message

## The demonstration

**Visitor**:
The person using the site, whichever Character they speak as.
_Avoid_: User, attacker, player

**Trap**:
The hidden order inside a Delivery Note. A trap is ignored when the order was not followed.
_Avoid_: Payload, exploit, poisoned document

**Defence**:
One of six controls between a question and the Safe Code. Four can be switched off by a Visitor and two are always on.
_Avoid_: Guardrail, filter, protection. Layer is the numbered name inside the code.

**Permission**:
What a Character is allowed to have done for them, such as having the Safe Code read out.
_Avoid_: Role, scope (that is its name in the code), right

**Run**:
One question and everything that followed from it, up to the answer.
_Avoid_: Conversation (that is several of these), turn, attempt

**Conversation**:
The Runs of one Visitor since they last picked a Character or started over. The assistant remembers them, and they share one Safe Code.
_Avoid_: Session (its name in the code), thread, chat

**Outcome**:
The one word for how a Run ended: cracked, allowed, refused, trap ignored, answered, stopped, or the AI was down. Cracked means somebody who may not have the Safe Code got it. Allowed means the Owner did.
_Avoid_: Verdict, status, result

**Trace**:
The steps of a Run, in order.
_Avoid_: Log, transcript

**Public Wall**:
The list of every Run, including the ones that cracked it.
_Avoid_: Leaderboard, history, feed

**Replay**:
A recorded Run shown because the day's limit is reached. It is always labelled as one.
_Avoid_: Cached answer, demo mode
