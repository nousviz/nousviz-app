/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CatalogChecksResponse } from '../models/CatalogChecksResponse';
import type { CatalogPluginGuide } from '../models/CatalogPluginGuide';
import type { CatalogPluginTablesResponse } from '../models/CatalogPluginTablesResponse';
import type { CatalogSummaryResponse } from '../models/CatalogSummaryResponse';
import type { CatalogTable } from '../models/CatalogTable';
import type { CatalogTableRowsResponse } from '../models/CatalogTableRowsResponse';
import type { CatalogTablesGroupedResponse } from '../models/CatalogTablesGroupedResponse';
import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request as __request } from '../core/request';
export class CatalogService {
    /**
     * Semantic score and counts for every installed plugin
     * How well each installed plugin explains its data.
     *
     * One entry per installed plugin the caller can access: the semantic
     * score out of 100 with its areas, and how many tables, described
     * columns, metrics and golden questions the plugin has. A plugin with
     * none of the description files is listed with a score of 0.
     *
     * The score is computed on this install, from the plugin version
     * installed here, by the SDK this core ships (`scored_with`). Nothing
     * is sent anywhere. Use `/api/catalog/plugins/{plugin_id}` for the
     * descriptions, metrics and questions themselves.
     * @returns CatalogSummaryResponse Successful Response
     * @throws ApiError
     */
    public static catalogSummary(): CancelablePromise<CatalogSummaryResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/catalog',
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the datasets.read permission.`,
            },
        });
    }
    /**
     * Everything one plugin says about its data
     * What an installed plugin says about its data, read from its files.
     *
     * Tables with their descriptions, grain, freshness and described
     * columns; certified metrics with their SQL; golden questions with
     * verdicts, the data each uses and what a good answer covers; what the
     * data does not hold; the semantic score by area and what to add next.
     *
     * The plugin's files are the only source: core keeps this in memory and
     * rebuilds it when a file changes, so an update shows at once. Reads
     * files only; no query is run.
     * @returns CatalogPluginGuide Successful Response
     * @throws ApiError
     */
    public static catalogPluginGuide({
        pluginId,
    }: {
        pluginId: string,
    }): CancelablePromise<CatalogPluginGuide> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/catalog/plugins/{plugin_id}',
            path: {
                'plugin_id': pluginId,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the datasets.read permission.`,
                404: `Plugin not installed, or the caller can't access it.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Run a plugin's read-only data tests now
     * Run the plugin's data tests and compare its described columns with
     * the live ones. Runs only when called.
     *
     * Each test in `semantics.yaml` (`not_negative`, `unique`, `sum_equals`,
     * `between`) is one read-only count of the rows that break it, with a
     * timeout, on the engine that holds the table. Nothing is changed and
     * nothing is stored. A test that could not run has `passed: null` and
     * the reason in `error`.
     * @returns CatalogChecksResponse Successful Response
     * @throws ApiError
     */
    public static catalogPluginTest({
        pluginId,
    }: {
        pluginId: string,
    }): CancelablePromise<CatalogChecksResponse> {
        return __request(OpenAPI, {
            method: 'POST',
            url: '/api/catalog/plugins/{plugin_id}/test',
            path: {
                'plugin_id': pluginId,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the query.run permission.`,
                404: `Plugin not installed, or the caller can't access it.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * All discovered plugin tables, grouped by plugin
     * @returns CatalogTablesGroupedResponse Successful Response
     * @throws ApiError
     */
    public static catalogTablesGrouped(): CancelablePromise<CatalogTablesGroupedResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/catalog/tables',
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the datasets.read permission.`,
            },
        });
    }
    /**
     * Discovered tables for one plugin (with manifest drift)
     * All discovered tables for a single plugin.
     *
     * Returns empty `tables` list (not 404) if the plugin has no
     * discovered tables, so the frontend can render an empty state
     * cleanly without distinguishing "plugin not installed" from
     * "plugin owns nothing."
     * @returns CatalogPluginTablesResponse Successful Response
     * @throws ApiError
     */
    public static catalogPluginTablesList({
        pluginId,
    }: {
        pluginId: string,
    }): CancelablePromise<CatalogPluginTablesResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/catalog/plugins/{plugin_id}/tables',
            path: {
                'plugin_id': pluginId,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the datasets.read permission.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Schema + metadata for one (plugin, table) pair
     * Schema and metadata for one specific (plugin, table).
     * @returns CatalogTable Successful Response
     * @throws ApiError
     */
    public static catalogPluginTableDetail({
        pluginId,
        tableName,
    }: {
        pluginId: string,
        tableName: string,
    }): CancelablePromise<CatalogTable> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/catalog/plugins/{plugin_id}/tables/{table_name}',
            path: {
                'plugin_id': pluginId,
                'table_name': tableName,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the datasets.read permission.`,
                404: `Plugin not installed, manifest doesn't declare table, or table missing.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Paginated rows from a discovered plugin table (B262: server-side filters + search)
     * Paginated rows from a discovered plugin table.
     *
     * The catalog-driven replacement for /api/data-port/plugins/:slug/tab/:tabId.
     * Works for every plugin's every granted table — no `dataport.yaml`
     * opt-in required.
     *
     * `sort` accepts "column" or "column desc" / "column asc". Invalid
     * sort (column not in table) is silently dropped (no-sort fallback)
     * rather than 400-erroring; pagination still works.
     *
     * `q` is a server-side substring search. Casts text-coercible columns
     * to text and matches via ILIKE. Empty q is treated as no q.
     *
     * `filter` is repeatable. Each value is `col:op:value` (or
     * `col:is_null` / `col:not_null` for null checks). Filters AND together;
     * the response's `total` reflects the filtered count.
     *
     * Response:
     * {
         * "rows": [{...}, {...}, ...],
         * "total": 7068,    # filtered count when q/filter present
         * "page": 1,
         * "limit": 50
         * }
         * @returns CatalogTableRowsResponse Successful Response
         * @throws ApiError
         */
        public static catalogPluginTableRows({
            pluginId,
            tableName,
            page = 1,
            limit = 50,
            sort,
            q,
            filter,
        }: {
            pluginId: string,
            tableName: string,
            page?: number,
            limit?: number,
            sort?: (string | null),
            /**
             * Full-dataset substring search (B262). Matches via ILIKE %q% across text-coercible columns (text, varchar, json, jsonb, uuid). Capped at 100 characters.
             */
            q?: (string | null),
            /**
             * Per-column predicate filter (B262). Repeatable. Each filter is `col:op:value`. Operators: eq, neq, gt, lt, gte, lte, contains, startswith, is_null, not_null. Up to 8 per request. Filters compose with AND.
             */
            filter?: Array<string>,
        }): CancelablePromise<CatalogTableRowsResponse> {
            return __request(OpenAPI, {
                method: 'GET',
                url: '/api/catalog/plugins/{plugin_id}/tables/{table_name}/rows',
                path: {
                    'plugin_id': pluginId,
                    'table_name': tableName,
                },
                query: {
                    'page': page,
                    'limit': limit,
                    'sort': sort,
                    'q': q,
                    'filter': filter,
                },
                errors: {
                    400: `Malformed filter, unknown column/operator, q too long, or too many filters.`,
                    401: `Missing or invalid session token.`,
                    403: `Caller lacks the datasets.read permission.`,
                    404: `Table not owned by plugin or doesn't exist.`,
                    422: `Validation Error`,
                    500: `Internal — fetch_rows raised. Check API logs.`,
                },
            });
        }
    }
