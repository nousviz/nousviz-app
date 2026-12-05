/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AlertSourceColumn } from './AlertSourceColumn';
/**
 * GET /api/alerts/sources/columns — the real columns of a source table.
 */
export type AlertSourceColumnsResponse = {
    source_id: string;
    engine: string;
    table: string;
    database?: (string | null);
    /**
     * e.g. ReplacingMergeTree (read with FINAL).
     */
    table_engine?: (string | null);
    columns: Array<AlertSourceColumn>;
    suggested_date_column?: (string | null);
    suggested_currency_column?: (string | null);
};

