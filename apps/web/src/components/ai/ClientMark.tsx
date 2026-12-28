/** An AI app's logo (brand SVGs from ai-client-icons.ts), or its initials. */
import { AI_CLIENT_ICONS } from "@/lib/ai-client-icons";
import { cn } from "@/lib/utils";

const BOX = { md: "h-8 w-8 rounded-lg", lg: "h-10 w-10 rounded-lg", xl: "h-14 w-14 rounded-2xl" } as const;
const MARK = { md: "h-[18px] w-[18px]", lg: "h-6 w-6", xl: "h-8 w-8" } as const;

export function ClientMark({ client, size = "md" }: { client: { id: string; name: string }; size?: keyof typeof BOX }) {
  const icon = AI_CLIENT_ICONS[client.id];
  return (
    <div className={cn("flex items-center justify-center shrink-0 bg-background border border-border text-foreground", BOX[size])}>
      {icon ? (
        <svg viewBox={icon.viewBox} role="img" aria-label={client.name} fillRule={icon.fillRule as "evenodd" | undefined}
             fill={icon.mono ? "currentColor" : undefined}
             className={MARK[size]}
             dangerouslySetInnerHTML={{ __html: icon.body }} />
      ) : (
        <span className="text-xs font-display">{client.name.slice(0, 2).toUpperCase()}</span>
      )}
    </div>
  );
}
