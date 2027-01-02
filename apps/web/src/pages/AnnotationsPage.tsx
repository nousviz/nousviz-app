import { apiFetch } from "@/lib/api";
import { useState, useEffect, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { useMarkBootReadyOnMount } from "@/components/layout/BootCoordinator";
import {
  MessageSquareText,
  Plus,
  Pin,
  Calendar,
  Tag,
  X,
  AlertTriangle,
  Info,
  AlertCircle,
  Trash2,
  Archive,
  Database,
  Plug,
  Globe,
  RotateCcw, SearchX
} from "lucide-react";
import { cn, formatStatus } from "@/lib/utils";
import {
  listAnnotations,
  createAnnotation,
  updateAnnotation,
  deleteAnnotation,
  type Annotation,
  type AnnotationCreate,
} from "@/lib/annotations";
import { buttonVariants } from "@/components/ui/Button";
import { inputVariants } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeader";
import { badgeVariants } from "@/components/ui/Badge";
import { useConfirm } from "@/components/ui/ConfirmProvider";
import { useToast } from "@/components/ui/Toast";
import { EmptyState } from "@/components/ui/EmptyState";

// ── Constants ────────────────────────────────────────────────────────

const CATEGORIES = [
  { value: "note", label: "Note", icon: MessageSquareText },
  { value: "incident", label: "Incident", icon: AlertTriangle },
  { value: "deployment", label: "Deployment", icon: Globe },
  { value: "update", label: "Update", icon: Info },
  { value: "campaign", label: "Campaign", icon: Tag },
  { value: "terms_change", label: "Terms Change", icon: AlertCircle },
];

const SEVERITIES = [
  { value: "info", label: "Info", color: "text-info-foreground bg-info/10" },
  { value: "warning", label: "Warning", color: "text-warning-foreground bg-warning/10" },
  { value: "critical", label: "Critical", color: "text-danger-foreground bg-danger/10" },
];

// PLUGINS loaded dynamically from API — see useEffect in CreateAnnotationForm

// ── Create Form ──────────────────────────────────────────────────────

function CreateAnnotationForm({
  onCreated,
  onCancel,
}: {
  onCreated: () => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState<AnnotationCreate>({
    title: "",
    description: "",
    category: "note",
    severity: "info",
    date_start: new Date().toISOString().slice(0, 10),
    plugin_id: "",
    dataset: "",
    tags: [],
    pinned: false,
  });
  const [tagInput, setTagInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [installedPlugins, setInstalledPlugins] = useState<{ id: string; label: string }[]>([]);
  const [pluginDatasets, setPluginDatasets] = useState<string[]>([]);

  useEffect(() => {
    apiFetch("/api/plugins")
      .then(r => r.json())
      .then(d => {
        const plugins = (d.plugins || []).map((p: { id: string; display_name?: string }) => ({
          id: p.id,
          label: p.display_name || p.id,
        }));
        setInstalledPlugins(plugins);
      })
      .catch((err) => console.error("AnnotationsPage: failed to load installed plugins (form)", err));
  }, []);

  useEffect(() => {
    if (!form.plugin_id) { setPluginDatasets([]); return; }
    fetch(`/api/plugins/${form.plugin_id}`)
      .then(r => r.json())
      .then(d => {
        const datasets = (d.datasets || []).map((ds: { name: string }) => ds.name);
        setPluginDatasets(datasets);
        if (datasets.length > 0) setForm(f => ({ ...f, dataset: datasets[0] }));
        else setForm(f => ({ ...f, dataset: "" }));
      })
      .catch(() => setPluginDatasets([]));
  }, [form.plugin_id]);

  const handleSubmit = async () => {
    if (!form.title || !form.date_start) return;
    setSaving(true);
    // Flush any pending tag that hasn't been added via Enter yet
    const finalTags = tagInput.trim()
      ? [...(form.tags || []), ...(form.tags?.includes(tagInput.trim()) ? [] : [tagInput.trim()])]
      : form.tags || [];
    try {
      await createAnnotation({
        ...form,
        tags: finalTags,
        plugin_id: form.plugin_id || undefined,
        dataset: form.dataset || undefined,
        date_end: form.date_end || undefined,
      });
      onCreated();
    } catch {
      // error handled in UI
    } finally {
      setSaving(false);
    }
  };

  const addTag = () => {
    if (tagInput.trim() && !form.tags?.includes(tagInput.trim())) {
      setForm({ ...form, tags: [...(form.tags || []), tagInput.trim()] });
      setTagInput("");
    }
  };

  return (
    <div className="bg-card rounded-lg border border-border p-5 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-display text-sm text-foreground">New Annotation</h3>
        <button onClick={onCancel} className="text-muted-foreground hover:text-foreground">
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Title */}
      <input
        type="text"
        value={form.title}
        onChange={(e) => setForm({ ...form, title: e.target.value })}
        placeholder="What happened?"
        className={cn(inputVariants({ size: "lg" }), "w-full")}
      />

      {/* Description */}
      <textarea
        value={form.description || ""}
        onChange={(e) => setForm({ ...form, description: e.target.value })}
        placeholder="Add details (optional)..."
        rows={3}
        className={cn(inputVariants({ size: "area" }), "w-full resize-none")}
      />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {/* Category */}
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">Category</label>
          <select
            value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}
            className={cn(inputVariants({ size: "md" }), "w-full")}
          >
            {CATEGORIES.map((c) => (
              <option key={c.value} value={c.value}>{c.label}</option>
            ))}
          </select>
        </div>

        {/* Severity */}
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">Severity</label>
          <select
            value={form.severity}
            onChange={(e) => setForm({ ...form, severity: e.target.value })}
            className={cn(inputVariants({ size: "md" }), "w-full")}
          >
            {SEVERITIES.map((s) => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>
        </div>

        {/* Date start */}
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">Date</label>
          <input
            type="date"
            value={form.date_start}
            onChange={(e) => setForm({ ...form, date_start: e.target.value })}
            className={cn(inputVariants({ size: "md" }), "w-full")}
          />
        </div>

        {/* Date end (optional) */}
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">End date (range)</label>
          <input
            type="date"
            value={form.date_end || ""}
            onChange={(e) => setForm({ ...form, date_end: e.target.value || undefined })}
            className={cn(inputVariants({ size: "md" }), "w-full")}
          />
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3">
        {/* Plugin scope */}
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">Plugin scope</label>
          <select
            value={form.plugin_id || ""}
            onChange={(e) => setForm({ ...form, plugin_id: e.target.value })}
            className={cn(inputVariants({ size: "md" }), "w-full")}
          >
            <option value="">Global (all plugins)</option>
            {installedPlugins.map((p) => (
              <option key={p.id} value={p.id}>{p.label}</option>
            ))}
          </select>
        </div>

        {/* Dataset */}
        <div>
          <label className="text-xs text-muted-foreground mb-1 block">Dataset (optional)</label>
          {pluginDatasets.length > 0 ? (
            <select
              value={form.dataset || ""}
              onChange={(e) => setForm({ ...form, dataset: e.target.value })}
              className={cn(inputVariants({ size: "md" }), "w-full font-mono-deck")}
            >
              <option value="">— none —</option>
              {pluginDatasets.map(ds => (
                <option key={ds} value={ds}>{ds}</option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              value={form.dataset || ""}
              onChange={(e) => setForm({ ...form, dataset: e.target.value })}
              placeholder={form.plugin_id ? "No datasets declared" : "Select a plugin first"}
              disabled={!!form.plugin_id && pluginDatasets.length === 0}
              className={cn(inputVariants({ size: "md" }), "w-full font-mono-deck")}
            />
          )}
        </div>
      </div>

      {/* Tags */}
      <div>
        <label className="text-xs text-muted-foreground mb-1 block">Tags</label>
        <div className="flex items-center gap-2 flex-wrap">
          {(form.tags || []).map((tag) => (
            <span
              key={tag}
              className="text-xs px-2 py-0.5 rounded-full bg-primary/10 text-primary flex items-center gap-1"
            >
              {tag}
              <button onClick={() => setForm({ ...form, tags: form.tags?.filter((t) => t !== tag) })}>
                <X className="w-2.5 h-2.5" />
              </button>
            </span>
          ))}
          <div className="flex items-center gap-1">
            <input
              type="text"
              value={tagInput}
              onChange={(e) => setTagInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addTag())}
              placeholder="Add tag..."
              className={cn(inputVariants({ size: "xs" }), "w-[100px]")}
            />
            {tagInput.trim() && (
              <button
                onClick={addTag}
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                +
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Pin + Submit */}
      <div className="flex items-center justify-between pt-2">
        <label className="flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
          <input
            type="checkbox"
            checked={form.pinned}
            onChange={(e) => setForm({ ...form, pinned: e.target.checked })}
            className="rounded-md"
          />
          <Pin className="w-3 h-3" /> Pin to dashboards
        </label>
        <div className="flex items-center gap-2">
          <button onClick={onCancel} className={buttonVariants({ variant: "ghost", size: "md" })}>
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={!form.title || saving}
            className={buttonVariants({ variant: "primary", size: "md" })}
          >
            {saving ? "Saving..." : "Create Annotation"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Annotation Card ──────────────────────────────────────────────────

function AnnotationCard({
  annotation,
  onUpdate,
  onDelete,
}: {
  annotation: Annotation;
  onUpdate: () => void;
  onDelete: () => void;
}) {
  const cat = CATEGORIES.find((c) => c.value === annotation.category);
  const sev = SEVERITIES.find((s) => s.value === annotation.severity);
  const CatIcon = cat?.icon || MessageSquareText;
  const confirm = useConfirm();
  const toast = useToast();

  const handlePin = async () => {
    await updateAnnotation(annotation.id, { pinned: !annotation.pinned });
    onUpdate();
  };

  const handleArchive = async () => {
    await updateAnnotation(annotation.id, { archived: true });
    onUpdate();
  };

  const handleRestore = async () => {
    await updateAnnotation(annotation.id, { archived: false });
    onUpdate();
  };

  // The API archives a live annotation on delete (it can be restored) and
  // removes an archived one for good. The dialog says which will happen.
  // Before, the first click on a live row's trash icon armed the delete with
  // no visible change, so the second click seemed to delete instantly.
  const handleDelete = async () => {
    const permanent = annotation.archived;
    const ok = await confirm({
      title: permanent ? "Delete this annotation permanently?" : "Delete this annotation?",
      message: permanent
        ? `"${annotation.title}" will be removed for good. This can't be undone.`
        : `"${annotation.title}" moves to the archive. You can restore it or delete it permanently from there (Show archived).`,
      confirmLabel: permanent ? "Delete permanently" : "Delete",
    });
    if (!ok) return;
    try {
      await deleteAnnotation(annotation.id, permanent);
      toast.success(permanent ? "Annotation deleted" : "Annotation moved to the archive", annotation.title);
      onDelete();
    } catch (e) {
      toast.error("Couldn't delete the annotation", e instanceof Error ? e.message : undefined);
    }
  };

  return (
    <div
      className={cn(
        "bg-card rounded-lg border p-4",
        annotation.archived ? "border-border opacity-60" : annotation.pinned ? "border-primary/30" : "border-border"
      )}
    >
      <div className="flex items-start gap-3">
        {/* Icon */}
        <div className={cn("h-8 w-8 rounded-md flex items-center justify-center shrink-0 mt-0.5", annotation.archived ? "bg-secondary text-muted-foreground" : sev?.color)}>
          <CatIcon className="w-4 h-4" />
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <h3 className={cn("font-display text-sm", annotation.archived ? "text-muted-foreground line-through" : "text-foreground")}>{annotation.title}</h3>
            {annotation.archived && (
              <span className={badgeVariants({ tone: "neutral" })}>
                <Archive className="w-2.5 h-2.5" /> Archived
              </span>
            )}
            {!annotation.archived && annotation.pinned && <Pin className="w-3 h-3 text-primary" />}
            {!annotation.archived && (
              <span className={cn("text-[11px] px-1.5 py-0.5 rounded-full", sev?.color)}>
                {annotation.severity}
              </span>
            )}
            {(cat?.label || annotation.category) && (
              <span className={badgeVariants({ tone: "neutral" })}>
                {cat?.label ?? formatStatus(annotation.category)}
              </span>
            )}
          </div>

          {annotation.description && (
            <p className="text-xs text-muted-foreground font-body mt-1 line-clamp-2">
              {annotation.description}
            </p>
          )}

          <div className="flex items-center gap-3 mt-2 flex-wrap">
            {/* Date */}
            <span className="text-xs text-muted-foreground flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              {annotation.date_start}
              {annotation.date_end && annotation.date_end !== annotation.date_start && (
                <> → {annotation.date_end}</>
              )}
            </span>

            {/* Scope */}
            {annotation.plugin_id && (
              <span className="text-xs text-muted-foreground flex items-center gap-1">
                <Plug className="w-3 h-3" />
                {annotation.plugin_id}
              </span>
            )}
            {annotation.dataset && (
              <span className="text-xs text-muted-foreground flex items-center gap-1 font-mono-deck">
                <Database className="w-3 h-3" />
                {annotation.dataset}
              </span>
            )}
            {!annotation.plugin_id && !annotation.dataset && (
              <span className="text-xs text-muted-foreground flex items-center gap-1">
                <Globe className="w-3 h-3" /> Global
              </span>
            )}

            {/* Tags */}
            {(annotation.tags || []).map((tag) => (
              <span key={tag} className="text-[11px] px-1.5 py-0.5 rounded-full bg-primary/10 text-primary">
                {tag}
              </span>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1 shrink-0">
          {annotation.archived ? (
            <>
              <button
                onClick={handleRestore}
                className={buttonVariants({ variant: "ghost", size: "sm" })}
                title="Restore annotation"
              >
                <RotateCcw className="w-3 h-3" /> Restore
              </button>
              <button
                onClick={handleDelete}
                className="h-7 px-2 rounded-md flex items-center gap-1 text-xs transition-colors text-muted-foreground hover:text-danger-foreground hover:bg-danger/10"
                title="Delete permanently"
              >
                <Trash2 className="w-3 h-3" />
                Delete
              </button>
            </>
          ) : (
            <>
              <button
                onClick={handlePin}
                className={cn(
                  "h-7 w-7 rounded-md flex items-center justify-center transition-colors",
                  annotation.pinned ? "text-primary" : "text-muted-foreground hover:text-foreground"
                )}
                title={annotation.pinned ? "Unpin" : "Pin to dashboards"}
              >
                <Pin className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={handleArchive}
                className={buttonVariants({ variant: "ghost", size: "icon" })}
                title="Archive"
              >
                <Archive className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={handleDelete}
                className="h-7 w-7 rounded-md flex items-center justify-center text-muted-foreground hover:text-danger-foreground transition-colors"
                title="Delete"
                aria-label={`Delete ${annotation.title}`}
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

// ── Main Page ────────────────────────────────────────────────────────

export default function AnnotationsPage() {
  useMarkBootReadyOnMount();
  const [annotations, setAnnotations] = useState<Annotation[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);

  // /annotations?new=1 (the search palette's "Add an annotation") opens the form.
  const [searchParams, setSearchParams] = useSearchParams();
  useEffect(() => {
    if (searchParams.get("new") !== "1") return;
    setShowForm(true);
    setSearchParams((p) => { p.delete("new"); return p; }, { replace: true });
  }, [searchParams, setSearchParams]);
  const [filterCategory, setFilterCategory] = useState("");
  const [filterPlugin, setFilterPlugin] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [installedPlugins, setInstalledPlugins] = useState<{ value: string; label: string }[]>([]);

  useEffect(() => {
    apiFetch("/api/plugins")
      .then(r => r.json())
      .then(d => {
        setInstalledPlugins(
          (d.plugins || []).map((p: { id: string; display_name?: string }) => ({
            value: p.id,
            label: p.display_name || p.id,
          }))
        );
      })
      .catch((err) => console.error("AnnotationsPage: failed to load installed plugins (filter)", err));
  }, []);

  const fetch = useCallback(async () => {
    setLoading(true);
    try {
      const data = await listAnnotations({
        category: filterCategory || undefined,
        plugin_id: filterPlugin || undefined,
        include_archived: showArchived || undefined,
      });
      setAnnotations(data);
    } catch {
      setAnnotations([]);
    } finally {
      setLoading(false);
    }
  }, [filterCategory, filterPlugin, showArchived]);

  useEffect(() => { fetch(); }, [fetch]);

  return (
    <div className="max-w-[1000px] space-y-6">
      <PageHeader
        description="Add context to your data — mark events, incidents, and changes that affect your metrics."
        actions={
          <>
            {!showForm && (
              <button
                onClick={() => setShowForm(true)}
                className={buttonVariants({ variant: "primary", size: "md" })}
              >
                <Plus className="w-4 h-4" /> Add Annotation
              </button>
            )}
          </>
        }
      />

      {/* Create form */}
      {showForm && (
        <CreateAnnotationForm
          onCreated={() => { setShowForm(false); fetch(); }}
          onCancel={() => setShowForm(false)}
        />
      )}

      {/* Filters */}
      <div className="flex items-center gap-2 flex-wrap">
        <select
          value={filterCategory}
          onChange={(e) => setFilterCategory(e.target.value)}
          className={inputVariants({ size: "sm" })}
        >
          <option value="">All categories</option>
          {CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>{c.label}</option>
          ))}
        </select>
        <select
          value={filterPlugin}
          onChange={(e) => setFilterPlugin(e.target.value)}
          className={inputVariants({ size: "sm" })}
        >
          <option value="">All plugins</option>
          {installedPlugins.map((p) => (
            <option key={p.value} value={p.value}>{p.label}</option>
          ))}
        </select>
        <button
          onClick={() => setShowArchived(v => !v)}
          className={cn(
            "h-8 px-3 rounded-md text-xs font-body flex items-center gap-1.5 transition-colors",
            showArchived
              ? "bg-secondary text-foreground"
              : "text-muted-foreground hover:text-foreground"
          )}
          title={showArchived ? "Hide archived annotations" : "Show archived annotations"}
        >
          <Archive className="w-3 h-3" />
          {showArchived ? "Hide archived" : "Show archived"}
        </button>
        {annotations.length > 0 && (
          <span className="text-xs text-muted-foreground ml-2">
            {annotations.filter(a => !a.archived).length} annotation{annotations.filter(a => !a.archived).length !== 1 ? "s" : ""}
            {showArchived && annotations.some(a => a.archived) && (
              <span className="ml-1 text-muted-foreground">
                · {annotations.filter(a => a.archived).length} archived
              </span>
            )}
          </span>
        )}
      </div>

      {/* List */}
      {loading ? (
        <div className="space-y-3">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="bg-card rounded-lg border border-border p-4 animate-pulse">
              <div className="h-4 w-48 bg-secondary rounded-md mb-2" />
              <div className="h-3 w-32 bg-secondary rounded-md" />
            </div>
          ))}
        </div>
      ) : annotations.length === 0 ? (
        (filterCategory || filterPlugin) ? (
          <EmptyState
            icon={<SearchX />}
            title="No annotations match these filters"
            description="Try another category or plugin, or clear the filters to see every annotation."
            action={
              <button
                onClick={() => { setFilterCategory(""); setFilterPlugin(""); }}
                className={buttonVariants({ variant: "secondary", size: "sm" })}
              >
                Clear filters
              </button>
            }
          />
        ) : (
          <EmptyState
            icon={<MessageSquareText />}
            title="No annotations yet"
            description="Mark an algorithm update, a campaign launch, or anything else that explains a change in your data. Annotations show on the matching dashboards."
            action={
              <button
                onClick={() => setShowForm(true)}
                className={buttonVariants({ variant: "primary", size: "md" })}
              >
                <Plus className="w-4 h-4" /> Create annotation
              </button>
            }
          />
        )
      ) : (
        <div className="space-y-3">
          {annotations.map((a) => (
            <AnnotationCard
              key={a.id}
              annotation={a}
              onUpdate={fetch}
              onDelete={fetch}
            />
          ))}
        </div>
      )}
    </div>
  );
}
