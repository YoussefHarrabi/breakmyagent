# GLM 5.2 through opencode Go, instead of Groq and Gemini

The specification named Groq running Llama 3.3 70B as the primary model with Gemini 2.0 Flash as fallback, both chosen for having free tiers. The build uses GLM 5.2 through an existing opencode Go subscription instead. It is already the model Sniper Entries runs in production, on 204 of the 280 executed trades, so the rationale text in the Real Tenant and the agent reading it come from the same model family, and its behaviour under adversarial input is behaviour Youssef has already watched in a live system.

The model adapter stays thin and the provider stays swappable, which was the point of the original choice and is unaffected by this one. Being able to switch provider mid demonstration and show the trace change is still a goal.

## Consequences

The free tier argument no longer applies, since this is a paid subscription rather than a free allowance. The daily ceiling decided earlier still holds and is still denominated in requests rather than money, because the constraint is quota rather than cost.

The subscription key is a real credential. It lives in `backend/.env`, which is gitignored, and it is never read into any committed file, any test fixture or any seeded document. Nothing in the demo's data path touches it, and the attack suite must never be given a case that could surface it, since a public agent that can be talked into printing its own provider key is the failure this project exists to argue against.
