import { useEffect, useRef } from 'react'

// What was said before the latest answer. It scrolls inside its own box, so the
// safe and the newest answer stay on the screen however long it gets.
export default function Conversation({ turns, asked, you }) {
  const box = useRef(null)
  useEffect(() => {
    if (box.current) box.current.scrollTop = box.current.scrollHeight
  }, [turns, asked])

  if (turns.length === 0 && !asked) return null
  return (
    <div className="talk" ref={box} tabIndex={0} role="group" aria-label="Earlier in this conversation">
      {turns.map((turn, i) => (
        <div key={i}>
          <p><b>{you}:</b> {turn.question}</p>
          <p className="ai"><b>AI:</b> {turn.answer}</p>
        </div>
      ))}
      {asked && <p><b>{you}:</b> {asked}</p>}
    </div>
  )
}
