import { DOWN, UP, VIEW, YAW, loadHead, project } from './head.js'

// The robot looks at the mouse. A still picture of its body covers the loop, which waits
// underneath, and the head is drawn over it, turned to wherever the pointer is.
const FACE = { x: 1290, y: 325 } // the middle of its face in the 1920 by 1080 picture
const AHEAD = { yaw: 0, pitch: 0 }
const IDLE = 5000
const BLINK = 170

const clamp = (value, low, high) => Math.min(high, Math.max(low, value))

let pictures = null // fetched once, however often the opening comes back into view
const fetchPictures = () => {
  const body = new Image()
  body.src = '/look/body.webp'
  pictures ??= Promise.all([loadHead(), body.decode().then(() => body)])
  return pictures
}

// The moments of the loop when both hands are down, and which way the head is turned then.
const pose = (time) => {
  if (time >= 1.05 && time <= 1.6) return { ...AHEAD }
  if (time >= 2.4 && time <= 2.85) return { yaw: -0.5, pitch: 0 }
  return null
}

// Each eye is a flattened ball: a few slices of it, one over the other, give its outline.
const eyes = (pen, { yaw, pitch }, open) => {
  const across = (0.13 * yaw) / YAW
  const along = -0.16 * pitch
  pen.fillStyle = '#ffc83d'
  for (const [cx, cz, rx, rz] of [
    [across - 0.34, 0.7 + along, 0.13, 0.169 * open],
    [across + 0.34, 0.7 + along, 0.13, 0.169 * open],
    [across * 0.8, 0.4 + along * 0.6, 0.05, 0.05],
  ]) {
    for (const slice of [0, 0.45, 0.9]) {
      const size = Math.cos(slice)
      pen.beginPath()
      for (let i = 0; i < 40; i += 1) {
        const a = (i / 40) * 2 * Math.PI
        pen.lineTo(...project(yaw, pitch, cx + rx * size * Math.cos(a), -0.665 - 0.22 * rx * Math.sin(slice), cz + rz * size * Math.sin(a)))
      }
      pen.fill()
    }
  }
}

export function follow(canvas, video) {
  const pen = canvas.getContext('2d')
  let target = { ...AHEAD }
  let at = null // where it looks now, or null while the loop plays
  let head = null
  let body = null
  let frame = 0
  let moved = 0
  let before = 0
  let blink = 0
  let drawn = false // already painted where it looks now
  let stopped = false

  fetchPictures()
    .then((ready) => { [head, body] = ready })
    .catch(() => {}) // without them the loop simply goes on

  const draw = (open) => {
    const area = [VIEW.x, VIEW.y, VIEW.w, VIEW.h]
    pen.drawImage(body, ...area, ...area)
    pen.drawImage(head.draw(at.yaw, at.pitch), VIEW.x, VIEW.y)
    eyes(pen, at, open)
  }

  const leave = () => {
    at = null
    video.currentTime = 1.2
    video.playbackRate = 1
    video.play().catch(() => {})
    canvas.style.opacity = 0
  }

  const step = (now) => {
    frame = 0
    if (stopped) return
    const passed = Math.min(now - before, 50)
    before = now
    const idle = now - moved > IDLE
    if (!at) {
      if (idle) {
        video.playbackRate = 1
        return
      }
      const start = pose(video.currentTime)
      if (!start) {
        video.playbackRate = 5 // hurry the hands down
        frame = requestAnimationFrame(step)
        return
      }
      at = start
      drawn = false
      blink = now + 1200
      video.pause()
      pen.drawImage(body, 0, 0)
      canvas.style.opacity = 1
    }
    const goal = idle ? AHEAD : target
    const pull = 1 - Math.exp(-passed / 65)
    for (const way of ['yaw', 'pitch']) {
      at[way] += (goal[way] - at[way]) * pull
      if (Math.abs(goal[way] - at[way]) < 0.0004) at[way] = goal[way]
    }
    const settled = at.yaw === goal.yaw && at.pitch === goal.pitch
    if (now > blink + BLINK) blink = now + 1800 + Math.random() * 2600
    const shut = now > blink ? Math.sin((Math.PI * (now - blink)) / BLINK) : 0
    if (!settled || !drawn) draw(1 - 0.93 * shut)
    drawn = settled && !shut
    if (idle && settled) leave()
    else frame = requestAnimationFrame(step)
  }

  const move = (event) => {
    if (event.pointerType === 'touch' || !head) return
    // The picture covers its box, so part of it can be cut off on either side.
    const box = canvas.getBoundingClientRect()
    const scale = Math.max(box.width / canvas.width, box.height / canvas.height)
    const [px, py] = getComputedStyle(canvas).objectPosition.split(' ').map((part) => parseFloat(part) / 100)
    const x = event.clientX - box.left - (box.width - canvas.width * scale) * px - FACE.x * scale
    const y = event.clientY - box.top - (box.height - canvas.height * scale) * py - FACE.y * scale
    const depth = 620 * scale
    target = { yaw: clamp(Math.atan2(x, depth), -YAW, YAW), pitch: clamp(Math.atan2(y, depth) * 0.75, UP, DOWN) }
    moved = performance.now()
    if (!frame) {
      before = moved
      frame = requestAnimationFrame(step)
    }
  }

  window.addEventListener('pointermove', move, { passive: true })
  return () => {
    stopped = true
    cancelAnimationFrame(frame)
    window.removeEventListener('pointermove', move)
    video.playbackRate = 1
    if (at) video.currentTime = 1.2
    canvas.style.opacity = 0
  }
}
