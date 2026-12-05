/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AlertEvaluationRow } from './AlertEvaluationRow';
/**
 * POST /api/alerts/preview — evaluate an unsaved alert. Nothing is sent or recorded.
 */
export type AlertPreviewResponse = {
    /**
     * 'ok' | 'no_data' | 'error'.
     */
    status: string;
    engine: string;
    sql?: string;
    rows_checked?: number;
    elapsed_ms?: number;
    error?: (string | null);
    fired?: boolean;
    fired_count?: number;
    rows?: Array<AlertEvaluationRow>;
    /**
     * [start, end) of the checked period.
     */
    period?: (Array<string> | null);
};

