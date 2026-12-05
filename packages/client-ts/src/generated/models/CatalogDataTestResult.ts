/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type CatalogDataTestResult = {
    table: string;
    test: string;
    db?: (string | null);
    /**
     * Null when the test could not run.
     */
    passed?: (boolean | null);
    failing_rows?: (number | null);
    error?: (string | null);
};

