/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
import type { BackgroundProcess } from './BackgroundProcess';
/**
 * GET /api/health/background — are the scheduler, the jobs worker and
 * the alert runner running, and is anything waiting for them?
 */
export type BackgroundStatusResponse = {
    /**
     * False when the scheduler or the jobs worker has stopped reporting: nothing syncs.
     */
    ok: boolean;
    /**
     * False when this database has no process_heartbeats table yet. Treat every flag as unknown and show no warning.
     */
    known: boolean;
    scheduler_alive: boolean;
    worker_alive: boolean;
    alerts_alive: boolean;
    /**
     * True when the alert runner reported once and has not run for 2 hours: no alert is sent. Does not change `ok`.
     */
    alerts_down?: boolean;
    /**
     * ISO time the alert runner last ran, when alerts_down.
     */
    alerts_stopped_at?: (string | null);
    alerts_stopped_for_seconds?: (number | null);
    /**
     * Required processes that reported once and have stopped.
     */
    down?: Array<string>;
    /**
     * Required processes that have never reported. Not counted in `ok`: restart them so they run this version.
     */
    not_reporting?: Array<string>;
    /**
     * ISO time the processes in `down` were last seen. Null when ok, or when one of them has never reported.
     */
    stopped_at?: (string | null);
    stopped_for_seconds?: (number | null);
    /**
     * Runs waiting in the queue.
     */
    queued: number;
    /**
     * How long the oldest queued run has waited. Null when none is queued.
     */
    oldest_queued_seconds?: (number | null);
    processes: Array<BackgroundProcess>;
    /**
     * When this answer was computed. It is cached for 30 seconds.
     */
    checked_at: string;
};

