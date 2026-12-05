/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { AlertQueryEntry } from './AlertQueryEntry';
import type { AlertSourceEntry } from './AlertSourceEntry';
/**
 * GET /api/alerts/sources — grouped by origin (postgres / connections / plugins / ready-made queries).
 */
export type AlertSourcesResponse = {
    postgres: Array<AlertSourceEntry>;
    connections: Array<AlertSourceEntry>;
    plugins: Array<AlertSourceEntry>;
    queries?: Array<AlertQueryEntry>;
};

