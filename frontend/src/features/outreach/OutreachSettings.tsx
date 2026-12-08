/** Outreach's part of Settings → Integrations: what every e-mail carries, and the keys of the optional lookup services. */
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Section } from "@/features/profile/Section";
import { deleteCv, getStatus, saveSettings, uploadCv, type SettingsIn, type Status } from "./api";
import { errorText } from "./common";

const SERVICES = [
  {
    key: "tavily_key",
    saved: "web",
    name: "Tavily",
    use: "Searches the web for the addresses a company's website does not show. Free: 1,000 searches a month, no card.",
    link: "https://app.tavily.com",
  },
  {
    key: "zerobounce_key",
    saved: "checker",
    name: "ZeroBounce",
    use: "Checks that a mailbox exists before you write to it. 100 free checks a month, then paid.",
    link: "https://www.zerobounce.net/members/API",
  },
  {
    key: "hunter_key",
    saved: "hunter",
    name: "Hunter.io",
    use: "A second source of addresses. Small free monthly allowance.",
    link: "https://hunter.io/api-keys",
  },
] as const;

function useSave(done: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SettingsIn) => saveSettings(body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["outreach"] });
      toast.success(done);
    },
    onError: (e) => toast.error(errorText(e)),
  });
}

export function OutreachSettings() {
  const status = useQuery({ queryKey: ["outreach", "status"], queryFn: getStatus });
  if (!status.data) return null;
  return (
    <>
      <Sending s={status.data} />
      <Section
        title="Address lookup keys"
        hint="Optional. Each key is stored encrypted on the server and never shown again. The company's name or domain, or the address to check, is sent to that service."
      >
        {SERVICES.map((x) => (
          <KeyRow key={x.key} service={x} saved={status.data[x.saved]} />
        ))}
      </Section>
    </>
  );
}

function KeyRow({ service, saved }: { service: (typeof SERVICES)[number]; saved: boolean }) {
  const [value, setValue] = useState("");
  const save = useSave(`${service.name} key saved`);
  const remove = useSave(`${service.name} key removed`);
  return (
    <form
      className="or-key"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate({ [service.key]: value.trim() }, { onSuccess: () => setValue("") });
      }}
    >
      <div className="or-key-head">
        <b>{service.name}</b>
        <span className={`chip ${saved ? "ok" : "plain"}`}>{saved ? "saved" : "not set"}</span>
        <a className="small" href={service.link} target="_blank" rel="noreferrer">
          Get a key ↗
        </a>
      </div>
      <div className="small muted">{service.use}</div>
      <div className="row">
        <input
          type="password"
          className="or-grow"
          aria-label={`${service.name} API key`}
          autoComplete="off"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder={saved ? "Paste a new key to replace it" : "Paste your API key"}
        />
        <button className="btn small" disabled={!value.trim() || save.isPending}>
          Save
        </button>
        {saved && (
          <button type="button" className="btn ghost small" onClick={() => remove.mutate({ [service.key]: "" })}>
            Remove
          </button>
        )}
      </div>
    </form>
  );
}

function Sending({ s }: { s: Status }) {
  const qc = useQueryClient();
  const [cap, setCap] = useState(s.daily_cap);
  const [signature, setSignature] = useState(s.signature);
  const save = useSave("Saved");
  const changed = () => qc.invalidateQueries({ queryKey: ["outreach"] });
  const upload = useMutation({
    mutationFn: uploadCv,
    onSuccess: () => {
      changed();
      toast.success("CV saved");
    },
    onError: (e) => toast.error(errorText(e)),
  });
  const drop = useMutation({ mutationFn: deleteCv, onSuccess: changed });
  return (
    <Section title="Outreach e-mails" hint="Used by every e-mail you send from the Outreach page.">
      <div className="or-field">
        <span>CV to attach (PDF, under 5 MB)</span>
        <div className="row">
          <span className="small">
            {s.cv_file ? `${s.cv_file.name} (${Math.round(s.cv_file.size / 1024)} KB)` : "None yet"}
          </span>
          <input
            type="file"
            accept="application/pdf"
            aria-label="CV PDF"
            onChange={(e) => e.target.files?.[0] && upload.mutate(e.target.files[0])}
          />
          {s.cv_file && (
            <button type="button" className="btn ghost small" onClick={() => drop.mutate()}>
              Remove
            </button>
          )}
        </div>
      </div>
      <label className="or-field">
        <span>Most e-mails per day (10 to 15 keeps your Gmail out of spam filters)</span>
        <input type="number" min={1} max={100} value={cap} onChange={(e) => setCap(Number(e.target.value))} />
      </label>
      <label className="or-field">
        <span>Signature, added under every e-mail</span>
        <textarea
          rows={4}
          value={signature}
          onChange={(e) => setSignature(e.target.value)}
          placeholder={"Portfolio: https://…\nLinkedIn: https://…"}
        />
      </label>
      <div>
        <button
          className="btn small"
          disabled={save.isPending}
          onClick={() => save.mutate({ daily_cap: cap, signature })}
        >
          Save
        </button>
      </div>
    </Section>
  );
}
