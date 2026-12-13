/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type AlertUpdate = {
    /**
     * pg:<table> | plugin:<id>:<dataset> | conn:<uuid> | query:<plugin>:<id>.
     */
    source_id?: (string | null);
    /**
     * For conn: sources only — a table on that connection.
     */
    table?: (string | null);
    date_column?: (string | null);
    /**
     * 'column' | 'count' | 'ratio'.
     */
    value_kind?: (string | null);
    denominator?: (string | null);
    denominator_aggregation?: (string | null);
    group_by_columns?: (Array<string> | null);
    /**
     * [{column, op, value}]; op: eq neq in not_in gt gte lt lte contains empty not_empty.
     */
    filters?: null;
    min_volume_column?: (string | null);
    min_volume?: (number | null);
    currency_column?: (string | null);
    query_params?: (Record<string, any> | null);
    label?: (string | null);
    description?: (string | null);
    enabled?: (boolean | null);
    metric?: (string | null);
    aggregation?: (string | null);
    condition_type?: (string | null);
    threshold?: (number | null);
    compare_to?: (string | null);
    check_frequency?: (string | null);
    check_period?: (string | null);
    group_by?: (string | null);
    scope_filters?: (Record<string, any> | null);
    cooldown_hours?: (number | null);
    min_baseline?: (number | null);
    notify_channels?: (Array<string> | null);
};

