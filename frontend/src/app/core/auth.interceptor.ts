import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';

import { AuthService } from './auth.service';
import { isSessionEnded } from './offline/network';

/** These calls handle tokens themselves: never refresh-and-retry them. */
const AUTH_CALLS = ['/auth/login', '/auth/refresh', '/auth/logout', '/auth/forgot-password', '/auth/reset-password'];

function withToken(request: HttpRequest<unknown>, token: string | null): HttpRequest<unknown> {
  return token ? request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : request;
}

/**
 * 1. Adds "Authorization: Bearer <access token>" to every API request.
 * 2. If the server answers 401 (the 15-minute token ran out), gets a new token with the
 *    refresh cookie and repeats the request once. The user notices nothing.
 * 3. If that also fails, the session is over: back to the login page.
 */
export const authInterceptor: HttpInterceptorFn = (request, next) => {
  const auth = inject(AuthService);
  const token = auth.token();
  const isAuthCall = AUTH_CALLS.some((path) => request.url.includes(path));

  return next(withToken(request, token)).pipe(
    catchError((error: HttpErrorResponse) => {
      if (error.status !== 401 || !token || isAuthCall) {
        return throwError(() => error);
      }
      return auth.refresh().pipe(
        catchError((refreshError) => {
          // Log out only if the refresh cookie is gone or expired, not when the network dropped
          if (isSessionEnded(refreshError)) auth.endLocalSession();
          return throwError(() => refreshError);
        }),
        switchMap((newToken) => next(withToken(request, newToken))),
      );
    }),
  );
};
