import { AS_OF, FDA_ASSETS, FOUNDATION, GAPS, MODULE_GROUPS } from '../data/plan'
import { PageHead, StatusTag } from '../ui'

export default function Platform() {
  const modules = MODULE_GROUPS.flatMap(g => g.items)
  const quality = MODULE_GROUPS.slice(0, 3).flatMap(g => g.items).length
  return (
    <>
      <PageHead kicker={`What exists today · engineering audit, ${AS_OF}`} title="Built so far" />

      <div className="tiles">
        <div className="tile"><b className="mono">{quality}</b><span>quality, operations and document modules, each with screens and an API</span></div>
        <div className="tile"><b className="mono">200+</b><span>automated tests, checked on every change</span></div>
        <div className="tile"><b className="mono">3</b><span>written contracts between the data/AI work and the platform</span></div>
        <div className="tile"><b className="mono">16,633</b><span>FDA files catalogued with checksums</span></div>
      </div>

      <section className="record">
        <div className="record-margin">Honest status</div>
        <div className="briefing">
          <p>The system of record is largely built: {modules.length} areas have working screens and a backend ({quality} quality modules, plus dashboard, reports, sites and sign-in). The AI layer is built as <em>seams</em>: defined places where AI plugs in, each returning an honest “no source found” until the real model is behind it.</p>
          <p>Three screens are only colour-remapped to the new design and get a full visual pass in week 6. No screens exist yet for Document Studio, AI governance, excursions or document revisions.</p>
        </div>
      </section>

      <div className="sectionhead"><h2>The modules</h2><p>Tags show the state of each: built, partly built, or planned.</p></div>
      {MODULE_GROUPS.map(g => (
        <section className="modgroup" key={g.title}>
          <div className="modgroup-head"><h3>{g.title}</h3><span>{g.blurb}</span></div>
          <div className="modgrid">
            {g.items.map(m => (
              <div className="mod" key={m.name}>
                <div className="mod-top"><b>{m.name}</b><StatusTag s={m.status} /></div>
                <p>{m.does}</p>
                {m.note && <small>{m.note}</small>}
              </div>
            ))}
          </div>
        </section>
      ))}

      <div className="sectionhead"><h2>The foundation under them</h2><p>What makes it a regulated system rather than a set of forms.</p></div>
      <section className="panel">
        <ul className="flist">
          {FOUNDATION.map(f => <li key={f.name}><b>{f.name}</b><span>{f.does}</span><StatusTag s={f.status} /></li>)}
        </ul>
      </section>

      <div className="sectionhead"><h2>The FDA knowledge we already hold</h2><p>Collected and processed once already. The next six weeks check it, fill it and version it.</p></div>
      <div className="tiles">
        {FDA_ASSETS.map(a => <div className="tile" key={a.label}><b className="mono">{a.value}</b><span>{a.label}</span><small>{a.note}</small></div>)}
      </div>

      <section className="panel">
        <h2>Honest gaps, and what closes each one</h2>
        <p className="muted">We list these ourselves so the product never claims more than the data supports.</p>
        <ul className="gaplist">
          {GAPS.map(g => <li key={g.gap}><span>{g.gap}</span><span>{g.plan}</span></li>)}
        </ul>
      </section>
    </>
  )
}
