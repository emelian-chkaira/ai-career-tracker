/** Outreach: write to companies about an internship or a job, many at once (campaign) or one by one, and follow up. */
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { PageHeader, StatTiles } from "@/shared/ui";
import { Icon } from "@/shared/ui/Icon";
import { Tabs } from "@/shared/ui/kit";
import { getList, getMessages, getStatus, type Status } from "./api";
import { CampaignTab } from "./CampaignTab";
import { CompanyTab } from "./CompanyTab";
import { SentTab } from "./SentTab";

const SETTINGS = "/profile?tab=integrations";

export function OutreachPage() {
  const [params, setParams] = useSearchParams();
  const company = Number(params.get("company")) || null;
  const tab = params.get("tab") ?? (company ? "company" : "campaign");
  const go = (next: string, id: number | null = company) =>
    setParams({ tab: next, ...(id ? { company: String(id) } : {}) }, { replace: true });
  const status = useQuery({ queryKey: ["outreach", "status"], queryFn: getStatus });
  const list = useQuery({ queryKey: ["outreach", "list"], queryFn: getList });
  const messages = useQuery({ queryKey: ["outreach", "messages"], queryFn: getMessages });
  const s = status.data;
  const rows = list.data?.rows;
  const sent = messages.data?.filter((m) => m.status === "sent");
  const open = (id: number) => go("company", id);
  return (
    <div className="stack or-page">
      <PageHeader
        eyebrow="My search"
        icon={<Icon name="send" size={17} />}
        title="Outreach"
        subtitle="Ask companies for an internship or a job. E-mails go from your own Gmail, one per company, only when you press send."
        actions={
          <>
            {s && (
              <span className={`chip ${s.gmail.length ? "ok" : "warn"}`}>{s.gmail[0] ?? "Gmail not connected"}</span>
            )}
            <Link className="btn ghost small" to={SETTINGS}>
              Outreach settings
            </Link>
          </>
        }
      />
      <StatTiles
        compact
        stats={[
          { label: "Companies in your list", value: rows?.length, onClick: () => go("campaign") },
          { label: "With an address", value: rows?.filter((r) => r.to).length, onClick: () => go("campaign") },
          {
            label: "E-mails sent",
            value: sent?.length,
            hint: s ? `${s.sent_today} of ${s.daily_cap} sent today` : undefined,
            onClick: () => go("sent"),
          },
          { label: "Replies", value: sent?.filter((m) => m.replied).length, onClick: () => go("sent") },
          { label: "Follow-ups due", value: s?.follow_ups_due, onClick: () => go("sent") },
        ]}
      />
      {s && <Setup s={s} />}
      <Tabs
        value={tab}
        onValueChange={(v) => go(v)}
        tabs={[
          { value: "campaign", label: "Campaign", content: <CampaignTab status={s} onOpen={open} /> },
          { value: "company", label: "One company", content: <CompanyTab id={company} status={s} onPick={open} /> },
          { value: "sent", label: "Sent", content: <SentTab onOpen={open} /> },
        ]}
      />
    </div>
  );
}

/** What is still missing before an e-mail can go out. */
function Setup({ s }: { s: Status }) {
  const todo = [
    !s.gmail.length && ["Connect Gmail", "/inbox"],
    !s.cv_file && ["Upload the CV PDF to attach", SETTINGS],
    !s.has_cv_profile && ["Add your CV in CV Studio", "/cv"],
    !s.ai && ["Choose an AI model (optional)", "/profile?tab=ai"],
  ].filter(Boolean) as [string, string][];
  if (!todo.length) return null;
  return (
    <div className="or-setup">
      <b>Before you start</b>
      {todo.map(([text, to]) => (
        <Link key={to + text} className="chip warn" to={to}>
          {text} →
        </Link>
      ))}
    </div>
  );
}
