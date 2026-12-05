/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
/**
 * One background process, as last reported in process_heartbeats.
 */
export type BackgroundProcess = {
    /**
     * 'scheduler' | 'jobs-worker' | 'alerts'.
     */
    process: string;
    /**
     * True iff it reported within threshold_seconds.
     */
    alive: boolean;
    /**
     * False when the process has never written a heartbeat (it runs code from before v1.2.0, or has never run).
     */
    reported?: boolean;
    /**
     * ISO time of the last report. Null when it has never reported.
     */
    last_seen_at?: (string | null);
    /**
     * Seconds since last_seen_at.
     */
    age_seconds?: (number | null);
    /**
     * ISO time the reporting process started.
     */
    started_at?: (string | null);
    /**
     * host:pid of the reporting process. Only for callers with the system.logs permission.
     */
    instance?: (string | null);
    threshold_seconds: number;
};

