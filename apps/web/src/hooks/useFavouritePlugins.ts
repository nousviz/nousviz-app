/**
 * useFavouritePlugins — the signed-in user's starred plugins.
 *
 * Stored on the server (GET/PUT/DELETE /api/favourites/plugins), so the
 * stars follow the user across browsers. The sidebar and the Installed page
 * share one query-cache entry, so starring in one shows in the other at once.
 *
 * The toggle updates the cache first and rolls back if the request fails.
 */
import { useCallback, useMemo } from "react";
import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useApiQuery } from "@/hooks/useApiQuery";

export const FAVOURITE_PLUGINS_KEY = ["favourites", "plugins"] as const;

interface FavouritesResponse {
  plugins: string[];
}

/** The list after starring (`on`) or un-starring a plugin. Never duplicates. */
export function withFavourite(list: readonly string[], id: string, on: boolean): string[] {
  const rest = list.filter((p) => p !== id);
  return on ? [...rest, id] : rest;
}

/**
 * Star or un-star a plugin: update the cache first, then tell the server,
 * and put the cache back if the server says no.
 */
export async function toggleFavouritePlugin(queryClient: QueryClient, id: string): Promise<void> {
  // Stop a slow list request that is still in flight from landing after the
  // optimistic update and undoing it.
  await queryClient.cancelQueries({ queryKey: FAVOURITE_PLUGINS_KEY });

  // If the list never loaded (e.g. the server errored), fall back to an empty
  // one: setQueryData(key, undefined) is ignored by TanStack Query, which would
  // leave a failed star stuck on and impossible to clear.
  const before: FavouritesResponse =
    queryClient.getQueryData<FavouritesResponse>(FAVOURITE_PLUGINS_KEY) ?? { plugins: [] };
  const turnOn = !before.plugins.includes(id);

  queryClient.setQueryData<FavouritesResponse>(FAVOURITE_PLUGINS_KEY, {
    plugins: withFavourite(before.plugins, id, turnOn),
  });
  try {
    const res = await apiFetch(`/api/favourites/plugins/${encodeURIComponent(id)}`, {
      method: turnOn ? "PUT" : "DELETE",
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
  } catch {
    // Put the star back the way it was, then re-read the server's list.
    queryClient.setQueryData<FavouritesResponse>(FAVOURITE_PLUGINS_KEY, before);
    queryClient.invalidateQueries({ queryKey: FAVOURITE_PLUGINS_KEY });
  }
}

export function useFavouritePlugins() {
  const queryClient = useQueryClient();
  const { data } = useApiQuery<FavouritesResponse>(
    FAVOURITE_PLUGINS_KEY,
    "/api/favourites/plugins",
    { staleTime: 60_000 },
  );

  const favourites = useMemo(() => new Set(data?.plugins ?? []), [data]);
  const isFavourite = useCallback((id: string) => favourites.has(id), [favourites]);

  const toggle = useCallback((id: string) => toggleFavouritePlugin(queryClient, id), [queryClient]);

  return { favourites, isFavourite, toggle };
}
