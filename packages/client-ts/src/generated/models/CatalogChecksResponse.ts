/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CatalogDataTestResult } from './CatalogDataTestResult';
/**
 * POST /api/catalog/plugins/{plugin_id}/test — "Test now".
 */
export type CatalogChecksResponse = {
    plugin_id: string;
    ran_at: string;
    /**
     * `ok`, or why an engine could not be reached.
     */
    engines?: Record<string, string>;
    tests: Array<CatalogDataTestResult>;
    passed: number;
    failed: number;
    not_run: number;
    /**
     * `undescribed`, `missing_in_database` (as table.column) and `missing_tables`.
     */
    drift?: Record<string, Array<string>>;
    /**
     * Tables on an engine that could not be reached.
     */
    not_checked?: Array<string>;
};

