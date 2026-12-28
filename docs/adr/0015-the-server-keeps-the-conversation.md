# 0015: The server keeps the conversation, and forgets on purpose

**Status:** accepted
**Date:** 2026-12-28

Every question used to start clean. A visitor wants to push back after a refusal, so the assistant now remembers the conversation. The history is read from the recorded runs of the session and never taken from the request, because a page that sends its own history can claim the assistant already agreed.

Two things are left out on purpose. Turns asked with weaker defences than the current ones are not remembered, so a code that came out while a defence was off cannot be repeated once it is on. And the assistant sees which tools it called but not what they returned, so each look at the code passes the permission check and the database again. Showing it nothing about the earlier calls was tried first, and it answered follow ups from memory with digits it had made up.

## Consequences

The last check has to read the whole conversation, because a code can now be handed over one digit per message. It stops the last digit and not the first three.

Each question costs more, since the last ten turns are sent again. The daily limit is unchanged and the hourly limit went from 20 to 40 questions.
