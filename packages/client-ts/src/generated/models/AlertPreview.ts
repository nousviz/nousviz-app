/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * An unsaved alert, for POST /api/alerts/preview.
 */
export type AlertPreview = {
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
    name?: string;
    label?: string;
    description?: (string | null);
    plugin_id?: string;
    dataset?: string;
    metric?: string;
    aggregation?: string;
    condition_type?: string;
    threshold?: (number | null);
    compare_to?: string;
    scope?: string;
    group_by?: (string | null);
    scope_filters?: Record<string, any>;
    check_frequency?: string;
    check_period?: string;
    cooldown_hours?: number;
    min_baseline?: number;
    notify_channels?: Array<string>;
    enabled?: boolean;
    is_template?: boolean;
};

