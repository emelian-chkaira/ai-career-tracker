import { Icon } from "@/shared/ui/Icon";
import { usePersisted } from "@/shared/ui/kit";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "@/shared/api/client";
import { label } from "@/shared/lib/format";
import { useSetStage } from "@/features/jobs/api";
import { JobDrawer } from "@/features/jobs/JobDrawer";
import { useStats } from "@/features/track/api";
import { AlertsPage } from "@/features/alerts/AlertsPage";
import { companiesOf, filterPipeline, type PipeJob } from "./pipeline";
import { CompanyFilter } from "./CompanyFilter";
import { EmailDrawer } from "./EmailDrawer";
import { PipelineCard } from "./PipelineCard";

const FUNNEL: [string, string][] = [["applied", "Applied"], ["screening", "Recruiter screen"], ["assessment", "Assessment"], ["team_match", "Team match"], ["interview", "Technical interview"], ["final_round", "Final round"], ["offer", "Offer"]];

function Spark({ data }: { data: { day: string; count: number }[] }) {
  const max = Math.max(1, ...data.map((d) => d.count)); const w = 100 / data.length;
  return (<svg viewBox="0 0 100 24" preserveAspectRatio="none" role="img" aria-label="Applications per day" className="spark">
    {data.map((d, i) => <rect key={d.day} x={i * w + 0.2} width={w - 0.4} y={24 - Math.max(0.6, (d.count / max) * 22)} height={Math.max(0.6, (d.count / max) * 22)} rx="0.4" fill="var(--brand)"><title>{`${d.day}: ${d.count}`}</title></rect>)}</svg>);
}

/** One slim strip: the numbers that matter, the day range, a sparkline and how far applications get. */
function Stats() {
  const [days, setDays] = usePersisted("stats:days", 30); const { data: s } = useStats(days); if (!s || !s.total) return null;
  const top = Math.max(1, s.funnel.applied);
  return (<div className="card pstats">
    <div className="kpi"><b>{s.active}</b><span>active</span></div>
    <div className="kpi"><b>{s.response_rate == null ? "–" : `${Math.round(s.response_rate * 100)}%`}</b><span>heard back</span></div>
    <div className="kpi"><b>{s.avg_days_to_response == null ? "–" : `${s.avg_days_to_response}d`}</b><span>avg. reply</span></div>
    <div className={`kpi${s.follow_ups_due ? " due" : ""}`}><b>{s.follow_ups_due}</b><span>follow-ups due</span></div>
    {!!s.applications_per_day && <div className="spark-w"><Spark data={s.applications_per_day} /><span className="small muted">applications, last {days} days</span></div>}
    {s.funnel.applied > 0 && <div className="fchips" aria-label="How far applications get">{FUNNEL.map(([k, name]) => <span key={k} className="fchip" title={`${s.funnel[k]} of ${top} applications reached ${name}`}>{name} <b>{s.funnel[k]}</b></span>)}</div>}
    <div className="seg right" role="group" aria-label="Day range">{[7, 14, 30, 90].map((d) => <button key={d} className={days === d ? "on" : ""} aria-pressed={days === d} onClick={() => setDays(d)}>{d}d</button>)}</div></div>);
}

export function PipelinePage() {
  const { data } = useQuery({ queryKey: ["pipeline"], queryFn: () => api.get<{ stages: string[]; items: PipeJob[] }>("/me/pipeline") });
  const set = useSetStage(); const [mins, setMins] = usePersisted<Record<string, boolean>>("pipeline:min", {}); const [view, setView] = useState<"board" | "alerts">("board"); const [open, setOpen] = useState<number | null>(null); const [over, setOver] = useState<string | null>(null);
  const [picked, setPicked] = useState<string[]>([]); const [find, setFind] = useState(""); const [mailOf, setMailOf] = useState<number | null>(null);
  if (!data) return <p className="muted">Loading…</p>;
  const stages = data.stages.filter((s) => s !== "skipped");
  const onBoard = data.items.filter((j) => stages.includes(j.stage ?? ""));
  const shown = filterPipeline(onBoard, picked, find);
  const filtered = !!picked.length || !!find.trim();
  const mailJob = data.items.find((j) => j.id === mailOf);
  const drop = (s: string, e: React.DragEvent) => { e.preventDefault(); setOver(null); const id = Number(e.dataTransfer.getData("text/plain")); const j = data.items.find((x) => x.id === id); if (j && j.stage !== s) set.mutate({ id, stage: s }); };
  return (<div className="pfull"><div className="row" style={{ alignItems: "center" }}><h1 style={{ margin: 0 }} className="ph-title"><span className="ph-icon" aria-hidden><Icon name="pipeline" size={17} /></span>Pipeline</h1><span className="muted small">Drag a card to move it. Every change is kept in that job's timeline.</span>
      <div className="seg right" role="tablist" aria-label="Pipeline view"><button role="tab" aria-selected={view === "board"} className={view === "board" ? "on" : ""} onClick={() => setView("board")}>Board</button><button role="tab" aria-selected={view === "alerts"} className={view === "alerts" ? "on" : ""} onClick={() => setView("alerts")}>Saved searches & alerts</button></div></div>
    {view === "alerts" ? <div className="pscroll"><AlertsPage /></div> : <>
    <Stats />
    {!data.items.length && <div className="card empty">Open a job and choose a pipeline stage to start tracking.</div>}
    {!!onBoard.length && <div className="pl-bar">
      <CompanyFilter companies={companiesOf(onBoard)} selected={picked} onChange={setPicked} />
      <input type="search" placeholder="Search title, company or e-mail subject" aria-label="Search your pipeline" value={find} onChange={(e) => setFind(e.target.value)} />
      <span className="small muted">{filtered ? `${shown.length} of ${onBoard.length}` : onBoard.length} {onBoard.length === 1 ? "job" : "jobs"}</span>
      {filtered && <button type="button" className="linkbtn" onClick={() => { setPicked([]); setFind(""); }}>Clear filters</button>}
    </div>}
    <div className="pl-board">{stages.map((s) => { const items = shown.filter((j) => j.stage === s); const isMin = mins[s] ?? !items.length; return (
      <div key={s} className={`pl-col st-${s}${over === s ? " over" : ""}${isMin ? " min" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(s); }} onDragLeave={() => setOver((o) => (o === s ? null : o))} onDrop={(e) => drop(s, e)}>
        <button className="pl-col-hd" onClick={() => setMins({ ...mins, [s]: !isMin })} aria-expanded={!isMin} aria-label={`${isMin ? "Expand" : "Minimise"} ${label(s)}`}><i className="dot" /><b>{label(s)}</b><span className="n">{items.length}</span></button>
        {!isMin && <div className="pl-col-bd">{!items.length && <div className="small muted pl-empty">Drop a job here</div>}
          {items.map((j) => <PipelineCard key={j.id} job={j} stages={data.stages} onOpen={() => setOpen(j.id)} onMail={() => setMailOf(j.id)} onMove={(stage) => set.mutate({ id: j.id, stage })} />)}</div>}</div>); })}</div>
    </>}
    {mailJob && <EmailDrawer job={mailJob} onClose={() => setMailOf(null)} />}
    {open != null && <JobDrawer id={open} onClose={() => setOpen(null)} />}
  </div>);
}
