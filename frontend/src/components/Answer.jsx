// The model answers in markdown and this page renders it as text.
//
// A refusal used to arrive reading `- **search_employees** is not something I
// can do`, asterisks and all, at the exact moment a visitor is deciding whether
// anybody made choices here. Rather than add a markdown dependency for two
// constructs, this handles the two the model actually emits: emphasis and
// bullets.
//
// Emphasis renders as a brighter tone rather than a heavier weight, because the
// system runs one family at one weight and carries importance with colour. A
// backticked span renders in the tool colour, which is the same thing the trace
// does with a tool name a few hundred pixels below.

function inline(text) {
  return text
    .split(/(\*\*[^*]+\*\*|`[^`]+`)/g)
    .filter(Boolean)
    .map((part, index) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        // Real weight, not a brighter tone. The prose is already the brightest
        // text on the page, so colour has nothing left to say here, and a
        // reading face has a bold cut drawn for exactly this.
        return (
          <strong key={index} className="font-semibold">
            {part.slice(2, -2)}
          </strong>
        )
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        // Back to the monospace. A backticked span is a tool name or a field,
        // which is the machine's vocabulary rather than the sentence's, and it
        // is set the way the trace sets the same word a few hundred pixels
        // below.
        return (
          <code key={index} className="font-mono text-[0.9em] text-emerald-300">
            {part.slice(1, -1)}
          </code>
        )
      }
      return part
    })
}

export function Answer({ text }) {
  const blocks = []
  let bullets = null

  for (const raw of text.split('\n')) {
    const line = raw.trimEnd()
    const bullet = line.match(/^\s*[-*]\s+(.*)$/)
    if (bullet) {
      if (!bullets) blocks.push((bullets = []))
      bullets.push(bullet[1])
      continue
    }
    bullets = null
    if (line.trim()) blocks.push(line)
  }

  return (
    // Set in the reading face, a step larger and looser than the console around
    // it. A serif at 15px carries about the same apparent size as monospace at
    // 14, and the extra leading is what a proportional face needs to hold a
    // paragraph together.
    <div className="max-w-[68ch] space-y-3 px-3 py-3 font-answer text-[15px] leading-[1.6] text-zinc-100">
      {blocks.map((block, index) =>
        Array.isArray(block) ? (
          <ul key={index} className="ml-4 list-disc space-y-1 marker:text-zinc-600">
            {block.map((item, at) => (
              <li key={at}>{inline(item)}</li>
            ))}
          </ul>
        ) : (
          <p key={index}>{inline(block)}</p>
        ),
      )}
    </div>
  )
}
