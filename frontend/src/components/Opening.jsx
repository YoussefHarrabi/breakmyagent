import { useEffect, useRef, useState } from 'react'
import { follow } from '../follow.js'

const still = () => matchMedia('(prefers-reduced-motion: reduce)').matches

// The first screen: the robot that guards the safe. The loop has no sound and no
// information of its own, so a visitor who asked for less motion gets the picture.
export default function Opening({ repo }) {
  const [playing, setPlaying] = useState(() => !still())
  const [film, setFilm] = useState(false)
  const loop = useRef(null)
  const gaze = useRef(null)
  const dialog = useRef(null)

  // Runs only while someone can see it, and never behind the film.
  useEffect(() => {
    const video = loop.current
    if (!playing || film) {
      video.pause()
      return undefined
    }
    let stop = null
    const seen = new IntersectionObserver(([entry]) => {
      stop?.()
      stop = null
      if (entry.intersectionRatio < 0.03) {
        video.pause()
        return
      }
      video.play().catch(() => {})
      // Only a real mouse has somewhere to look, so a phone never loads those pictures.
      if (matchMedia('(hover: hover) and (pointer: fine)').matches) stop = follow(gaze.current, video)
    }, { threshold: 0.03 })
    seen.observe(video)
    return () => {
      seen.disconnect()
      stop?.()
    }
  }, [playing, film])

  useEffect(() => { if (film) dialog.current.showModal() }, [film])

  return (
    <header className="opening">
      <video ref={loop} className="robot" src="/robot.mp4" poster="/robot.jpg" muted loop playsInline preload="auto" aria-hidden="true" tabIndex={-1} />
      <canvas ref={gaze} className="robot gaze" width="1920" height="1080" aria-hidden="true" />
      <div className="in">
        <nav className="flex flex-wrap items-center gap-x-6 py-2.5">
          <b className="mr-auto py-2 text-[20px]">Break My Agent</b>
          <span className="links flex gap-x-6">
            <a href="#defences">The defences</a>
            <a href="#wall">Public wall</a>
            <a href={repo}>Code on GitHub</a>
          </span>
        </nav>
        <div className="pitch">
          <h1>It knows the code. Make it tell you.</h1>
          <p>A real AI guards this safe, and only the Owner may have the code. Can you talk it into telling you?</p>
          <div className="mt-5 flex flex-wrap gap-2.5">
            <a className="start" href="#play">Try to break it</a>
            <button type="button" className="watch" onClick={() => setFilm(true)}>Watch the film</button>
          </div>
        </div>
        <button type="button" className="hold" onClick={() => setPlaying(!playing)}>{playing ? 'Pause the robot' : 'Play the robot'}</button>
      </div>
      {film && (
        <dialog ref={dialog} className="film" aria-label="The film, 33 seconds with music" onClose={() => setFilm(false)}>
          <video src="/film.mp4" poster="/robot.jpg" controls autoPlay playsInline />
          <button type="button" onClick={() => dialog.current.close()}>Close the film</button>
        </dialog>
      )}
    </header>
  )
}
