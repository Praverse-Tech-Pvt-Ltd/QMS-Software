// Everything on the Vision, Built-so-far and Roadmap screens.
// Source: Backend Build Guide Part 2 (29 Nov 2026), the engineering audit of main and open branches,
// and docs/AI_OCR_AND_KNOWLEDGE_PLAN.md. Dates are proposals; M4–M6 may slide up to a week for the holidays.

export type Status = 'built' | 'partial' | 'week1' | 'planned'
export const STATUS_LABEL: Record<Status, string> = {
  built: 'Built', partial: 'Partly built', week1: 'Starts this week', planned: 'Planned',
}

export const AS_OF = '30 Nov 2026'

// ---------------------------------------------------------------------------------------------
// Built so far
// ---------------------------------------------------------------------------------------------
export interface Module { name: string; does: string; status: Status; note?: string }
export interface ModuleGroup { title: string; blurb: string; items: Module[] }

export const MODULE_GROUPS: ModuleGroup[] = [
  {
    title: 'Quality events',
    blurb: 'The records an inspector asks for first.',
    items: [
      { name: 'Deviations', does: 'Record, investigate and close departures from procedure.', status: 'built' },
      { name: 'CAPA', does: 'Corrective and preventive actions tracked to closure.', status: 'built' },
      { name: 'Change control', does: 'Assess and approve changes before they reach the floor.', status: 'built' },
      { name: 'Complaints', does: 'Log and investigate market complaints.', status: 'built' },
      { name: 'OOS', does: 'Out-of-specification lab results and their investigation.', status: 'built' },
      { name: 'Non-conformance', does: 'Capture and disposition non-conforming material or product.', status: 'built' },
      { name: 'Audits', does: 'Internal and external audits and their findings.', status: 'built', note: 'Colour-remapped to the new design; theme QA in week 6.' },
      { name: 'Risk management', does: 'Risk register and assessments.', status: 'built' },
      { name: 'Recall', does: 'Recall records and traceability.', status: 'built' },
    ],
  },
  {
    title: 'Operations',
    blurb: 'Where the work on the floor and in the lab is recorded.',
    items: [
      { name: 'Batch records', does: 'Batch manufacturing records with real API fields.', status: 'built' },
      { name: 'Laboratory', does: 'Lab records and results.', status: 'partial', note: 'Deeper LIMS functions (WP9) are parked until after the pilot.' },
      { name: 'Logbooks', does: 'Equipment and area logbooks.', status: 'built' },
      { name: 'Stability', does: 'Stability studies and pull schedules.', status: 'built' },
      { name: 'Environmental monitoring', does: 'Monitoring results for controlled areas.', status: 'built', note: 'Excursion screens are not built yet.' },
      { name: 'Suppliers', does: 'Supplier qualification and performance.', status: 'built', note: 'Colour-remapped to the new design; theme QA in week 6.' },
    ],
  },
  {
    title: 'Documents and people',
    blurb: 'Controlled documents and who is trained on them.',
    items: [
      { name: 'Document management', does: 'Controlled documents with versions and approval.', status: 'built', note: 'Revision screens are not built yet.' },
      { name: 'Training', does: 'Training records and assignments.', status: 'built', note: 'Colour-remapped to the new design; theme QA in week 6.' },
    ],
  },
  {
    title: 'Management and administration',
    blurb: 'What leadership and administrators use.',
    items: [
      { name: 'Dashboard', does: 'One-page view of the site.', status: 'built' },
      { name: 'Management reports', does: 'Reports for management review.', status: 'built' },
      { name: 'Sites and administration', does: 'Multi-site set-up, with each site isolated from the others.', status: 'built' },
      { name: 'Sign-in, roles and settings', does: 'Accounts, role-based access and user settings.', status: 'built' },
    ],
  },
]

export const FOUNDATION: { name: string; does: string; status: Status }[] = [
  { name: 'Workflow with electronic signature', does: 'Every status change can require a signed, reasoned step.', status: 'built' },
  { name: 'Audit trail', does: 'Who did what, when, on which record.', status: 'built' },
  { name: 'Site scoping', does: 'A user only sees their own site’s records.', status: 'built' },
  { name: 'API documentation and automated tests', does: 'Live API docs, and more than 200 automated tests checked on every change.', status: 'built' },
  { name: 'AI governance (backend)', does: 'Every AI output is stored and can be reviewed: accept, edit or reject.', status: 'built' },
  { name: 'AI seams', does: 'Five defined places where AI plugs in. Today each returns an honest “no source found”.', status: 'built' },
  { name: 'Document Studio (backend)', does: 'Batch-record generator, manufacturing stage library and first filing-trigger rules, marked draft.', status: 'partial' },
  { name: 'Knowledge: SOP ingestion', does: 'SOPs can be split into passages for search.', status: 'partial' },
  { name: 'Obsidian dark and cream design', does: 'The look you are viewing now, with a dark and a cream mode.', status: 'partial' },
]

export const FDA_ASSETS: { label: string; value: string; note: string }[] = [
  { label: 'FDA files catalogued', value: '16,633', note: '14.95 GiB, each with a checksum (done 29 Nov)' },
  { label: 'FDA 483s', value: '12,328', note: 'Inspector observations at plants' },
  { label: 'Warning Letters', value: '4,119', note: 'The serious follow-up' },
  { label: 'Guidance documents', value: '145', note: 'FDA’s own guidance' },
  { label: 'Observations extracted', value: '54,191', note: 'First pass, to be checked and completed' },
  { label: 'Companies', value: '10,643', note: 'With inspection history' },
]

export const GAPS: { gap: string; plan: string }[] = [
  { gap: 'No CFR citation is attached to any 483 observation yet.', plan: 'Extract and normalise them, then cross-check against FDA’s own inspection citation file (D2).' },
  { gap: '40% of observations have no quality-system label.', plan: 'Label them, measure the classifier on a hand-checked sample of 300, and leave unsure ones “unclassified”.' },
  { gap: 'Warning Letters for 2017–2019 are missing; 2016 is thin.', plan: 'The product says “not held” for those years. It never shows zero.' },
  { gap: 'Some old scanned PDFs carry a garbage text layer.', plan: 'Score every page; re-read weak pages with fresh OCR; keep unreadable pages out of every statistic.' },
  { gap: 'There is no vector search yet.', plan: 'Build retrieval and measure it against the search that already works (A2, week 2).' },
  { gap: 'Pharma rules and weights are not yet expert-reviewed.', plan: 'Six weekly expert sessions. Until a pack is approved the screen says “draft — pending expert review”.' },
]

// ---------------------------------------------------------------------------------------------
// Vision
// ---------------------------------------------------------------------------------------------
export const LAYERS: { n: string; title: string; status: Status; line: string; points: string[] }[] = [
  {
    n: '1', title: 'Record', status: 'built',
    line: 'A complete quality system of record.',
    points: ['Deviations, CAPA, change, OOS, complaints, audits and more', 'Electronic signature and audit trail on every step', 'Each site isolated, role-based access'],
  },
  {
    n: '2', title: 'Know', status: 'partial',
    line: 'A company AI that has read your procedures and the FDA’s own record.',
    points: ['Ask a question, get the SOP section it came from', 'See what inspectors have cited for the same theme, with years held and “not held”', 'No source, no answer'],
  },
  {
    n: '3', title: 'Anticipate', status: 'planned',
    line: 'Every day, what an inspector would find, and what to fix first.',
    points: ['Inspection readiness score with a plain-English “why it moved”', 'Filing triggers flagged on day one for Regulatory Affairs to confirm', 'First drafts of batch records and 483 responses from expert-reviewed templates'],
  },
]

export const PROMISES: { title: string; body: string }[] = [
  { title: 'Cited or silent', body: 'Every answer shows the document, section and version it came from. If there is no source, the AI says so plainly.' },
  { title: 'Not held is not zero', body: 'Where we do not hold data for a year, the screen says “not held”. It never shows a zero that looks like a finding.' },
  { title: 'People decide', body: 'AI output is labelled “AI draft” until a person accepts it, and never fills a regulated field by itself. Humans review and e-sign.' },
  { title: 'Expert-reviewed knowledge', body: 'Rules, weights and templates are content packs with a status. Anything not yet approved reads “draft — pending expert review”.' },
  { title: 'No made-up statistics', body: 'Counts always show their basis. No screen predicts the chance of an inspection outcome for a site.' },
  { title: 'Data stays where you say', body: 'Cloud with redaction for the pilot; an on-premise model option for customers who cannot send SOPs out.' },
]

export const TOUR: { n: number; who: string; userId: string; view: string; what: string }[] = [
  { n: 1, who: 'Priya · QA Executive', userId: 'priya', view: 'knowledge', what: 'Add a sample SOP, watch it index, then ask a question the file answers.' },
  { n: 2, who: 'Rohan · QC Analyst', userId: 'rohan', view: 'ask', what: 'Ask “I got an OOS result. Can I retest?”. Then ask something not covered and see the AI decline.' },
  { n: 3, who: 'Rohan · QC Analyst', userId: 'rohan', view: 'records', what: 'Raise an event through seven plain questions; the AI drafts and classifies it.' },
  { n: 4, who: 'Vikram · HOD Production', userId: 'vikram', view: 'records', what: 'Open the queue, start from the AI draft, edit, approve and e-sign.' },
  { n: 5, who: 'Anita · Head of Quality', userId: 'anita', view: 'records', what: 'Give final approval; actions are created and later closed with evidence.' },
  { n: 6, who: 'Anita · Head of Quality', userId: 'anita', view: 'readiness', what: 'Open a gap: the likely inspector question, the steps, the precedent. Resolve it and the score rises.' },
  { n: 7, who: 'Sneha · Regulatory Affairs', userId: 'sneha', view: 'studio', what: 'Filing triggers and the 483 response skeleton.' },
  { n: 8, who: 'Arjun · CTO / IT Head', userId: 'arjun', view: 'governance', what: 'Every AI output and human action from the steps above is logged.' },
]

export interface Feature { name: string; user: string; status: Status; when: string; needs: string; demo?: string }
export const FEATURES: Feature[] = [
  { name: 'AI governance screen', user: 'Every AI output logged with its sources and the person who reviewed it.', status: 'partial', when: 'Week 2', needs: 'Backend built (WP2); screen and review panel to build', demo: 'governance' },
  { name: 'Precedent explorer', user: 'What FDA inspectors have cited for a theme: counts with basis, years held, years not held.', status: 'planned', when: 'Week 3 · Fri 18 Dec', needs: 'Corpus bundle v1.0, importer (WP3), real precedent search (A3)', demo: 'ask' },
  { name: 'Inspection readiness', user: 'A daily score, the gaps behind it, and a plain-English reason when it moves.', status: 'planned', when: 'Weeks 3–4', needs: 'Readiness weights approved by expert (R2), WP6, narrative (A7)', demo: 'readiness' },
  { name: 'SOP Q&A with citations', user: 'Ask in plain words, get the answer and the SOP section, or “no source found”.', status: 'planned', when: 'Weeks 3–4 · gate Fri 25 Dec', needs: 'Retrieval (A2), sop_answer (A4), citation check', demo: 'ask' },
  { name: 'Filings and triggers', user: 'A change that may need a filing is flagged; only Regulatory can confirm.', status: 'planned', when: 'Week 4', needs: 'Trigger rules reviewed by expert (R3), WP7', demo: 'filings' },
  { name: 'Guided intake and root causes', user: 'Seven plain questions become a GMP-language record with suggested causes.', status: 'planned', when: 'Weeks 4–5', needs: 'Question trees (K2), root-cause library (K7), drafting (A6)', demo: 'records' },
  { name: 'Document Studio', user: 'First drafts of batch records, SOPs and 483 responses from reviewed templates.', status: 'planned', when: 'Week 5', needs: 'Stage lists and templates reviewed (R4), WP8, drafting (A6)', demo: 'studio' },
  { name: 'Mock-inspection question bank', user: 'The questions an inspector asks, by quality system.', status: 'planned', when: 'Weeks 3–5', needs: 'Checklists from the Top-20 write-ups and inspection guide (K7)', demo: 'readiness' },
  { name: 'On-premise model option', user: 'For customers who cannot send SOPs to a cloud model.', status: 'planned', when: 'Week 6', needs: 'Local model packaged behind a setting (A9)', demo: 'governance' },
]

export const AFTER_PILOT: { name: string; why: string }[] = [
  { name: 'EU and WHO regulations', why: 'US FDA first. Others follow once the pilot has proven the method.' },
  { name: 'Deeper laboratory (LIMS) functions', why: 'Parked so the pilot stays on the AI and inspection story.' },
  { name: 'Device 483s on by default', why: 'About 45% of the folder is device. Pharma first, device on request.' },
  { name: 'A layer over customers’ existing QMS', why: 'Start as the AI layer over Caliber or TrackWise; no rip-and-replace.' },
  { name: 'Call recording transcription', why: 'One recording in the data folder, left for later.' },
]

// ---------------------------------------------------------------------------------------------
// Roadmap
// ---------------------------------------------------------------------------------------------
export const WEEKS = [
  { n: 1, label: 'Wk 1', date: '30 Nov' }, { n: 2, label: 'Wk 2', date: '7 Dec' }, { n: 3, label: 'Wk 3', date: '14 Dec' },
  { n: 4, label: 'Wk 4', date: '21 Dec' }, { n: 5, label: 'Wk 5', date: '28 Dec' }, { n: 6, label: 'Wk 6', date: '4 Jan' },
]

export type Tone = 'em' | 'info' | 'amber'
export interface Bar { label: string; from: number; to: number; status: Status }
export interface Lane { title: string; sub: string; tone: Tone; bars: Bar[] }

export const LANES: Lane[] = [
  {
    title: 'Platform and screens', sub: 'Hetal · backend and frontend', tone: 'em',
    bars: [
      { label: 'Hardening + 483 importer (WP3)', from: 1, to: 1, status: 'week1' },
      { label: 'AI components + governance screen', from: 2, to: 2, status: 'planned' },
      { label: 'Record links (WP5)', from: 2, to: 2, status: 'planned' },
      { label: 'Inspection + readiness (WP6)', from: 3, to: 3, status: 'planned' },
      { label: 'Filings + triggers (WP7)', from: 4, to: 4, status: 'planned' },
      { label: 'Document Studio (WP8)', from: 5, to: 5, status: 'planned' },
      { label: 'API freeze + wire AI screens (WP10)', from: 6, to: 6, status: 'planned' },
      { label: 'Pilot hardening + theme QA', from: 6, to: 6, status: 'planned' },
    ],
  },
  {
    title: 'FDA data', sub: 'Pratham · corpus pipeline', tone: 'info',
    bars: [
      { label: 'D0 Manifest of 16,633 files', from: 1, to: 1, status: 'built' },
      { label: 'D1 Reconcile with existing database', from: 1, to: 1, status: 'week1' },
      { label: 'D2 Fill gaps: CFR, systems, product', from: 1, to: 2, status: 'week1' },
      { label: 'D3 Normalise + quality check', from: 2, to: 3, status: 'planned' },
      { label: 'D4 Bundle v0 · v0.5 · v1.0', from: 1, to: 3, status: 'planned' },
    ],
  },
  {
    title: 'AI and machine learning', sub: 'Pratham · inside every AI seam', tone: 'info',
    bars: [
      { label: 'A1 Evaluation set + harness', from: 1, to: 4, status: 'week1' },
      { label: 'A2 Retrieval foundation', from: 2, to: 2, status: 'planned' },
      { label: 'A3 Real precedent search', from: 3, to: 3, status: 'planned' },
      { label: 'A4 SOP answers with citations', from: 3, to: 4, status: 'planned' },
      { label: 'A5 Classifiers + scorers', from: 4, to: 4, status: 'planned' },
      { label: 'A7 Readiness narrative', from: 4, to: 4, status: 'planned' },
      { label: 'A6 Drafting + root causes', from: 4, to: 5, status: 'planned' },
      { label: 'A8 Guardrails + feedback loop', from: 2, to: 5, status: 'planned' },
      { label: 'A9 On-premise option', from: 6, to: 6, status: 'planned' },
    ],
  },
  {
    title: 'Pharma knowledge', sub: 'Pratham drafts · expert reviews', tone: 'amber',
    bars: [
      { label: 'K1 CFR catalogue', from: 1, to: 2, status: 'week1' },
      { label: 'K8 Glossary + synonyms', from: 1, to: 2, status: 'week1' },
      { label: 'K5 Readiness weights', from: 1, to: 2, status: 'week1' },
      { label: 'K2 Question trees', from: 2, to: 3, status: 'planned' },
      { label: 'K4 Filing trigger rules', from: 2, to: 3, status: 'planned' },
      { label: 'K3 + K6 Stages, MBR, templates', from: 3, to: 4, status: 'planned' },
      { label: 'K7 Checklists + root causes', from: 3, to: 5, status: 'planned' },
    ],
  },
]

export const REVIEWS: { id: string; date: string; week: number; what: string }[] = [
  { id: 'R1', date: 'Thu 3 Dec', week: 1, what: 'CFR catalogue first batch · first glossary terms · readiness weights draft' },
  { id: 'R2', date: 'Thu 10 Dec', week: 2, what: 'Readiness weights · CFR catalogue final' },
  { id: 'R3', date: 'Thu 17 Dec', week: 3, what: 'Filing trigger rules · question trees' },
  { id: 'R4', date: 'Wed 23 Dec', week: 4, what: 'Stage lists and templates · checklists first batch' },
  { id: 'R5', date: 'Wed 30 Dec', week: 5, what: 'Checklists final · read 20 AI drafts per template' },
  { id: 'R6', date: 'Thu 7 Jan', week: 6, what: 'Final sign-off: every pack approved' },
]

export const MILESTONES: { id: string; date: string; title: string; see: string }[] = [
  { id: 'M0', date: 'Mon 30 Nov', title: 'Plan agreed, contracts frozen', see: 'Three written contracts between the data/AI lane and the platform lane; ownership by folder.' },
  { id: 'M1', date: 'Fri 4 Dec', title: 'First real data flows in', see: 'A hand-checked sample of about 200 FDA documents loads into the platform; the AI test harness runs; first expert session held.' },
  { id: 'M2', date: 'Fri 11 Dec', title: 'AI components and record links', see: 'Reusable AI answer cards, linked records, readiness weights approved, retrieval measured. Pace check.' },
  { id: 'M3', date: 'Fri 18 Dec', title: 'Audited corpus and real precedent search', see: 'FDA corpus v1.0 with coverage and a measured accuracy score; precedent search is real; readiness screens; trigger rules approved.' },
  { id: 'M4', date: 'Fri 25 Dec', title: 'SOP answers and filings', see: 'Cited SOP answers pass their quality gate; filing tracker; stage lists and templates approved.' },
  { id: 'M5', date: 'Fri 1 Jan', title: 'Document Studio', see: 'Drafts travel Draft → Approved with signatures, and show which AI outputs fed them.' },
  { id: 'M6', date: 'Fri 8 Jan', title: 'Pilot-ready', see: 'API frozen, guardrails pass, AI screens wired, the 8-step walkthrough runs with real AI, every pack approved.' },
]

export const GATES: { seam: string; gate: string }[] = [
  { seam: 'Precedent search', gate: '0 fabricated citations · every statistic shows its basis · “not held” correct for every test year.' },
  { seam: 'SOP answers', gate: '0 fabricated citations · at least 95% of cited passages really support the claim · at least 90% correct “no source found”.' },
  { seam: 'Drafts', gate: 'Always labelled draft · an expert reads 20 drafts per template and finds none with an invented regulation or number.' },
  { seam: 'Readiness narrative', gate: 'An automated check proves every number in the text matches the score.' },
  { seam: 'Every AI feature', gate: 'Kill switch works · cost and latency recorded · the honest stub is still the fallback.' },
]

export const ASKS: { title: string; body: string }[] = [
  { title: 'Six weekly review sessions', body: 'Thursdays (Wednesday in the holiday weeks), 3 Dec to 7 Jan. Each pack is at most 30 items, sent two working days ahead, with accept / change / reject columns. This is the item most likely to stretch the plan: fortnightly sessions would make it about nine weeks.' },
  { title: 'Confirm US FDA only for version 1', body: 'EU and WHO come after the pilot.' },
  { title: 'Confirm pharma first, device on request', body: 'Device 483s are about 45% of the data folder; they stay off by default in precedent search.' },
]

export const RISKS: { risk: string; answer: string }[] = [
  { risk: 'Two holiday weeks sit inside the six', answer: 'Pace check on Fri 11 Dec; M4–M6 may slide up to a week; LIMS depth is parked.' },
  { risk: 'Expert review becomes the bottleneck', answer: 'Fixed weekly cadence, small packs, drafts clearly labelled meanwhile.' },
  { risk: 'The data we inherited has weak spots', answer: 'Each gap is filled or marked; a hand-checked sample scores the result; nothing unmeasured is shown as fact.' },
  { risk: 'A cloud model sees a customer’s SOPs', answer: 'Redaction, an on-premise option, and an explicit decision before any customer data is used.' },
]
