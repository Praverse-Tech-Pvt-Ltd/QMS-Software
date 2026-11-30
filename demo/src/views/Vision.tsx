import { AFTER_PILOT, AS_OF, ASKS, FEATURES, LAYERS, PROMISES, TOUR } from '../data/plan'
import { USERS, type ViewKey } from '../data/users'
import { setState } from '../lib/store'
import { goAs, StatusTag } from '../ui'

const ROLE_LINE: Record<string, string> = {
  qa_exec: 'Raises events and runs assessments with a drafted record in front of them, not a blank form.',
  qc: 'Asks the procedure question at the bench and gets the SOP section, or an honest “not covered”.',
  hod: 'Reviews what the floor raised, starting from an AI draft, and e-signs.',
  qa_head: 'Final approval, and one daily view of what an inspector would find.',
  ra: 'Hears about a possible filing on day one, and starts a 483 response from a skeleton.',
  ceo: 'Sees risk and readiness in one score and where to put resources.',
  cto: 'Governs the AI: every output logged, sources shown, access controlled.',
}

export default function Vision() {
  const go = (v: ViewKey) => setState({ view: v })
  return (
    <>
      <section className="hero">
        <div className="kicker">NexGen QMS · the vision</div>
        <h1>A quality system that helps people do the right thing before it becomes a record.</h1>
        <p className="lede">
          Most quality systems store what already happened. NexGen QMS adds the layer that is missing: the procedure in plain
          words at the moment of the decision, what inspectors have actually cited for the same theme, and a daily list of what to
          fix first. Every answer is cited, every AI draft is reviewed by a person, and where we do not hold data we say so.
        </p>
        <div className="hero-cta">
          <button className="btn" onClick={() => go('platform')}>See what is built</button>
          <button className="btn ghost" onClick={() => go('roadmap')}>See the six-week roadmap</button>
          <button className="btn ghost" onClick={() => goAs('anita', 'readiness')}>Try the readiness screen</button>
        </div>
        <div className="asof">Status as of {AS_OF} · demo screens use invented data for a fictional company</div>
      </section>

      <div className="sectionhead"><h2>Three layers, one product</h2><p>Each layer stands on the one before it.</p></div>
      <div className="layers">
        {LAYERS.map(l => (
          <article className="layer" key={l.n}>
            <div className="layer-top"><span className="layer-n">{l.n}</span><StatusTag s={l.status} /></div>
            <h3>{l.title}</h3>
            <p>{l.line}</p>
            <ul>{l.points.map(p => <li key={p}>{p}</li>)}</ul>
          </article>
        ))}
      </div>

      <div className="sectionhead"><h2>Six promises we build to</h2><p>These are rules the product enforces, not slogans. They are written into the build plan and checked on every change.</p></div>
      <div className="grid-3">
        {PROMISES.map(p => <div className="promise" key={p.title}><b>{p.title}</b><p>{p.body}</p></div>)}
      </div>

      <div className="sectionhead"><h2>What each person gets</h2><p>Seven demo users, one shared record. Sign in as any of them.</p></div>
      <div className="grid-3">
        {USERS.map(u => (
          <div className="rolecard" key={u.id}>
            <span className="avatar sm">{u.initials}</span>
            <div>
              <b>{u.name}</b><small>{u.title}</small>
              <p>{ROLE_LINE[u.role]}</p>
              <button className="link" onClick={() => goAs(u.id, 'home')}>Open as {u.name.split(' ')[0]} →</button>
            </div>
          </div>
        ))}
      </div>

      <div className="sectionhead"><h2>What we are adding</h2><p>Each item has an owner, a week and a quality gate. Open the matching screen to see the target experience.</p></div>
      <section className="panel">
        <ul className="featlist">
          {FEATURES.map(f => (
            <li key={f.name}>
              <div><b>{f.name}</b><StatusTag s={f.status} /></div>
              <div>{f.user}<small>Needs: {f.needs}</small></div>
              <div className="when">{f.when}</div>
              <div>{f.demo && <button className="link" onClick={() => goAs('anita', f.demo as ViewKey)}>See the demo →</button>}</div>
            </li>
          ))}
        </ul>
      </section>

      <div className="grid-2">
        <section className="panel">
          <h2>After the pilot</h2>
          <ul className="winlist">
            {AFTER_PILOT.map(a => <li key={a.name}><b>{a.name}.</b> {a.why}</li>)}
          </ul>
        </section>
        <section className="panel">
          <h2>What we need from you</h2>
          <ul className="winlist">
            {ASKS.map(a => <li key={a.title}><b>{a.title}.</b> {a.body}</li>)}
          </ul>
          <button className="link" onClick={() => go('roadmap')}>See the review sessions →</button>
        </section>
      </div>

      <div className="sectionhead"><h2>Walk through it in eight steps</h2><p>Each button signs in as the right person and opens the right screen. “Reset demo data” is in the user menu, bottom left.</p></div>
      <section className="panel">
        <ol className="tour">
          {TOUR.map(t => (
            <li key={t.n}>
              <span className="tour-n">{String(t.n).padStart(2, '0')}</span>
              <span className="tour-who">{t.who}</span>
              <span className="tour-what">{t.what}</span>
              <button className="btn ghost" onClick={() => goAs(t.userId, t.view as ViewKey)}>Open</button>
            </li>
          ))}
        </ol>
      </section>
    </>
  )
}
