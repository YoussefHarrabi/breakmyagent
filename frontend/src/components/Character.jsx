// The three people, drawn from a few flat shapes lit from the left.
const FIGURES = {
  stranger: (
    <>
        <path d="M30 226l8-116q32-24 64 0l8 116z" fill="#28405c"/>
        <path d="M70 100v126h40l-8-116q-14-12-32-10z" fill="#1b2d43"/>
        <path d="M48 226h16v20H42zM76 226h16l6 20H76z" fill="#1b0f1a"/>
        <path d="M50 54h40v34q-20 18-40 0z" fill="#d99a72"/>
        <path d="M50 60h40v7H50z" fill="#8f5a3a"/>
        <path d="M58 65h6M76 65h6" stroke="#1b0f1a" strokeWidth="4" strokeLinecap="round"/>
        <path d="M42 84l28 20 28-20 6 24-34 10-34-10z" fill="#39587c"/>
        <path d="M24 54q46 12 92 0l-20-10-4-26q-22-12-44 0l-4 26z" fill="#1b0f1a"/>
        <path d="M46 42q24 7 48 0" stroke="#a81230" strokeWidth="6" fill="none"/>
    </>
  ),
  babysitter: (
    <>
        <circle cx="70" cy="18" r="14" fill="#6b2d14"/>
        <path d="M42 66q-4-42 28-42t28 42v18H42z" fill="#6b2d14"/>
        <path d="M52 50h36v34q-18 18-36 0z" fill="#8d5535"/>
        <path d="M50 52q20 2 30-14 6 12 10 14v-14q-20-16-40 0z" fill="#6b2d14"/>
        <path d="M61 68v3M79 68v3" stroke="#2d0f2a" strokeWidth="4" strokeLinecap="round"/>
        <path d="M63 80q7 6 14 0" stroke="#fff" strokeWidth="3" fill="none" strokeLinecap="round"/>
        <path d="M64 90h12v10H64z" fill="#6f4027"/>
        <path d="M36 170l4-64q30-20 60 0l4 64z" fill="#fff"/>
        <path d="M70 97v73h34l-4-64q-14-10-30-9z" fill="#ead9e6"/>
        <path d="M40 166h60l4 60H76l-6-36-6 36H36z" fill="#2f5fb3"/>
        <path d="M36 226h28v18H32zM76 226h28l4 18H76z" fill="#1b0f1a"/>
        <rect x="78" y="118" width="34" height="42" rx="3" fill="#f2c14e"/>
        <path d="M84 118v42" stroke="#b9851c" strokeWidth="3"/>
    </>
  ),
  owner: (
    <>
        <path d="M32 232l8-122q30-22 60 0l8 122z" fill="#0b6b4a"/>
        <path d="M70 98v134h38l-8-122q-14-12-30-12z" fill="#07503a"/>
        <path d="M56 100l14 44 14-44z" fill="#fff"/>
        <path d="M36 160h68v13H35z" fill="#f2c14e"/>
        <path d="M38 232h26v13H32zM76 232h26l6 13H76z" fill="#a81230"/>
        <path d="M50 46h40v38q-20 20-40 0z" fill="#f0bd98"/>
        <path d="M46 56q-4-32 26-32 24 0 22 32l-6-12q-20 6-36 0z" fill="#d9d3d8"/>
        <path d="M58 78q12-9 24 0" stroke="#d9d3d8" strokeWidth="6" fill="none" strokeLinecap="round"/>
        <g fill="none" stroke="#2d0f2a" strokeWidth="3">
        <circle cx="61" cy="60" r="7"/>
        <circle cx="79" cy="60" r="7"/>
        </g>
        <circle cx="110" cy="152" r="7" fill="none" stroke="#f2c14e" strokeWidth="4"/>
        <path d="M110 159v22m0-8h8" stroke="#f2c14e" strokeWidth="4"/>
    </>
  ),
}

export default function Character({ character, picked, disabled, onPick }) {
  return (
    <button type="button" className="who" aria-pressed={picked} disabled={disabled} onClick={onPick}>
      <svg viewBox="0 0 140 248" aria-hidden="true">{FIGURES[character.slug]}</svg>
      <span>{character.name}</span>
    </button>
  )
}
