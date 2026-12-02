import { Icon } from "@/shared/ui/Icon";
import { usePersisted } from "@/shared/ui/kit";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { label } from "@/shared/lib/format";
import { useSetStage } from "@/features/jobs/api";
import { JobDrawer } from "@/features/jobs/JobDrawer";
import { useStats } from "@/features/track/api";
import { AlertsPage } from "@/features/alerts/AlertsPage";
import { byAttention, companiesOf, filterPipeline } from "./pipeline";
import { CompanyFilter } from "./CompanyFilter";
import { EmailDrawer } from "./EmailDrawer";
import { PipelineRow } from "./PipelineRow";
import { getPipeline } from "./api";

/** The few numbers worth a glance. */
function Stats() {
  const { data: s } = useStats(30);
  if (!s || !s.total) return null;
  return (
    <dl className="pl-stats">
      <div>
        <dt>Active</dt>
        <dd>{s.active}</dd>
      </div>
      <div>
        <dt>Heard back</dt>
        <dd>{s.response_rate == null ? "–" : `${Math.round(s.response_rate * 100)}%`}</dd>
      </div>
      <div>
        <dt>Average reply</dt>
        <dd>{s.avg_days_to_response == null ? "–" : `${s.avg_days_to_response} days`}</dd>
      </div>
      <div className={s.follow_ups_due ? "due" : ""}>
        <dt>Follow-ups due</dt>
        <dd>{s.follow_ups_due}</dd>
      </div>
    </dl>
  );
}

export function PipelinePage() {
  const { data } = useQuery({ queryKey: ["pipeline"], queryFn: () => getPipeline() });
  const set = useSetStage();
  const [view, setView] = useState<"board" | "alerts">("board");
  const [open, setOpen] = useState<number | null>(null);
  const [over, setOver] = useState<string | null>(null);
  const [stage, setStage] = usePersisted("pipeline:stage", "all");
  const [closed, setClosed] = usePersisted<Record<string, boolean>>("pipeline:closed", {});
  const [picked, setPicked] = useState<string[]>([]);
  const [find, setFind] = useState("");
  const [mailOf, setMailOf] = useState<number | null>(null);
  const [wide, setWide] = useState<number[]>([]);
  if (!data) return <p className="muted">Loading…</p>;
  const stages = data.stages.filter((s) => s !== "skipped");
  const mine = data.items.filter((j) => stages.includes(j.stage ?? ""));
  const shown = filterPipeline(mine, picked, find);
  const filtered = !!picked.length || !!find.trim();
  const current = stages.includes(stage) ? stage : "all";
  const groups = byAttention(current === "all" ? stages : [current])
    .map((s) => ({ stage: s, items: shown.filter((j) => j.stage === s) }))
    .filter((g) => g.items.length);
  const shownIds = groups.flatMap((g) => g.items.map((j) => j.id));
  const allWide = !!shownIds.length && shownIds.every((id) => wide.includes(id));
  const mailJob = data.items.find((j) => j.id === mailOf);
  const drop = (s: string, e: React.DragEvent) => {
    e.preventDefault();
    setOver(null);
    const id = Number(e.dataTransfer.getData("text/plain"));
    const j = data.items.find((x) => x.id === id);
    if (j && j.stage !== s) set.mutate({ id, stage: s });
  };
  return (
    <div className="pl-page">
      <div className="pl-head">
        <div>
          <h1 className="ph-title">
            <span className="ph-icon" aria-hidden>
              <Icon name="pipeline" size={17} />
            </span>
            Pipeline
          </h1>
        </div>
        {view === "board" && <Stats />}
        <div className="seg" role="tablist" aria-label="Pipeline view">
          <button
            role="tab"
            aria-selected={view === "board"}
            className={view === "board" ? "on" : ""}
            onClick={() => setView("board")}
          >
            Applications
          </button>
          <button
            role="tab"
            aria-selected={view === "alerts"}
            className={view === "alerts" ? "on" : ""}
            onClick={() => setView("alerts")}
          >
            Saved searches & alerts
          </button>
        </div>
      </div>
      {view === "alerts" ? (
        <AlertsPage />
      ) : (
        <>
          {!data.items.length && (
            <div className="card empty">Open a job and choose a pipeline stage to start tracking.</div>
          )}
          {!!mine.length && (
            <>
              <div className="pl-stages" role="group" aria-label="Show a stage">
                <button
                  type="button"
                  className={current === "all" ? "on" : ""}
                  aria-pressed={current === "all"}
                  onClick={() => setStage("all")}
                >
                  <b>{shown.length}</b>
                  <span>All</span>
                </button>
                {stages.map((s) => {
                  const n = shown.filter((j) => j.stage === s).length;
                  return (
                    <button
                      key={s}
                      type="button"
                      className={`st-${s}${current === s ? " on" : ""}${over === s ? " over" : ""}${n ? "" : " none"}`}
                      aria-pressed={current === s}
                      onClick={() => setStage(s)}
                      onDragOver={(e) => {
                        e.preventDefault();
                        setOver(s);
                      }}
                      onDragLeave={() => setOver((o) => (o === s ? null : o))}
                      onDrop={(e) => drop(s, e)}
                    >
                      <b>{n}</b>
                      <span>{label(s)}</span>
                    </button>
                  );
                })}
              </div>
              <div className="pl-bar">
                <CompanyFilter companies={companiesOf(mine)} selected={picked} onChange={setPicked} />
                <input
                  type="search"
                  placeholder="Search title, company or e-mail subject"
                  aria-label="Search your pipeline"
                  value={find}
                  onChange={(e) => setFind(e.target.value)}
                />
                <button
                  type="button"
                  className="linkbtn"
                  onClick={() => setWide(allWide ? [] : shownIds)}
                  aria-label={allWide ? "Collapse all cards" : "Expand all cards"}
                >
                  {allWide ? "Collapse all" : "Expand all"}
                </button>
                {filtered && (
                  <>
                    <span className="small muted">
                      {shown.length} of {mine.length} jobs
                    </span>
                    <button
                      type="button"
                      className="linkbtn"
                      onClick={() => {
                        setPicked([]);
                        setFind("");
                      }}
                    >
                      Clear filters
                    </button>
                  </>
                )}
              </div>
              {!groups.length && (
                <div className="card empty">
                  {filtered ? "No job matches these filters." : `Nothing in ${label(current)} yet.`}
                </div>
              )}
              {groups.map((g) => {
                const isClosed = current === "all" && !!closed[g.stage];
                return (
                  <section key={g.stage} className={`pl-group st-${g.stage}`}>
                    <button
                      type="button"
                      className="pl-group-hd"
                      onClick={() => setClosed({ ...closed, [g.stage]: !isClosed })}
                      disabled={current !== "all"}
                      aria-expanded={!isClosed}
                      aria-label={`${isClosed ? "Expand" : "Minimise"} ${label(g.stage)}`}
                    >
                      <i aria-hidden />
                      <b>{label(g.stage)}</b>
                      <span className="n">{g.items.length}</span>
                      {current === "all" && (
                        <span className="chev" aria-hidden>
                          {isClosed ? "▸" : "▾"}
                        </span>
                      )}
                    </button>
                    {!isClosed && (
                      <ul>
                        {g.items.map((j) => (
                          <PipelineRow
                            key={j.id}
                            job={j}
                            stages={data.stages}
                            onOpen={() => setOpen(j.id)}
                            onMail={() => setMailOf(j.id)}
                            onMove={(to) => set.mutate({ id: j.id, stage: to })}
                            expanded={wide.includes(j.id)}
                            onToggle={() =>
                              setWide(wide.includes(j.id) ? wide.filter((x) => x !== j.id) : [...wide, j.id])
                            }
                          />
                        ))}
                      </ul>
                    )}
                  </section>
                );
              })}
            </>
          )}
        </>
      )}
      {mailJob && <EmailDrawer job={mailJob} onClose={() => setMailOf(null)} />}
      {open != null && <JobDrawer id={open} onClose={() => setOpen(null)} />}
    </div>
  );
}
