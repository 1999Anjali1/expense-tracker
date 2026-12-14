import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';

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

  it('adds the reference on a server error', () => {
    const error = new HttpErrorResponse({
      status: 500,
      error: { detail: 'Something went wrong on our side.', request_id: '3f9c2a7b1d4e5f60' },
    });
    expect(errorMessage(error)).toBe('Something went wrong on our side. (Reference: 3f9c2a7b1d4e5f60)');
  });

  it('takes the reference from the header when the body has none', () => {
    const error = new HttpErrorResponse({
      status: 502,
      headers: new HttpHeaders({ 'X-Request-ID': 'abc123def456' }),
    });
    expect(errorMessage(error)).toBe('Request failed (502). (Reference: abc123def456)');
  });

  it('does not add a reference to ordinary errors', () => {
    const error = new HttpErrorResponse({
      status: 400,
      error: { detail: 'Bad date', request_id: 'abc123def456' },
    });
    expect(errorMessage(error)).toBe('Bad date');
  });
});
