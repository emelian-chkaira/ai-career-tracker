import { Menu } from "@/shared/ui/kit";
import { Logo } from "@/features/jobs/JobCard";
import { FitBadge } from "@/features/fit/FitPanel";
import { COLOR } from "@/features/inbox/InboxPage";
import { label } from "@/shared/lib/format";
import { mailDay } from "./EmailDrawer";
import type { PipeJob } from "./pipeline";

const day = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "");

export function PipelineCard({ job: j, stages, onOpen, onMail, onMove }: { job: PipeJob; stages: string[]; onOpen(): void; onMail(): void; onMove(stage: string): void }) {
  const due = !!j.follow_up_at && new Date(j.follow_up_at) <= new Date();
  const mail = j.emails?.[0]; const more = (j.emails?.length ?? 0) - 1;
  const facts = [j.city || j.location, j.applied_at ? `applied ${day(j.applied_at)}` : null].filter(Boolean).join(" · ");
  return (
    <div className="pl-card" draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", String(j.id))}>
      <div className="pl-top"><Logo c={j.company} /><b className="pl-co">{j.company.name}</b>
        <Menu label={`Actions for ${j.title}`} trigger="⋯" items={[{ label: "Open details", onSelect: onOpen }, ...stages.filter((x) => x !== j.stage).map((x) => ({ label: `Move to ${label(x)}`, onSelect: () => onMove(x) }))]} /></div>
      <button type="button" className="pl-title" onClick={onOpen}>{j.title}</button>
      {facts && <div className="small muted">{facts}</div>}
      {(j.ai || j.follow_up_at) && <div className="pchips"><FitBadge ai={j.ai} />{j.follow_up_at && <span className={`chip ${due ? "bad" : "plain"}`} title={j.follow_up_note ?? ""}>⏰ {due ? "due " : "follow up "}{day(j.follow_up_at)}</span>}</div>}
      {mail && <button type="button" className="pl-mail" style={{ ["--c" as string]: COLOR[mail.category] ?? "var(--brand)" }} onClick={onMail} aria-label={`Read e-mail: ${mail.subject ?? j.title}`}>
        <span className="pl-mail-hd"><em>{label(mail.category)}</em><span>{mailDay(mail.received_at)}</span></span>
        <b>{mail.subject || "(no subject)"}</b>
        {mail.summary && <span className="pl-mail-sum">{mail.summary}</span>}
        <span className="pl-mail-go">✉ Read e-mail{more > 0 ? ` · ${more} more` : ""}</span>
      </button>}
    </div>);
}
