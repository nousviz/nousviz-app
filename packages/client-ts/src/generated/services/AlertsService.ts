/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AlertCreate } from '../models/AlertCreate';
import type { AlertDeleteResponse } from '../models/AlertDeleteResponse';
import type { AlertPreview } from '../models/AlertPreview';
import type { AlertPreviewResponse } from '../models/AlertPreviewResponse';
import type { AlertRow } from '../models/AlertRow';
import type { AlertsListResponse } from '../models/AlertsListResponse';
import type { AlertSourceColumnsResponse } from '../models/AlertSourceColumnsResponse';
import type { AlertSourcesResponse } from '../models/AlertSourcesResponse';
import type { AlertSourceTablesResponse } from '../models/AlertSourceTablesResponse';
import type { AlertSourceValuesResponse } from '../models/AlertSourceValuesResponse';
import type { AlertSparklineResponse } from '../models/AlertSparklineResponse';
import type { AlertTestResponse } from '../models/AlertTestResponse';
import type { AlertUpdate } from '../models/AlertUpdate';
import type { CancelablePromise } from '../core/CancelablePromise';
import { OpenAPI } from '../core/OpenAPI';
import { request as __request } from '../core/request';
export class AlertsService {
    /**
     * List alert configs (newest-first, optional plugin/enabled filter)
     * List all alerts, with human-readable frequency and period labels.
     * @returns AlertsListResponse Successful Response
     * @throws ApiError
     */
    public static alertsList({
        pluginId,
        enabledOnly = false,
    }: {
        pluginId?: (string | null),
        enabledOnly?: boolean,
    }): CancelablePromise<AlertsListResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/alerts',
            query: {
                'plugin_id': pluginId,
                'enabled_only': enabledOnly,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.read permission.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Create an alert rule
     * Create a new alert.
     *
     * P230: send `source_id` (and `table` for a connection) plus the column
     * mapping; the server resolves where the data is and refuses a mapping
     * that can't run (422 with the reason).
     * @returns AlertRow Successful Response
     * @throws ApiError
     */
    public static alertsCreate({
        requestBody,
    }: {
        requestBody: AlertCreate,
    }): CancelablePromise<AlertRow> {
        return __request(OpenAPI, {
            method: 'POST',
            url: '/api/alerts',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.write permission.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Available data sources for alert configuration (grouped by origin)
     * Return available data sources for alert configuration, grouped by origin:
     * - postgres: Platform tables in the public schema (with columns + row counts)
     * - plugin: Datasets declared in installed plugin manifests
     * - connection: External data sources registered in the connections table
     * @returns AlertSourcesResponse Successful Response
     * @throws ApiError
     */
    public static alertsSources(): CancelablePromise<AlertSourcesResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/alerts/sources',
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.read permission.`,
            },
        });
    }
    /**
     * Patch an alert (partial — null fields skipped)
     * Update an alert (toggle, change threshold, mapping, source …).
     *
     * The merged alert is checked like a new one whenever its source or
     * mapping changes.
     * @returns AlertRow Successful Response
     * @throws ApiError
     */
    public static alertsUpdate({
        alertId,
        requestBody,
    }: {
        alertId: string,
        requestBody: AlertUpdate,
    }): CancelablePromise<AlertRow> {
        return __request(OpenAPI, {
            method: 'PUT',
            url: '/api/alerts/{alert_id}',
            path: {
                'alert_id': alertId,
            },
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                400: `Empty body.`,
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.write permission.`,
                404: `Alert not found.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Delete an alert
     * Delete a custom alert.
     * @returns AlertDeleteResponse Successful Response
     * @throws ApiError
     */
    public static alertsDelete({
        alertId,
    }: {
        alertId: string,
    }): CancelablePromise<AlertDeleteResponse> {
        return __request(OpenAPI, {
            method: 'DELETE',
            url: '/api/alerts/{alert_id}',
            path: {
                'alert_id': alertId,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.write permission.`,
                404: `Alert not found.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Dry-run an alert against current data
     * Test-run an alert against current data without triggering notifications.
     *
     * B345: uses the same evaluator as the scheduled run (apps/api/src/
     * alert_engine.py), on whatever database the alert reads. Nothing is
     * sent and no trigger is recorded.
     * @returns AlertTestResponse Successful Response
     * @throws ApiError
     */
    public static alertsTest({
        alertId,
    }: {
        alertId: string,
    }): CancelablePromise<AlertTestResponse> {
        return __request(OpenAPI, {
            method: 'POST',
            url: '/api/alerts/{alert_id}/test',
            path: {
                'alert_id': alertId,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.write permission.`,
                404: `Alert not found.`,
                422: `Validation Error`,
            },
        });
    }
    /**
     * Real columns of an alert source table, with their kinds
     * List a source table's columns (name, engine type, kind) so the user can map them.
     * @returns AlertSourceColumnsResponse Successful Response
     * @throws ApiError
     */
    public static alertsSourcesColumns({
        sourceId,
        table,
    }: {
        /**
         * A source id from /api/alerts/sources.
         */
        sourceId: string,
        /**
         * For conn: sources — a table on that connection.
         */
        table?: (string | null),
    }): CancelablePromise<AlertSourceColumnsResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/alerts/sources/columns',
            query: {
                'source_id': sourceId,
                'table': table,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.read permission.`,
                422: `Unknown source, unreachable database or table not found.`,
            },
        });
    }
    /**
     * Tables on a registered connection
     * List the tables an alert can read on a registered connection.
     * @returns AlertSourceTablesResponse Successful Response
     * @throws ApiError
     */
    public static alertsSourcesTables({
        sourceId,
    }: {
        /**
         * A conn:<uuid> source id.
         */
        sourceId: string,
    }): CancelablePromise<AlertSourceTablesResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/alerts/sources/tables',
            query: {
                'source_id': sourceId,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.read permission.`,
                422: `Not a connection source, or the connection is unreachable.`,
            },
        });
    }
    /**
     * Most common values of a column, for filter suggestions
     * Return up to 50 of the most common values of one column.
     * @returns AlertSourceValuesResponse Successful Response
     * @throws ApiError
     */
    public static alertsSourcesValues({
        sourceId,
        column,
        table,
    }: {
        sourceId: string,
        column: string,
        table?: (string | null),
    }): CancelablePromise<AlertSourceValuesResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/alerts/sources/values',
            query: {
                'source_id': sourceId,
                'column': column,
                'table': table,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.read permission.`,
                422: `Unknown source or column.`,
            },
        });
    }
    /**
     * Evaluate an unsaved alert (nothing is sent or recorded)
     * Run an alert as it is in the builder and show which groups would fire, and the SQL.
     * @returns AlertPreviewResponse Successful Response
     * @throws ApiError
     */
    public static alertsPreview({
        requestBody,
    }: {
        requestBody: AlertPreview,
    }): CancelablePromise<AlertPreviewResponse> {
        return __request(OpenAPI, {
            method: 'POST',
            url: '/api/alerts/preview',
            body: requestBody,
            mediaType: 'application/json',
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.write permission.`,
                422: `Unknown source or a dataset kept out of direct alerts.`,
            },
        });
    }
    /**
     * Per-day trigger counts + semantic-score sparkline
     * Return per-day trigger counts + dominant semantic score for the last N days.
     * @returns AlertSparklineResponse Successful Response
     * @throws ApiError
     */
    public static alertsSparkline({
        alertId,
        days = 30,
    }: {
        alertId: string,
        days?: number,
    }): CancelablePromise<AlertSparklineResponse> {
        return __request(OpenAPI, {
            method: 'GET',
            url: '/api/alerts/{alert_id}/sparkline',
            path: {
                'alert_id': alertId,
            },
            query: {
                'days': days,
            },
            errors: {
                401: `Missing or invalid session token.`,
                403: `Caller lacks the alerts.read permission.`,
                404: `Alert not found.`,
                422: `Validation Error`,
            },
        });
    }
}
