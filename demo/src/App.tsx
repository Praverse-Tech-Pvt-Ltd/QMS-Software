import { useEffect, useState } from 'react'
import { COMPANY, NAV, NAV_GROUPS, USERS, type DemoUser, type ViewKey } from './data/users'
import { STAGE_OWNER } from './data/seed'
import { STATUS_LABEL, type Status } from './data/plan'
import { logAudit, resetDemo, setState, useStore } from './lib/store'
import { setMode, useMode, type Mode } from './lib/theme'
import Home from './views/Home'
import Ask from './views/Ask'
import Knowledge from './views/Knowledge'
import Readiness from './views/Readiness'
import Records from './views/Records'
import Studio from './views/Studio'
import Vision from './views/Vision'
import Platform from './views/Platform'
import Roadmap from './views/Roadmap'
import { Filings, Governance } from './views/Admin'
import Compare from './views/Compare'
import { readiness } from './lib/ai'
import { goAs } from './ui'

function ModeSwitch() {
  const mode = useMode()
  return (
    <div className="modeswitch" role="group" aria-label="Colour mode">
      {(['dark', 'light'] as Mode[]).map(m => (
        <button key={m} className={mode === m ? 'is-on' : ''} aria-pressed={mode === m} onClick={() => setMode(m)}>{m === 'dark' ? 'Obsidian' : 'Cream'}</button>
      ))}
    </div>
  )
}

// What state each "try it" screen is in, so nobody mistakes a demo screen for a shipped one.
const SCREEN_STATE: Partial<Record<ViewKey, { s: Status; text: string }>> = {
  home: { s: 'partial', text: 'The dashboard is built. The AI briefing arrives with the readiness narrative (week 4).' },
  ask: { s: 'planned', text: 'Cited answers over a company’s own SOPs: retrieval in week 2, real answers in weeks 3–4, quality gate Fri 25 Dec. Today’s backend returns an honest “no source found”.' },
  knowledge: { s: 'partial', text: 'SOP ingestion and a Knowledge page exist. Vector retrieval and PDF/Word parsing arrive with the retrieval work (week 2).' },
  readiness: { s: 'planned', text: 'Inspection readiness is work package 6 (week 3). Its weights come from the expert review on Thu 10 Dec.' },
  records: { s: 'partial', text: 'Deviation, CAPA and change screens are built. Guided intake and AI drafts arrive in weeks 4–5; record links in week 2.' },
  studio: { s: 'planned', text: 'The generators exist in the backend (draft). Screens arrive with filings (week 4) and Document Studio (week 5).' },
  filings: { s: 'planned', text: 'Filing tracker and trigger confirmation arrive in week 4, once the trigger rules are expert-reviewed (Thu 17 Dec).' },
  governance: { s: 'partial', text: 'The backend that records every AI output is built. The screen arrives in week 2.' },
}

function Login() {
  return (
    <main className="login">
      <div className="login-top"><ModeSwitch /></div>
      <section className="login-left">
        <div className="brandmark">NexGen<span>QMS</span></div>
        <h1>The company AI that reads your SOPs the way an inspector would.</h1>
        <p className="lede">
          Add your procedures. Ask questions and get answers cited to the section. Raise an event and be guided
          through it. See, every day, what an inspector would find — and fix it first.
        </p>
        <div className="tourcta">
          <div className="kicker">For a first look</div>
          <p>Start with the vision, what is already built, and the six-week roadmap. Then try the screens as any of seven people.</p>
          <button className="btn" onClick={() => goAs('anita', 'vision')}>Start with the vision →</button>
        </div>
        <ul className="login-points">
          <li><b>Cited or silent.</b> No source, no answer.</li>
          <li><b>People decide.</b> The AI drafts; humans review and e-sign.</li>
          <li><b>Not held is not zero.</b> Where we have no data, we say so.</li>
        </ul>
        <p className="demo-note">Demo with invented data for a fictional company. Nothing leaves this browser.</p>
      </section>
      <section className="login-right" aria-label="Choose a demo user">
        <div className="kicker">Or sign in as</div>
        <div className="usergrid">
          {USERS.map((u, i) => (
            <button key={u.id} className="usercard" style={{ animationDelay: `${i * 50}ms` }}
              onClick={() => { setState({ userId: u.id, view: 'home' }); logAudit('Signed in', 'session', u.title) }}>
              <span className="avatar">{u.initials}</span>
              <span className="usercard-body">
                <b>{u.name}</b>
                <span className="usercard-title">{u.title}</span>
                <span className="usercard-blurb">{u.blurb}</span>
              </span>
            </button>
          ))}
        </div>
      </section>
    </main>
  )
}

export default function App() {
  const st = useStore()
  const [switching, setSwitching] = useState(false)
  const [quick, setQuick] = useState('')
  const [askNonce, setAskNonce] = useState(0)
  const user = USERS.find(u => u.id === st.userId)
  useEffect(() => { window.scrollTo(0, 0) }, [st.view, st.userId])
  if (!user) return <Login />

  const nav = NAV.filter(n => n.roles === 'all' || n.roles.includes(user.role))
  const view = nav.some(n => n.key === st.view) ? st.view : 'vision'
  const score = readiness(st.gaps).overall
  const queueCount = st.events.filter(e => STAGE_OWNER[e.stage] === user.role).length
  const note = SCREEN_STATE[view]

  const switchTo = (u: DemoUser) => {
    setSwitching(false); setState({ userId: u.id, view: 'home' }); logAudit('Signed in', 'session', u.title)
  }

  return (
    <div className="shell">
      <aside className="side">
        <div className="brandmark small">NexGen<span>QMS</span></div>
        <div className="side-site">{COMPANY.name}<br /><span>{COMPANY.site}</span></div>
        <nav aria-label="Main">
          {NAV_GROUPS.map(g => {
            const items = nav.filter(n => n.group === g)
            return items.length ? (
              <div key={g} style={{ display: 'contents' }}>
                <div className="navgroup-label">{g}</div>
                {items.map(n => (
                  <button key={n.key} className={`navitem ${view === n.key ? 'is-on' : ''}`} onClick={() => setState({ view: n.key })}>
                    <span>{n.label}{n.key === 'records' && queueCount > 0 && <i className="badge">{queueCount}</i>}</span>
                    <small>{n.hint}</small>
                  </button>
                ))}
              </div>
            ) : null
          })}
        </nav>
        <div className="side-foot">
          <button className="whoami" onClick={() => setSwitching(s => !s)} aria-expanded={switching}>
            <span className="avatar sm">{user.initials}</span>
            <span><b>{user.name}</b><small>{user.title}</small></span>
            <span className="chev">{switching ? '▾' : '▴'}</span>
          </button>
          {switching && (
            <div className="switcher">
              <div className="kicker">Switch demo user</div>
              {USERS.filter(u => u.id !== user.id).map(u => (
                <button key={u.id} onClick={() => switchTo(u)}><span className="avatar xs">{u.initials}</span>{u.name}<small>{u.title}</small></button>
              ))}
              <button className="switcher-reset" onClick={() => { if (confirm('Reset all demo data to the starting state?')) resetDemo() }}>Reset demo data</button>
            </div>
          )}
        </div>
      </aside>
      <div className="main">
        <header className="topbar">
          <form className="quick" onSubmit={e => { e.preventDefault(); if (quick.trim()) { setState({ view: 'ask', askDraft: quick.trim() }); setQuick(''); setAskNonce(n => n + 1) } }}>
            <span aria-hidden="true">⌕</span>
            <input value={quick} onChange={e => setQuick(e.target.value)} placeholder="Ask anything about your procedures…" aria-label="Quick question" />
          </form>
          <div className="topbar-end">
            {user.role !== 'cto' && (
              <button className={`pill ${score >= 85 ? 'ok' : score >= 70 ? 'warn' : 'bad'}`} onClick={() => setState({ view: 'readiness' })} title="Open inspection readiness">
                <i />Readiness <b>{score}</b>
              </button>
            )}
            <ModeSwitch />
            <span className="demotag">Demo · invented data</span>
          </div>
        </header>
        <div className="page" key={user.id + view + askNonce}>
          {note && <div className="featurenote"><span className={`st st-${note.s}`}>{STATUS_LABEL[note.s]}</span><span>{note.text}</span></div>}
          {view === 'vision' && <Vision />}
          {view === 'platform' && <Platform />}
          {view === 'roadmap' && <Roadmap />}
          {view === 'compare' && <Compare />}
          {view === 'home' && <Home user={user} />}
          {view === 'ask' && <Ask user={user} />}
          {view === 'knowledge' && <Knowledge user={user} />}
          {view === 'readiness' && <Readiness user={user} />}
          {view === 'records' && <Records user={user} />}
          {view === 'studio' && <Studio user={user} />}
          {view === 'filings' && <Filings />}
          {view === 'governance' && <Governance />}
        </div>
      </div>
    </div>
  )
}
