/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { CatalogPluginSummary } from './CatalogPluginSummary';
/**
 * GET /api/catalog — every installed plugin the caller can access.
 */
export type CatalogSummaryResponse = {
    /**
     * The SDK version this install scores with.
     */
    scored_with: string;
    plugins: Array<CatalogPluginSummary>;
};

