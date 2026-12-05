/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * GET /api/alerts/sources/tables — tables on a registered connection.
 */
export type AlertSourceTablesResponse = {
    source_id: string;
    engine: string;
    tables: Array<string>;
};

