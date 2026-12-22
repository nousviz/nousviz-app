/**
 * localStorage key for the first-run setup wizard. Kept apart from
 * SetupWizard.tsx so the app frame can check it without downloading the
 * wizard itself, which loads only when it opens.
 */
export const SETUP_KEY = "nousviz:setup_complete";
