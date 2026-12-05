/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * One installed plugin's semantic score and counts.
 */
export type CatalogPluginSummary = {
    /**
     * Plugin slug.
     */
    id: string;
    display_name: string;
    /**
     * The plugin version installed here.
     */
    version: string;
    /**
     * Semantic score out of 100, from the plugin's files.
     */
    score: number;
    /**
     * Score by area as `[got, max]`: Tables, Columns, Metrics, Context, Testing.
     */
    areas?: Record<string, Array<number>>;
    /**
     * The SDK version that computed the score.
     */
    scored_with: string;
    /**
     * Golden-question tier the plugin claims (A, B or C).
     */
    tier?: (string | null);
    tables: number;
    columns: number;
    columns_described: number;
    metrics: number;
    questions: number;
    /**
     * Golden questions per verdict.
     */
    coverage?: Record<string, number>;
    /**
     * Problems of level `error` in the plugin's files.
     */
    errors?: number;
};

