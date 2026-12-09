/**
 * Which screen AuthGate shows first, decided from GET /api/auth/status.
 *
 * Accounts are the only auth mode: the API checks a permission on every
 * handler, so a visitor with no session gets 403 whatever AUTH_REQUIRED is.
 * With no account at all there is nobody who could ever sign in, so the
 * first-admin form has to appear even when AUTH_REQUIRED=false. Otherwise the
 * dashboard opens, every request fails with 403, and nothing says why.
 */
export interface AuthStatusLike {
  auth_required: boolean;
  users_exist: boolean;
}

export function needsFirstAdmin(status: AuthStatusLike): boolean {
  return !status.users_exist;
}
