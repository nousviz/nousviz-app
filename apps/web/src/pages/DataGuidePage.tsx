/**
 * /datasets/:plugin — the data guide for one plugin, as a view of the
 * Datasets page (P233 section G). The same guide is a tab on the plugin's
 * own page (/plugin/:plugin/data-guide).
 */
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { DataGuide } from "@/components/datasets/DataGuide";
import { useMarkBootReadyOnMount } from "@/components/layout/BootCoordinator";

export default function DataGuidePage() {
  useMarkBootReadyOnMount();
  const { plugin } = useParams();
  if (!plugin) return null;
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-4 text-xs font-body">
        <Link to="/datasets" className="inline-flex items-center gap-1 text-muted-foreground hover:text-foreground">
          <ArrowLeft className="w-3 h-3" /> All datasets
        </Link>
        <Link to={`/datasets?plugin=${encodeURIComponent(plugin)}`} className="text-primary hover:underline">This plugin's tables</Link>
        <Link to={`/plugin/${plugin}`} className="text-primary hover:underline">Open the plugin</Link>
      </div>
      <DataGuide pluginId={plugin} />
    </div>
  );
}
