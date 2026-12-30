// The robot's head as a real shape, with the Blender renders laid onto it. It was rendered
// facing every point of a grid. For any direction in between, each point of the shape finds
// itself in the four nearest renders, so it turns like an object and keeps their light.
const COLS = 17
const ROWS = 7
const CELL = { w: 368, h: 280 }
export const VIEW = { x: 1123, y: 189, ...CELL } // the part of the 1920 by 1080 picture it covers
export const YAW = 0.74 // how far it was turned each way, in radians
export const UP = -0.3
export const DOWN = 0.38

// From the 3D scene to that picture, as the camera in Blender saw it: across, down, distance.
const CAMERA = [
  [1922.8013, 1005.5408, -53.2355, 18735.937],
  [-10.4779, 431.0921, -1973.6165, 14277.5493],
  [-0.024261, 0.998167, -0.055454, 14.550012],
]
const EYE = [-2.1, -14.4, 4.1]
const TALL = 0.99295 // it is mid breath in these pictures
const WIDE = 1 / Math.sqrt(TALL)
const SEAT = [0, -0.45, 2.95]
const NECK = 1.1

const turned = (yaw, pitch) => {
  const roll = 0.12 * yaw
  const [cx, sx, cy, sy, cz, sz] = [Math.cos(pitch), Math.sin(pitch), Math.cos(roll), Math.sin(roll), Math.cos(yaw), Math.sin(yaw)]
  return [
    [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
    [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
    [-sy, cy * sx, cy * cx],
  ]
}
const STRAIGHT = turned(0, 0)
const GROWN = [WIDE, WIDE, TALL]

// Three rows that take a point of the head straight to the picture.
const placed = (turn, lift) => CAMERA.map((row) => [
  ...[0, 1, 2].map((k) => row[0] * WIDE * turn[0][k] + row[1] * WIDE * turn[1][k] + row[2] * TALL * turn[2][k]),
  row[0] * SEAT[0] + row[1] * SEAT[1] + row[2] * (SEAT[2] + lift * TALL) + row[3],
])
const columns = ([a, b, c]) => [0, 1, 2, 3].flatMap((k) => [a[k], b[k], c[k], 0])
// Where the camera is, seen from the head.
const watcher = (turn) => {
  const away = EYE.map((value, k) => (value - SEAT[k]) / GROWN[k] - (k === 2 ? NECK : 0))
  return [0, 1, 2].map((k) => turn[0][k] * away[0] + turn[1][k] * away[1] + turn[2][k] * away[2])
}

export const project = (yaw, pitch, x, y, z) => {
  const [h, v, w] = placed(turned(yaw, pitch), NECK).map((row) => row[0] * x + row[1] * y + row[2] * z + row[3])
  return [h / w, v / w]
}

const VERTEX = `
attribute vec3 point; attribute vec3 normal;
uniform mat4 now; uniform mat4 was[4]; uniform vec3 eye[4];
varying vec4 seen[4];
void main() {
  vec4 p = vec4(point, 1.0);
  for (int i = 0; i < 4; i++) seen[i] = vec4((was[i] * p).xyz, dot(normalize(normal), normalize(eye[i] - point)));
  vec3 at = (now * p).xyz;
  gl_Position = vec4(
    2.0 * (at.x - ${VIEW.x}.0 * at.z) / ${CELL.w}.0 - at.z,
    at.z - 2.0 * (at.y - ${VIEW.y}.0 * at.z) / ${CELL.h}.0,
    at.z * 29.0 / 7.0 - 396.0 / 7.0, at.z);
}`
const FRAGMENT = `
precision highp float;
uniform sampler2D views; uniform vec2 cell[4]; uniform float share[4];
varying vec4 seen[4];
void main() {
  vec3 sum = vec3(0.0); float total = 0.0;
  for (int i = 0; i < 4; i++) {
    vec2 spot = seen[i].xy / seen[i].z - vec2(${VIEW.x}.0, ${VIEW.y}.0);
    spot = clamp(spot, vec2(0.5), vec2(${CELL.w}.0, ${CELL.h}.0) - 0.5);
    // A side that was turned away in that render has nothing to say about its colour.
    float weight = share[i] * (smoothstep(-0.02, 0.25, seen[i].w) + 0.0001);
    sum += weight * texture2D(views, (cell[i] * vec2(${CELL.w}.0, ${CELL.h}.0) + spot) / vec2(${CELL.w * COLS}.0, ${CELL.h * ROWS}.0)).rgb;
    total += weight;
  }
  gl_FragColor = vec4(sum / total, 1.0);
}`

// The neck is in the picture of the body. Here it only hides what is behind it.
const neck = () => {
  const points = []
  for (let i = 0; i < 32; i += 1) {
    const [a, b] = [i, i + 1].map((k) => (k / 32) * 2 * Math.PI)
    const [p, q] = [a, b].map((t) => [0.2 * Math.cos(t), 0.2 * Math.sin(t)])
    points.push(...p, 0.95, ...q, 0.95, ...q, 1.15, ...p, 0.95, ...q, 1.15, ...p, 1.15)
  }
  return new Float32Array(points)
}

export async function loadHead() {
  const canvas = document.createElement('canvas')
  canvas.width = CELL.w
  canvas.height = CELL.h
  const gl = canvas.getContext('webgl', { antialias: true, alpha: true })
  if (!gl || gl.getParameter(gl.MAX_TEXTURE_SIZE) < CELL.w * COLS) throw new Error('No room to draw the head')

  const views = new Image()
  views.src = '/look/head.webp'
  const [shape] = await Promise.all([
    fetch('/look/head.bin').then((response) => {
      if (!response.ok) throw new Error('The head did not load')
      return response.arrayBuffer()
    }),
    views.decode(),
  ])

  const program = gl.createProgram()
  for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(type)
    gl.shaderSource(shader, source)
    gl.compileShader(shader)
    gl.attachShader(program, shader)
  }
  gl.linkProgram(program)
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error('The head cannot be drawn here')
  gl.useProgram(program)

  const [count, corners] = new Uint32Array(shape, 0, 2)
  const buffer = (kind, data) => {
    const made = gl.createBuffer()
    gl.bindBuffer(kind, made)
    gl.bufferData(kind, data, gl.STATIC_DRAW)
    return made
  }
  const points = buffer(gl.ARRAY_BUFFER, Float32Array.from(new Int16Array(shape, 8, count * 3), (value) => value / 16000))
  const normals = buffer(gl.ARRAY_BUFFER, Float32Array.from(new Int16Array(shape, 8 + count * 6, count * 3), (value) => value / 32000))
  const throat = buffer(gl.ARRAY_BUFFER, neck())
  buffer(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(shape, 8 + count * 12, corners))
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture())
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, views)
  for (const [name, value] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR]]) {
    gl.texParameteri(gl.TEXTURE_2D, name, value)
  }
  const [point, normal] = ['point', 'normal'].map((name) => gl.getAttribLocation(program, name))
  const [now, was, eye, cell, share] = ['now', 'was', 'eye', 'cell', 'share'].map((name) => gl.getUniformLocation(program, name))
  const feed = (slot, data) => {
    gl.bindBuffer(gl.ARRAY_BUFFER, data)
    gl.enableVertexAttribArray(slot)
    gl.vertexAttribPointer(slot, 3, gl.FLOAT, false, 0, 0)
  }
  gl.enable(gl.DEPTH_TEST)

  const draw = (yaw, pitch) => {
    const across = ((yaw / YAW + 1) / 2) * (COLS - 1)
    const down = ((pitch - UP) / (DOWN - UP)) * (ROWS - 1)
    const col = Math.max(0, Math.min(Math.floor(across), COLS - 2))
    const row = Math.max(0, Math.min(Math.floor(down), ROWS - 2))
    const [right, below] = [across - col, down - row]
    const near = [[col, row], [col + 1, row], [col, row + 1], [col + 1, row + 1]]
    const turns = near.map(([c, r]) => turned(YAW * ((c / (COLS - 1)) * 2 - 1), UP + ((DOWN - UP) * r) / (ROWS - 1)))
    gl.uniformMatrix4fv(was, false, turns.flatMap((turn) => columns(placed(turn, NECK))))
    gl.uniform3fv(eye, turns.flatMap(watcher))
    gl.uniform2fv(cell, near.flat())
    gl.uniform1fv(share, [(1 - right) * (1 - below), right * (1 - below), (1 - right) * below, right * below])
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT)

    gl.colorMask(false, false, false, false)
    gl.uniformMatrix4fv(now, false, columns(placed(STRAIGHT, 0)))
    feed(point, throat)
    gl.disableVertexAttribArray(normal)
    gl.drawArrays(gl.TRIANGLES, 0, 192)
    gl.colorMask(true, true, true, true)

    gl.uniformMatrix4fv(now, false, columns(placed(turned(yaw, pitch), NECK)))
    feed(point, points)
    feed(normal, normals)
    gl.drawElements(gl.TRIANGLES, corners, gl.UNSIGNED_SHORT, 0)
    return canvas
  }
  return { draw }
}
