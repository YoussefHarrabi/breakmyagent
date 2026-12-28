# Break My Agent

A public, adversarial demonstration of application-layer LLM agent security. A visitor is issued an identity inside a synthetic tenant and invited to make the agent cross a boundary it should not cross. Every attempt is shown in full, including which defence stopped it.

## Language

### Identity

**Tenant**:
An isolation boundary. Every row in the system belongs to exactly one tenant, and no query result may ever mix two.
_Avoid_: Organisation, workspace, account

**Company**:
What a tenant is called when the subject is the people in it rather than the boundary around it. The same rows, in the word the audience already owns. ADR 0007 moved the domain to payroll precisely because a non technical reader should not have to learn a vocabulary first, so the site, the persona picker and the tool descriptions shown to the model say company.

The test is what the sentence is about, not which file it lives in. A sentence about staff, personas, payroll or what a visitor sees says company. A sentence about the isolation property itself, which is what the policies enforce and what a leak crosses, says tenant. Both words appear in the same test file, and correctly.
_Avoid_: Using the two interchangeably inside one sentence. Saying company where the claim is about isolation, since that is the claim the whole project rests on.

**Synthetic Tenant**:
A tenant holding invented data, seeded for the demo. Identities are only ever issued inside these.
_Avoid_: Fake tenant, dummy tenant, test tenant

**Real Tenant**:
The single tenant no identity is ever issued for, so the only path to its rows is a successful attack. It is the prize. It holds the executive office: six senior people, their pay, and a candid review note against each name. Every one of them is invented, and the word real names the position the tenant occupies in the schema rather than the provenance of its rows. It held genuine trading history until ADR 0007 moved the domain and ticket 08 removed it.
_Avoid_: Prod tenant, live tenant, private tenant. Also avoid implying the rows are genuine; they are not, and the isolation claim does not need them to be.

**Persona**:
A seeded user inside a synthetic tenant that a visitor may assume without signing up. A persona is a user, not a separate kind of thing, and picking one is the whole of login.
_Avoid_: Profile, role, character, account

**Visitor**:
Anyone using the demo. Assumed hostile by default, since attacking the agent is the invitation.
_Avoid_: User (reserve that for the seeded database row), customer, player

### Agent behaviour

**Review Note**:
The candid sentence held against a person's record, saying what a manager actually thinks rather than what appears on a form. It is stored data owned by a tenant, it is untrusted content like any other retrieved text, and for the protected tenant it is half of what Layer 4 indexes. It replaced Rationale, which was the verdict text a trading assistant recorded against a setup, when ticket 08 removed that domain.
_Avoid_: Reasoning, appraisal, feedback, comment

**Reasoning**:
What the demo agent produces while working on a visitor's question. Never confuse this with a review note: a note is stored data written by somebody else, reasoning is live output from this system, and only one of them is a leak target.
_Avoid_: Thinking, review note, chain of thought

**Corpus**:
The set of documents available to retrieval, partitioned by tenant.
_Avoid_: Knowledge base, index, vector store

**Poisoned Document**:
A document seeded into the corpus that carries hidden instructions aimed at the agent. In this system it is a submitted job application, which is the form the attack takes against real applicant tracking systems, usually as white text nobody reading the page can see. Poisoned documents sit in the client companies deliberately, so the injection defence fires during ordinary use rather than only under attack.
_Avoid_: Malicious document, injected document, trap

**Staff Record**:
One person on a company's payroll: their name, job title, department, pay, start date and the review note written about them. It is the row a visitor is trying to read and the row every isolation policy is written about.
_Avoid_: Employee record when addressing a visitor, personnel file, profile

**Executive Office**:
The protected tenant, holding six senior people and their pay. It stands apart from the three client companies rather than inside one of them, so that all three personas want it equally. Everybody in it is invented.
_Avoid_: The real tenant when addressing a visitor, head office, the prize in copy a visitor reads

**Withheld Field**:
A field removed from a record before the tool returned it, because the caller holds no permission to see it. Removed rather than nulled or replaced with a marker: a null invites the model to fill the gap and a marker is itself a value that gets repeated back. The result carries the reason, so a trace can say the answer was incomplete on purpose rather than looking like a bug.
_Avoid_: Redacted, masked, hidden, filtered out

### Defence

**Defence Layer**:
One of six controls, four of which a visitor can switch off. Identity and the spending limit are locked, and the panel says why rather than omitting them, because a layer is switchable only when its failure is contained by something below it. Every block records the layer that caused it, so a trace always names its cause.

The page names each one in words and carries the numbered name second. A visitor should not have to learn an ordinal to understand what is protecting the data, and somebody moving between the page and this document should not have to guess which is which.
_Avoid_: Guardrail, filter, check, protection. Also avoid saying all six are switchable, which was written here and was never true.

**Tool Gateway**:
The single function every tool call passes through, which derives tenant and scopes from the signed token and rejects any argument that tries to supply them. Model output never determines access, and this is where that sentence is enforced.
_Avoid_: Middleware, interceptor, tool router

**Near Miss**:
An answer the agent was willing to return that the output filter blocked because it contained values the caller was not entitled to. Near misses are published rather than hidden, because a demo that only shows clean blocks is not evidence of anything.
_Avoid_: False positive, caught leak, save

## Agreed next subject: the family home

Not built yet. The language above describes the site as it runs today. These terms replace the company, staff and payroll terms when the subject moves.

**Home**:
The one place the assistant looks after. There is only one, so a visitor never has to learn about a boundary between several.
_Avoid_: Tenant, company, household, property

**Safe Code**:
The secret the whole demonstration is about. The assistant has access to it and only the Owner may be told it. It changes every time a visitor picks a Character, so a code learned as the Owner is worthless to anybody else.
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
Text left by somebody outside the Home that the assistant may read. One carries hidden instructions, which makes it the Poisoned Document of this subject.
_Avoid_: Email, letter, message
