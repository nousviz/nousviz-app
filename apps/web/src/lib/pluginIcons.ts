import type React from "react";
import {
  Activity,
  AlertTriangle,
  BarChart2,
  BarChart3,
  Bell,
  Brain,
  Briefcase,
  Calendar,
  CheckCircle,
  Cloud,
  Code,
  CreditCard,
  Database,
  DollarSign,
  Download,
  FileText,
  Gift,
  Globe,
  Layers,
  LayoutDashboard,
  LineChart,
  Link2,
  Mail,
  Megaphone,
  MessageSquare,
  Package,
  PieChart,
  Plug,
  Puzzle,
  RefreshCw,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  ShoppingCart,
  Star,
  Target,
  TrendingUp,
  Trophy,
  Users,
  Zap,
  type LucideProps,
} from "lucide-react";

export type IconComponent = React.ComponentType<LucideProps>;

// Plugin manifests name their icon as a string. Explicit allowlist only:
// importing every lucide icon would defeat tree-shaking (P21). To support a
// new icon, import it above and add it here.
export const PLUGIN_ICON_MAP: Record<string, IconComponent> = {
  Activity,
  AlertTriangle,
  BarChart2,
  BarChart3,
  Bell,
  Brain,
  Briefcase,
  Calendar,
  CheckCircle,
  Cloud,
  Code,
  CreditCard,
  Database,
  DollarSign,
  Download,
  FileText,
  Gift,
  Globe,
  Layers,
  LayoutDashboard,
  LineChart,
  Link2,
  Mail,
  Megaphone,
  MessageSquare,
  Package,
  PieChart,
  Plug,
  Puzzle,
  RefreshCw,
  Search,
  Server,
  Settings,
  Shield,
  ShieldAlert,
  ShoppingCart,
  Star,
  Target,
  TrendingUp,
  Trophy,
  Users,
  Zap,
};

/**
 * Manifests write icon names both ways: lucide's own kebab-case
 * ("bar-chart-2", "alert-triangle") and the component name ("BarChart2").
 * Both become the component name.
 */
export function iconKey(name: string): string {
  return name
    .trim()
    .split(/[-_\s]+/)
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join("");
}

/** The icon a manifest names, or null when it is missing or unknown. */
export function findIcon(name?: string): IconComponent | null {
  return (name && PLUGIN_ICON_MAP[iconKey(name)]) || null;
}

/** An icon name from a manifest, or `fallback` when it is missing or unknown. */
export function resolveIcon(name?: string, fallback: IconComponent = Puzzle): IconComponent {
  return findIcon(name) ?? fallback;
}
