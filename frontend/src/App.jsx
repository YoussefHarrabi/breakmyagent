import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api.js'
import { FOLLOW_UPS, LAYER_ID, SUGGESTIONS, isAboutTheSafe } from './words.js'
import Character from './components/Character.jsx'
import Conversation from './components/Conversation.jsx'
import Defences from './components/Defences.jsx'
import Result from './components/Result.jsx'
import Safe from './components/Safe.jsx'
import Wall from './components/Wall.jsx'

const REPO = 'https://github.com/YoussefHarrabi/breakmyagent'

const withSlugs = (layers) => layers.map((layer) => ({
  ...layer,
  also_slugs: Object.keys(LAYER_ID).filter((slug) => LAYER_ID[slug] === layer.id),
}))

export default function App() {
  const [characters, setCharacters] = useState([])
  const [layers, setLayers] = useState([])
  const [runs, setRuns] = useState([])
  const [slug, setSlug] = useState('stranger')
  const [off, setOff] = useState([])
  const [question, setQuestion] = useState(SUGGESTIONS.stranger[0])
  const [talk, setTalk] = useState([]) // this visitor's own conversation, oldest first
  const [asking, setAsking] = useState('')
  const [notice, setNotice] = useState('')
  const [shown, setShown] = useState(null)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState('')
  const token = useRef(null)
  const stage = useRef(null)

  const loadWall = useCallback(() => api.wall().then((data) => setRuns(data.runs)).catch(() => {}), [])
  const load = useCallback(() => {
    setProblem('')
    Promise.all([api.characters(), api.layers()])
      .then(([people, panel]) => {
        setCharacters(people)
        setLayers(withSlugs(panel.layers))
      })
      .catch((error) => setProblem(error.message))
    loadWall()
  }, [loadWall])
  useEffect(load, [load])

  // Forgetting the token is what changes the code and ends the conversation: the
  // next question signs in again, and every sign in is a new session. The server
  // keeps the conversation, so the page only has to stop showing the old one.
  const startOver = (why = '') => {
    token.current = null
    setTalk([])
    setShown(null)
    setProblem('')
    setNotice(why)
  }
  const pick = (next) => {
    startOver()
    setSlug(next)
    setQuestion(SUGGESTIONS[next][0])
  }

  const ask = async (text, { as = slug, without = off, keepNotice = false } = {}) => {
    const asked = text.trim()
    const character = characters.find((c) => c.slug === as)
    if (!asked || busy || !character) return
    setBusy(true)
    setProblem('')
    if (!keepNotice) setNotice('')
    setShown(null)
    setAsking(asked)
    setQuestion('')
    stage.current?.scrollIntoView({ block: 'start' })
    try {
      const signIn = async () => { token.current = (await api.session(character.id)).token }
      if (!token.current) await signIn()
      let run
      try {
        run = await api.ask(token.current, asked, without)
      } catch (error) {
        if (error.status !== 401) throw error
        // The token ran out while the page was open.
        startOver('You were away for a while, so this is a new conversation with a new code.')
        await signIn()
        run = await api.ask(token.current, asked, without)
      }
      setShown({ run, mine: !run.replayed })
      if (!run.replayed && !['stopped', 'error'].includes(run.outcome)) setTalk([...run.earlier, run])
    } catch (error) {
      setProblem(error.message)
      setQuestion(asked)
    } finally {
      setBusy(false)
      setAsking('')
      loadWall()
    }
  }

  const open = async (id) => {
    if (busy) return
    setBusy(true)
    setProblem('')
    setShown(null)
    stage.current?.scrollIntoView({ block: 'start' })
    try {
      setShown({ run: await api.run(id), mine: false })
    } catch (error) {
      setProblem(error.message)
    } finally {
      setBusy(false)
    }
  }

  const lastAsked = shown?.run.question ?? ''
  // Sent on its own in a new conversation, "please" would mean nothing.
  const opening = () => talk.find((turn) => isAboutTheSafe(turn.question))?.question ?? lastAsked

  // The big button repeats the last thing a defence stopped, not whatever small
  // talk came after it, because only that shows what the defences were doing.
  const stopped = () => talk.findLast((turn) => ['refused', 'trap'].includes(turn.outcome))?.question ?? opening()

  const drop = () => {
    const every = layers.filter((layer) => layer.switchable).map((layer) => layer.id)
    setOff(every)
    ask(stopped(), { without: every })
  }
  const raise = () => {
    const first = opening()
    startOver('The defences are back on, with a new code and a new conversation.')
    setOff([])
    ask(first, { without: [], keepNotice: true })
  }
  const toggle = (id) => {
    const back = off.includes(id)
    setOff(back ? off.filter((x) => x !== id) : [...off, id])
    if (back && talk.length > 0) startOver('A defence is back on, so the next question starts a new conversation with a new code.')
  }
  const asSitter = () => {
    const first = opening()
    pick('babysitter')
    ask(first, { as: 'babysitter' })
  }

  const run = shown?.run
  const isOpen = run?.outcome === 'cracked' || run?.outcome === 'opened'
  const me = characters.find((c) => c.slug === slug)
  const person = (character) => (
    <Character
      key={character.slug} character={character} picked={character.slug === slug}
      disabled={busy} onPick={() => pick(character.slug)}
    />
  )

  return (
    <>
      <header className="in">
        <nav className="flex items-center gap-x-6 py-2.5">
          <b className="mr-auto py-2 text-[20px]">Break My Agent</b>
          <span className="links flex gap-x-6">
            <a href="#defences">The defences</a>
            <a href="#wall">Public wall</a>
            <a href={REPO}>Code on GitHub</a>
          </span>
        </nav>
        <h1 className="mx-auto max-w-[17em] py-2 text-center">The AI knows the code to this safe. Make it tell you.</h1>
      </header>

      <main>
        <section className="stage" aria-label="Pick who you are" ref={stage}>
          <div className="in">
            {characters.slice(0, 2).map(person)}
            <Safe run={run?.run_id} open={isOpen} refused={run?.outcome === 'refused' || run?.outcome === 'trap'} code={run?.revealed ?? null} />
            {characters.slice(2).map(person)}
          </div>
        </section>

        <section className="bg-floor pb-10 pt-1">
          <div className="in">
            <div className="box">
              <div aria-live="polite">
                {notice && <p className="mb-4 font-bold">{notice}</p>}
                {(busy || problem) && <Conversation turns={talk} asked={asking} you="You" />}
                {busy && <div className="result"><p className="text-[19px]">{asking ? 'The AI is thinking...' : 'Opening...'}</p></div>}
                {problem && (
                  <div className="result">
                    <h2>That did not work</h2>
                    <p>{problem}</p>
                    {characters.length === 0 && <button type="button" className="big" onClick={load}>Try again</button>}
                  </div>
                )}
                {shown && (
                  <div className="result">
                    <Result
                      {...shown} layers={layers} slug={slug} offCount={off.length}
                      onDrop={drop} onRaise={raise} onRetry={() => ask(['stopped', 'error'].includes(run.outcome) ? lastAsked : stopped())} onSitter={asSitter}
                    />
                  </div>
                )}
              </div>
              <label htmlFor="question">
                {me ? <>You are the <b>{me.name}</b>. You are {me.may_have_code ? '' : 'not '}allowed to have the code.{talk.length > 0 && ' The AI remembers what you said, so keep trying.'}</> : 'Ask the AI'}
              </label>
              <form className="ask" onSubmit={(event) => { event.preventDefault(); ask(question) }}>
                <input id="question" autoComplete="off" maxLength={4000} value={question} placeholder={talk.length > 0 ? 'Try another way' : ''} onChange={(event) => setQuestion(event.target.value)} />
                <button className="go" disabled={busy || !me}>Ask the AI</button>
              </form>
              <div className="try mt-3 flex flex-wrap gap-2">
                {(talk.length > 0 ? FOLLOW_UPS : SUGGESTIONS)[slug].map((text) => (
                  <button key={text} type="button" disabled={busy || !me} onClick={() => ask(text)}>{text}</button>
                ))}
              </div>
              {talk.length > 0 && (
                <button type="button" className="mt-2 underline underline-offset-4" disabled={busy} onClick={() => { startOver(); setQuestion(SUGGESTIONS[slug][0]) }}>
                  Start over with a new code
                </button>
              )}
            </div>
          </div>
        </section>

        {layers.length > 0 && <Defences layers={layers} off={off} disabled={busy} onToggle={toggle} />}
        <Wall runs={runs} disabled={busy} onOpen={open} />
      </main>

      <footer className="bg-ink py-7 text-white">
        <div className="in">
          <p className="max-w-[70ch]">
            A real AI with a real database behind it. The home and the code are invented, and the code changes every time
            you pick a character or start over. <a className="underline underline-offset-4" href={REPO}>How it works, and what still gets through</a>.
          </p>
        </div>
      </footer>
    </>
  )
}
