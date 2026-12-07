/** Step 1: which companies. The filters start from your job preferences; "Find addresses" lists the next ones and looks
 * their addresses up. */
import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { CountryPicker } from "@/features/jobs/CountryPicker";
import { Pill } from "@/features/jobs/FilterPills";
import { flag } from "@/shared/lib/geo";
import { Switch } from "@/shared/ui/kit";
import { countMatches, getAdvertOptions, searchAdverts, startSearch, type Filters, type Options } from "./api";
import { errorText, Step } from "./common";

const ALL = 2000; // the most the list holds

function useDebounced<T>(value: T, ms = 350): T {
  const [v, setV] = useState(value);
  const key = JSON.stringify(value);
  useEffect(() => {
    const t = setTimeout(() => setV(JSON.parse(key) as T), ms);
    return () => clearTimeout(t);
  }, [key, ms]);
  return v;
}

export function FindStep({
  options,
  last,
  running,
  onStarted,
}: {
  options: Options;
  last: Filters | null;
  running: boolean;
  onStarted(): void;
}) {
  const [f, setF] = useState<Filters>(last ?? options.preferred);
  const [limit, setLimit] = useState(30);
  const set = (patch: Partial<Filters>) => setF((x) => ({ ...x, ...patch }));
  const term = useDebounced(f);
  const match = useQuery({ queryKey: ["outreach", "match", term], queryFn: () => countMatches(term) });
  const search = useMutation({
    mutationFn: () => startSearch({ ...f, limit }),
    onSuccess: onStarted,
    onError: (e) => toast.error(errorText(e)),
  });
  const total = match.data?.total ?? 0;
  const unsearched = match.data?.unsearched ?? 0;
  const start = () => {
    const n = Math.min(total, limit) + unsearched;
    const warning = `Search ${n} companies? It takes about ${Math.ceil(n / 10)} minutes or more and you can stop it. With a Tavily key, each company whose website shows no address uses one web search.`;
    if (n <= 100 || confirm(warning)) search.mutate();
  };
  // key by key: saved filters come back from the database with their keys in another order
  const fromPreferences = (Object.keys(options.preferred) as (keyof Filters)[]).every(
    (k) => JSON.stringify(f[k]) === JSON.stringify(options.preferred[k]),
  );
  const names = f.countries.map((c) => options.countries.find((o) => o.code === c)?.name ?? c);
  return (
    <Step
      n={1}
      title="Choose companies"
      hint={
        <>
          {fromPreferences ? "Filled from your " : "Changed from your "}
          <Link to="/profile">job preferences</Link>.
        </>
      }
      actions={
        !fromPreferences && (
          <button className="btn ghost small" onClick={() => setF(options.preferred)}>
            Use my preferences
          </button>
        )
      }
    >
      <div className="seg or-source" role="group" aria-label="Which companies">
        {(
          [
            ["all", "All companies"],
            ["following", `Watchlist (${options.sources.following})`],
            ["pipeline", `My pipeline (${options.sources.pipeline})`],
          ] as const
        ).map(([value, text]) => (
          <button
            key={value}
            className={f.source === value ? "on" : ""}
            aria-pressed={f.source === value}
            onClick={() => set(value === "all" ? { source: value } : { source: value, countries: [] })}
          >
            {text}
          </button>
        ))}
      </div>
      <div className="or-fields">
        <div className="or-field">
          <span>Countries</span>
          <div className="pills">
            <Pill
              name={f.countries.length ? "" : "Anywhere"}
              value={
                f.countries.length
                  ? `${f.countries.slice(0, 3).map(flag).join(" ")} ${names.length > 2 ? `${names.length} countries` : names.join(", ")}`
                  : undefined
              }
              on={!!f.countries.length}
            >
              <CountryPicker
                countries={options.countries.map((c) => ({ code: c.code, name: c.name, jobs: c.companies }))}
                selected={f.countries}
                onChange={(countries) => set({ countries })}
                clearLabel="Anywhere"
              />
            </Pill>
          </div>
        </div>
        <label className="or-field">
          <span>City</span>
          <input type="text" value={f.city} onChange={(e) => set({ city: e.target.value })} placeholder="Any" />
        </label>
        <label className="or-field">
          <span>Hiring in</span>
          <select value={f.domain} onChange={(e) => set({ domain: e.target.value })}>
            <option value="">Any area</option>
            {options.domains.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <label className="or-field">
          <span>Keyword</span>
          <input
            type="text"
            value={f.keyword}
            onChange={(e) => set({ keyword: e.target.value })}
            placeholder="AI, data…"
          />
        </label>
      </div>
      <div className="or-switches">
        <Switch checked={f.tech_only} onChange={(tech_only) => set({ tech_only })} label="Tech companies only" />
        <Switch
          checked={f.internships_only}
          onChange={(internships_only) => set({ internships_only })}
          label="With an open internship"
        />
        <Switch
          checked={f.sponsors_only}
          onChange={(sponsors_only) => set({ sponsors_only })}
          label="Visa sponsors only"
        />
        <Switch
          checked={f.skip_contacted}
          onChange={(skip_contacted) => set({ skip_contacted })}
          label="Skip companies I wrote to"
        />
        {!!f.sectors.length && (
          <button className="chip plain or-chipbtn" onClick={() => set({ sectors: [] })} title="Remove this filter">
            Hiring in {f.sectors.join(", ")} ✕
          </button>
        )}
      </div>
      <div className="or-go">
        <div className="or-grow">
          <b className="or-count">{match.isFetching ? "…" : total.toLocaleString()}</b> new companies match
          {f.tech_only && match.data ? `, ${match.data.known_tech.toLocaleString()} already known as tech` : ""}
          {!!match.data?.sample.length && (
            <div className="small muted or-sample">
              {match.data.sample.map((c) => c.name).join(" · ")}
              {total > match.data.sample.length ? " …" : ""}
            </div>
          )}
        </div>
        <select aria-label="How many to search" value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
          {[10, 30, 60, 100].map((n) => (
            <option key={n} value={n}>
              Next {n}
            </option>
          ))}
          <option value={ALL}>All {total.toLocaleString()}</option>
        </select>
        <button className="btn" disabled={running || search.isPending || (!total && !unsearched)} onClick={start}>
          {!total && unsearched ? `Finish ${unsearched}` : "Find addresses"}
        </button>
      </div>
      <Adverts countries={f.countries} city={f.city.split(",")[0].trim()} running={running} onStarted={onStarted} />
    </Step>
  );
}

function Adverts({
  countries,
  city,
  running,
  onStarted,
}: {
  countries: string[];
  city: string;
  running: boolean;
  onStarted(): void;
}) {
  const [chosen, setChosen] = useState("");
  const country = countries.includes(chosen) ? chosen : (countries[0] ?? "");
  const options = useQuery({
    queryKey: ["outreach", "adverts", country],
    queryFn: () => getAdvertOptions(country),
    enabled: !!country,
  });
  const [typed, setTyped] = useState<{ country: string; text: string } | null>(null);
  const text = typed?.country === country ? typed.text : (options.data?.words.join(", ") ?? "");
  const words = text
    .split(",")
    .map((w) => w.trim())
    .filter(Boolean)
    .slice(0, 8);
  const run = useMutation({
    mutationFn: () => searchAdverts({ country, city, words, per_word: 50 }),
    onSuccess: onStarted,
    onError: (e) => toast.error(errorText(e)),
  });
  return (
    <details className="or-more">
      <summary>Also collect addresses printed in job adverts</summary>
      {!country ? (
        <p className="small muted">Choose a country above first.</p>
      ) : options.data?.unavailable ? (
        <p className="small muted">{options.data.unavailable}</p>
      ) : (
        <>
          <div className="row">
            {countries.length > 1 && (
              <select aria-label="Advert country" value={country} onChange={(e) => setChosen(e.target.value)}>
                {countries.map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
            )}
            <input
              type="text"
              className="or-grow"
              aria-label="Search words"
              value={text}
              onChange={(e) => setTyped({ country, text: e.target.value })}
            />
            <button
              className="btn ghost small"
              disabled={running || run.isPending || !words.length}
              onClick={() => run.mutate()}
            >
              Search adverts
            </button>
          </div>
          <p className="small muted">
            Reads Indeed adverts of the last 30 days. Indeed's terms do not allow automated searching: use it lightly.
          </p>
        </>
      )}
    </details>
  );
}
