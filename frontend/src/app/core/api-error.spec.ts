import { HttpErrorResponse } from '@angular/common/http';

import { errorMessage } from './api-error';

describe('errorMessage', () => {
  it('explains when the server cannot be reached', () => {
    expect(errorMessage(new HttpErrorResponse({ status: 0 }))).toContain('Cannot reach the server');
  });

  it('uses the detail text from the API', () => {
    const error = new HttpErrorResponse({ status: 401, error: { detail: 'Wrong email or password' } });
    expect(errorMessage(error)).toBe('Wrong email or password');
  });

  it('joins FastAPI validation messages', () => {
    const error = new HttpErrorResponse({
      status: 422,
      error: { detail: [{ msg: 'Too short' }, { msg: 'Not an email' }] },
    });
    expect(errorMessage(error)).toBe('Too short. Not an email');
  });
});
