import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { AuthService } from './auth.service';

/**
 * Only logged-in users may open the page. Others are sent to /login, which remembers
 * where they wanted to go (e.g. an invite link) and goes there after logging in.
 */
export const authGuard: CanActivateFn = (_route, state) => {
  const auth = inject(AuthService);
  if (auth.isLoggedIn()) return true;
  const returnUrl = state.url && state.url !== '/' && state.url !== '/dashboard' ? state.url : null;
  return inject(Router).createUrlTree(['/login'], returnUrl ? { queryParams: { returnUrl } } : {});
};

/** Logged-in users don't need the login/register pages; send them to the dashboard. */
export const guestGuard: CanActivateFn = () => {
  const auth = inject(AuthService);
  return auth.isLoggedIn() ? inject(Router).createUrlTree(['/dashboard']) : true;
};
