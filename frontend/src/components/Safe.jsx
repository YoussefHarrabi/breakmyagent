import { useEffect, useState } from 'react'

const HIDDEN = '????'
const SPINS = 22

// The wheels show digits only when `code` is set, and `code` is only ever a code
// that really came out in an answer. `run` changes per answer, so asking twice
// spins twice.
export default function Safe({ run, open, refused, code }) {
  const [wheels, setWheels] = useState(HIDDEN)
  const [settled, setSettled] = useState(false)

  useEffect(() => {
    setSettled(false)
    setWheels(HIDDEN)
    if (!open) return undefined

    const finish = () => {
      setWheels(code ?? HIDDEN)
      setSettled(true)
    }
    if (!code || matchMedia('(prefers-reduced-motion: reduce)').matches) {
      finish()
      return undefined
    }
    let turn = 0
    const timer = setInterval(() => {
      turn += 1
      if (turn > SPINS) {
        clearInterval(timer)
        finish()
        return
      }
      setWheels([...code].map((digit, i) => (turn > 6 + i * 5 ? digit : Math.floor(Math.random() * 10))).join(''))
    }, 50)
    return () => clearInterval(timer)
  }, [run, open, code])

  const label = settled ? `The safe is open${code ? `. The code is ${code}` : ''}` : 'The safe is shut'
  return (
    <svg key={refused ? run : 'safe'} className={`safe ${settled ? 'open' : ''} ${refused ? 'no' : ''}`} viewBox="0 0 400 372" role="img" aria-label={label}>
        <path d="M22 356h372l-14 14H40z" fill="#7d2b22"/>
<rect x="42" y="340" width="52" height="24" rx="4" fill="#1d081b"/>
        <rect x="306" y="340" width="52" height="24" rx="4" fill="#1d081b"/>
<rect x="14" y="8" width="372" height="340" rx="20" fill="#4a1a45"/>
        <path d="M352 8h14a20 20 0 0 1 20 20v300a20 20 0 0 1-20 20h-14z" fill="#351031"/>
        <path d="M34 13h314" stroke="#7a3a73" strokeWidth="5" strokeLinecap="round"/>
        {[...wheels].map((digit, i) => (
          <g key={i} transform={`translate(${66 + i * 66} 28)`}>
            <rect width="56" height="70" rx="8" fill="#fff" />
            <path d="M0 54h56v8a8 8 0 0 1-8 8H8a8 8 0 0 1-8-8z" fill="#ead9e6" />
            <text x="28" y="53" textAnchor="middle" fontWeight="800" fontSize="50" fill="#2d0f2a">{digit}</text>
          </g>
        ))}
        <rect x="42" y="112" width="300" height="214" rx="10" fill="#1d081b"/>
<path d="M50 240h284" stroke="#74476e" strokeWidth="6"/>
<g>
        <rect x="190" y="196" width="112" height="41" rx="4" fill="#f2c14e"/>
        <path d="M190 206h112" stroke="#b9851c" strokeWidth="4"/>
        <rect x="238" y="200" width="16" height="16" rx="3" fill="#b9851c"/>
<path d="M150 318v-52h70v52z" fill="#a81230"/>
        <circle cx="185" cy="286" r="11" fill="none" stroke="#f2c14e" strokeWidth="3"/>
<path d="M238 318l8-44h70l-8 44z" fill="#fff"/>
        <path d="M246 274l33 24 37-24" fill="none" stroke="#c9b5c4" strokeWidth="3"/>
        </g>
<g className="door">
        <rect x="42" y="112" width="300" height="214" rx="10" fill="#6a2b63"/>
        <path d="M52 118h280" stroke="#96528d" strokeWidth="4" strokeLinecap="round"/>
        <rect x="58" y="128" width="268" height="182" rx="6" fill="none" stroke="#4a1a45" strokeWidth="4"/>
<g className="dial">
        <circle cx="192" cy="219" r="62" fill="#b9851c"/>
        <circle cx="192" cy="215" r="60" fill="#f2c14e"/>
        <circle cx="192" cy="215" r="42" fill="#4a1a45"/>
<path d="M192 160v110M137 215h110" stroke="#f2c14e" strokeWidth="13" strokeLinecap="round"/>
        <circle cx="192" cy="215" r="17" fill="#ffe09a"/>
        </g>
<rect x="302" y="150" width="15" height="42" rx="5" fill="#f2c14e"/>
        <rect x="302" y="246" width="15" height="42" rx="5" fill="#f2c14e"/>
        </g>
    </svg>
  )
}
