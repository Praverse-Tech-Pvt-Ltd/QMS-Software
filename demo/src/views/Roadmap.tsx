import { ASKS, GATES, LANES, MILESTONES, REVIEWS, RISKS, STATUS_LABEL, WEEKS } from '../data/plan'
import { PageHead, StatusTag } from '../ui'

const SHORT = { built: 'Done', partial: 'Partly', week1: 'Starts now', planned: 'Planned' } as const

export default function Roadmap() {
  return (
    <>
      <PageHead kicker="Mon 30 Nov 2026 → Fri 8 Jan 2027" title="Six weeks to a pilot" />

      <section className="record">
        <div className="record-margin">The plan</div>
        <div className="briefing">
          <p>Two lanes run in parallel and meet at three written contracts: the FDA data and all the AI and pharma knowledge in one, everything else (the platform and every screen) in the other.</p>
          <p>Every week ends with something that can be clicked. Weeks 4 and 5 contain Christmas and New Year, so the last three milestones may slide by up to a week. Dates are proposals to confirm.</p>
        </div>
      </section>

      <section className="panel flush gantt-wrap">
        <div className="gantt" role="table" aria-label="Six-week plan by lane">
          <div className="gantt-head" role="row">
            <div>Work</div>
            {WEEKS.map(w => <div key={w.n}>{w.label}<small>{w.date}</small></div>)}
          </div>
          {LANES.map(l => (
            <div key={l.title}>
              <div className="gantt-lane"><span>{l.title}</span><small>{l.sub}</small></div>
              {l.bars.map(b => (
                <div className="gantt-row" key={b.label} role="row">
                  <div className="gantt-label" role="cell">{b.label}</div>
                  {WEEKS.map(w => (
                    <div className="gantt-cell" key={w.n} role="cell">
                      {w.n === b.from && (
                        <div className={`gbar tone-${l.tone} s-${b.status}`} title={`${b.label} · ${STATUS_LABEL[b.status]}`}
                          style={{ width: `calc(${(b.to - b.from + 1) * 100}% + ${(b.to - b.from) * 1}px - 6px)`, position: 'relative', zIndex: 1 }}>
                          {SHORT[b.status]}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              ))}
            </div>
          ))}
          <div className="gantt-ms">
            <div>Expert review</div>
            {WEEKS.map(w => { const r = REVIEWS.find(x => x.week === w.n)!; return <div key={w.n}>◆ {r.id}<small>{r.date}</small></div> })}
          </div>
          <div className="gantt-ms">
            <div>Milestone</div>
            {WEEKS.map(w => { const m = MILESTONES[w.n]; return <div key={w.n}>{m.id}<small>{m.date.replace(/^\w+ /, '')}</small></div> })}
          </div>
        </div>
        <div className="legend" style={{ padding: '0 16px 14px' }}>
          <span><i style={{ color: 'var(--q-em)' }} /> Platform and screens</span>
          <span><i style={{ color: 'var(--q-info)' }} /> FDA data, AI and machine learning</span>
          <span><i style={{ color: 'var(--q-amber)' }} /> Pharma knowledge (needs expert review)</span>
          <span>Solid = done · tinted = starts this week · dashed = planned</span>
        </div>
      </section>

      <div className="sectionhead"><h2>Milestones</h2><p>What you will be able to see at the end of each week.</p></div>
      <section className="panel">
        <ol className="timeline">
          {MILESTONES.map(m => (
            <li key={m.id} className={m.id === 'M0' ? 'is-done' : ''}>
              <span className="tl-id">{m.id}</span><span className="tl-date">{m.date}</span>
              <div><b>{m.title}</b><p>{m.see}</p></div>
            </li>
          ))}
        </ol>
      </section>

      <div className="grid-2">
        <section className="panel flush">
          <div style={{ padding: '18px 22px 6px' }}>
            <h2>Expert review sessions</h2>
            <p className="muted">Nothing becomes “approved” until the expert says so. Until then the screen says “draft — pending expert review”.</p>
          </div>
          <table className="table">
            <thead><tr><th>Session</th><th>Date</th><th>What is reviewed</th></tr></thead>
            <tbody>{REVIEWS.map(r => <tr key={r.id}><td className="mono">{r.id}</td><td className="mono">{r.date}</td><td>{r.what}</td></tr>)}</tbody>
          </table>
        </section>
        <section className="panel">
          <h2>What we need from you</h2>
          <ul className="winlist">{ASKS.map(a => <li key={a.title}><b>{a.title}.</b> {a.body}</li>)}</ul>
        </section>
      </div>

      <div className="sectionhead"><h2>When an AI feature may be switched on</h2><p>Until a feature passes its gate it stays on its honest stub.</p></div>
      <section className="panel flush">
        <table className="table">
          <thead><tr><th>Feature</th><th>Quality gate for the pilot</th></tr></thead>
          <tbody>{GATES.map(g => <tr key={g.seam}><td><b>{g.seam}</b></td><td>{g.gate}</td></tr>)}</tbody>
        </table>
      </section>

      <section className="panel" style={{ marginTop: 18 }}>
        <h2>Risks we are watching</h2>
        <ul className="gaplist">{RISKS.map(r => <li key={r.risk}><span>{r.risk}</span><span>{r.answer}</span></li>)}</ul>
        <p className="notice">Proposed targets are re-baselined after the first evaluation run and agreed before they bind. <StatusTag s="planned" /></p>
      </section>
    </>
  )
}
