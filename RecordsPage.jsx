import { useEffect, useMemo, useState, useCallback, memo } from "react";
import { Link } from "react-router-dom";
import GlassCard from "./GlassCard.jsx";
import { api } from "../api.js";

const PAGE_SIZE = 100;

function fmtCount(n) {
  return (n ?? 0).toLocaleString("fr-FR");
}

const ELOQUA_FIELD_LABELS = {
  ActivityType: "Activity Type",
  Id: "Id",
  ActivityDate: "Activity Date",
  ContactId: "Contact Id",
  ExternalId: "External Id",
  CampaignId: "Campaign Id",
  ExternalCampaignId: "CRM Campaign Id",
  CRMCampaignId: "CRM Campaign Id",
  CampaignName: "Campaign Name",
  EmailAddress: "Email Address",
  EmailRecipientId: "Email Recipient Id",
  AssetType: "Asset Type",
  AssetId: "Asset Id",
  AssetName: "Asset Name",
  SubjectLine: "Subject Line",
  EmailWebLink: "Email Web Link",
  EmailSendType: "Email Send Type",
  EmailDeploymentID: "Email Deployment Id",
  CampaignResponseDate: "Campaign Response Date",
  CampaignResponseMemberStatus: "Campaign Response Member Status",
  IpAddress: "Ip Address",
  VisitorId: "Visitor Id",
  VisitorExternalId: "Visitor External Id",
  EmailClickedThruLink: "Email ClickedThru Link",
  EmailClickthroughSavedId: "EmailClickthroughSavedId",
  SmtpErrorCode: "Smtp Error Code",
  SmtpStatusCode: "Smtp Status Code",
  SmtpMessage: "Smtp Message",
  RawData: "Raw Data",
  FormSubmitSavedId: "FormSubmitSavedId",
  WebVisitId: "WebVisitId",
  ReferrerUrl: "Referrer Url",
  Url: "Url",
  IsWebTrackingOptedIn: "Is WebTracking Opted In",
  LinkedToContactDate: "Linked To Contact Date",
  PageViewSavedId: "PageViewSavedId",
  Duration: "Duration",
  NumberOfPages: "Number Of Pages",
  FirstPageViewUrl: "First PageView Url",
  WebVisitSavedId: "WebVisitSavedId",
  ExternalAssetType: "External Asset Type",
  ExternalActivityType: "External Activity Type",
  ExternalAssetName: "External Asset Name",
};

function fieldLabel(key) {
  return ELOQUA_FIELD_LABELS[key] || key.replace(/([a-z])([A-Z])/g, "$1 $2");
}

function summarizeValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  const text = String(value);
  return text.length > 60 ? `${text.slice(0, 57)}…` : text;
}

const RecordRow = memo(function RecordRow({ record, onDelete, onError }) {
  const specificEntries = useMemo(() => {
    return Object.entries(record.raw_data_specific || {})
      .filter(([, value]) => value !== null && value !== undefined && value !== "")
      .slice(0, 2);
  }, [record.raw_data_specific]);

  const handleDelete = useCallback(async (event) => {
    event.stopPropagation();
    if (!window.confirm("Supprimer cette activité ?")) return;
    try {
      await api.deleteRecord(record.id);
      onDelete(record.id);
    } catch (err) {
      onError(err.message);
    }
  }, [record.id, onDelete, onError]);

  return (
    <tr className="border-b border-slate-100 hover:bg-slate-50 transition">
      <td className="px-4 py-2.5 font-mono text-xs text-slate-700">
        {record.activity_date?.slice(0, 19) || "—"}
      </td>
      <td className="px-4 py-2.5 text-xs font-mono text-slate-800">
        {record.activity_type}
      </td>
      <td className="px-4 py-2.5 font-mono text-xs text-slate-700">
        {record.contact_id || "—"}
      </td>
      <td className="px-4 py-2.5 text-xs font-body text-slate-700">
        {record.campaign_name || "—"}
      </td>
      <td className="px-4 py-2.5 align-top">
        <div className="max-w-[240px] space-y-1">
          {specificEntries.length > 0 ? (
            specificEntries.map(([key, value]) => (
              <div key={key} className="truncate text-[11px] leading-4">
                <span className="font-semibold uppercase tracking-[0.12em] text-slate-500">
                  {fieldLabel(key)}
                </span>
                <span className="ml-2 text-slate-700">{summarizeValue(value)}</span>
              </div>
            ))
          ) : (
            <span className="text-[11px] text-slate-400">—</span>
          )}
        </div>
      </td>
      <td className="px-4 py-2.5 font-mono text-xs text-slate-500">
        {record.eloqua_id}
      </td>
      <td className="px-4 py-2.5 text-right">
        <div className="flex justify-end gap-2">
          <Link
            to={`/records/${record.id}`}
            className="inline-flex items-center rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
          >
            Détail
          </Link>
          <button
            type="button"
            onClick={handleDelete}
            className="rounded-full border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-medium text-rose-600 transition hover:bg-rose-100"
          >
            ✕
          </button>
        </div>
      </td>
    </tr>
  );
});

export default function RecordsPage({ activityTypes: activityTypesProp }) {
  const [counts, setCounts] = useState([]);
  const [activityTypes, setActivityTypes] = useState(activityTypesProp || []);
  const [draftFilters, setDraftFilters] = useState({
    activity_type: "",
    contact_id: "",
    search: "",
    date_from: "",
    date_to: "",
  });
  const [filters, setFilters] = useState({
    activity_type: "",
    contact_id: "",
    search: "",
    date_from: "",
    date_to: "",
  });
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState(null);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [excludeDuplicates, setExcludeDuplicates] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState(null);

  useEffect(() => {
    api.recordCounts().then(setCounts).catch(() => {});
    api.listActivityTypes().then(setActivityTypes).catch(() => {});
  }, []);

  const fetchPage = useCallback(
    async (nextPage = 1, append = false) => {
      const isFirstPage = nextPage === 1;
      if (isFirstPage) {
        setLoading(true);
      } else {
        setLoadingMore(true);
      }
      setError(null);

      try {
        const params = { page: String(nextPage), page_size: String(PAGE_SIZE) };
        for (const [k, v] of Object.entries(filters)) {
          if (v) params[k] = v;
        }
        const result = await api.listRecords(params);
        const nextItems = result.items || [];
        setItems((prev) => (append ? [...prev, ...nextItems] : nextItems));
        setTotal(result.total || 0);
        setHasMore(nextPage * PAGE_SIZE < (result.total || 0));
      } catch (err) {
        setError(err.message);
      } finally {
        if (isFirstPage) setLoading(false);
        else setLoadingMore(false);
      }
    },
    [filters]
  );

  useEffect(() => {
    setPage(1);
    setItems([]);
    setHasMore(false);
    fetchPage(1, false);
  }, [filters, fetchPage]);

  function updateFilter(key, value) {
    setDraftFilters((prev) => ({ ...prev, [key]: value }));
  }

  function applyFilters() {
    setFilters({ ...draftFilters });
  }

  function clearFilters() {
    const emptyFilters = {
      activity_type: "",
      contact_id: "",
      search: "",
      date_from: "",
      date_to: "",
    };
    setDraftFilters(emptyFilters);
    setFilters(emptyFilters);
  }

  async function handleExport() {
    setExportError(null);
    setExporting(true);
    try {
      const params = { dedupe: excludeDuplicates ? "true" : "false" };
      for (const [k, v] of Object.entries(filters)) {
        if (v) params[k] = v;
      }
      await api.exportRecords(params);
    } catch (err) {
      setExportError(err.message);
    } finally {
      setExporting(false);
    }
  }

  const totalMigrated = useMemo(() => counts.reduce((s, c) => s + c.count, 0), [counts]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between gap-3 flex-wrap rounded-[28px] border border-slate-300 bg-slate-50/95 px-5 py-4 shadow-[0_18px_60px_-24px_rgba(15,23,42,0.2)] backdrop-blur">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.25em] text-slate-500">
            Explorateur de données
          </p>
          <h2 className="mt-1 font-display text-2xl font-semibold text-slate-900">
            Activités migrées
          </h2>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={async () => {
              if (!window.confirm("Supprimer toutes les activités affichées ?")) return;
              try {
                await api.deleteAllRecords();
                setItems([]);
                setTotal(0);
              } catch (err) {
                setError(err.message);
              }
            }}
            className="rounded-full border border-rose-200 bg-rose-50 px-4 py-2 text-sm font-medium text-rose-600 transition hover:bg-rose-100"
          >
            Tout supprimer
          </button>
          <Link
            to="/"
            className="rounded-full border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
          >
            ← Tableau de bord
          </Link>
        </div>
      </div>

      <GlassCard className="p-6 bg-slate-50/95 border-slate-300">
        <div className="flex items-center justify-between mb-5 flex-wrap gap-3">
          <div>
            <p className="mt-0.5 text-xs font-body text-slate-600">
              {fmtCount(totalMigrated)} lignes migrées au total
              {counts.length > 0 && (
                <span className="font-mono">
                  {" "}- {counts.map((c) => `${c.activity_type}: ${fmtCount(c.count)}`).join(" · ")}
                </span>
              )}
            </p>
            <p className="mt-1 text-sm font-medium text-slate-700">
              {fmtCount(total)} résultat{total > 1 ? "s" : ""} pour la sélection actuelle
            </p>
          </div>
        </div>

        <div className="grid gap-3 sm:grid-cols-4 mb-3">
          <select
            value={draftFilters.activity_type}
            onChange={(e) => updateFilter("activity_type", e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
          >
            <option value="">Tous les types</option>
            {activityTypes.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name}
              </option>
            ))}
          </select>

          <input
            type="text"
            placeholder="Contact ID"
            value={draftFilters.contact_id}
            onChange={(e) => updateFilter("contact_id", e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder-slate-400 font-mono outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
          />

          <input
            type="text"
            placeholder="Recherche (id, contact, campagne)"
            value={draftFilters.search}
            onChange={(e) => updateFilter("search", e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder-slate-400 font-body outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
          />

          <div className="grid grid-cols-2 gap-3">
            <input
              type="date"
              placeholder="Depuis (2024-01-01)"
              value={draftFilters.date_from}
              onChange={(e) => updateFilter("date_from", e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder-slate-400 font-mono outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
            />
            <input
              type="date"
              placeholder="Jusqu'à (2024-12-31)"
              value={draftFilters.date_to}
              onChange={(e) => updateFilter("date_to", e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 placeholder-slate-400 font-mono outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-100"
            />
          </div>
        </div>

        {/* Bouton d'application bien visible sous les champs de filtre */}
        <div className="flex flex-wrap items-center gap-3 mb-5 pb-5 border-b border-slate-200">
          <button
            type="button"
            onClick={applyFilters}
            className="rounded-lg bg-sky-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-sky-700"
          >
            Appliquer les filtres
          </button>
          <button
            type="button"
            onClick={clearFilters}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50"
          >
            Effacer
          </button>

          <div className="ml-auto flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-2 text-sm font-body text-slate-700 select-none">
              <input
                type="checkbox"
                checked={excludeDuplicates}
                onChange={(e) => setExcludeDuplicates(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-sky-600 focus:ring-sky-500"
              />
              Exclure les doublons (par Id Eloqua)
            </label>
            <button
              type="button"
              onClick={handleExport}
              disabled={exporting || total === 0}
              title={
                total === 0
                  ? "Aucun résultat à exporter pour la sélection actuelle"
                  : excludeDuplicates
                  ? "Exporter les résultats filtrés, sans doublons"
                  : "Exporter tous les résultats filtrés"
              }
              className="rounded-lg border border-emerald-300 bg-emerald-50 px-4 py-2.5 text-sm font-semibold text-emerald-700 shadow-sm transition hover:bg-emerald-100 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {exporting ? "Export en cours…" : "⬇ Exporter en Excel"}
            </button>
          </div>
        </div>

        {exportError && <p className="text-sm text-coral font-body mb-4">{exportError}</p>}
        {error && <p className="text-sm text-coral font-body mb-4">{error}</p>}

        <div className="overflow-x-auto rounded-xl border border-slate-300 bg-white">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wider font-body text-slate-500">
                <th className="px-4 py-3">Activity Date</th>
                <th className="px-4 py-3">Activity Type</th>
                <th className="px-4 py-3">Contact Id</th>
                <th className="px-4 py-3">Campaign Name</th>
                <th className="px-4 py-3">Eloqua Fields</th>
                <th className="px-4 py-3">Id</th>
                <th className="px-4 py-3"></th>
              </tr>
            </thead>
            <tbody>
              {!loading && items.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center font-body text-slate-500">
                    Aucune ligne ne correspond à ces filtres.
                  </td>
                </tr>
              )}
              {items.map((record) => (
                <RecordRow
                  key={record.id}
                  record={record}
                  onDelete={(id) => {
                    setItems((prev) => prev.filter((item) => item.id !== id));
                    setTotal((prev) => prev - 1);
                  }}
                  onError={setError}
                />
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-4 flex items-center justify-between text-xs font-mono text-slate-500">
          <p>
            {fmtCount(total)} résultat{total > 1 ? "s" : ""} · {items.length} affiché{items.length > 1 ? "s" : ""}
          </p>
          {!hasMore && items.length > 0 && <p>All loaded</p>}
        </div>

        {loading && (
          <div className="mt-4 text-center text-sm text-slate-500">Loading…</div>
        )}

        {hasMore && !loadingMore && (
          <div className="mt-4 flex justify-center">
            <button
              type="button"
              onClick={() => {
                const nextPage = page + 1;
                setPage(nextPage);
                fetchPage(nextPage, true);
              }}
              className="rounded-full border border-slate-300 bg-white px-6 py-2.5 text-sm font-medium text-slate-700 shadow-sm transition hover:bg-slate-50"
            >
              Load more &mdash; {fmtCount(total - items.length)} remaining
            </button>
          </div>
        )}

        {loadingMore && (
          <div className="mt-4 text-center text-sm text-slate-500">Loading more…</div>
        )}
      </GlassCard>
    </div>
  );
}
