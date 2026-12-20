import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { SmsService } from './sms.service';

describe('SmsService', () => {
  let api: SmsService;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    api = TestBed.inject(SmsService);
    backend = TestBed.inject(HttpTestingController);
  });
  afterEach(() => backend.verify());

  it('pastes an SMS as text', () => {
    api.paste('Debit Card **0286 was used for QAR 20.12').subscribe();
    const request = backend.expectOne((r) => r.url.endsWith('/sms/paste'));
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ text: 'Debit Card **0286 was used for QAR 20.12' });
    request.flush({});
  });

  it('lists one status, or all', () => {
    api.list('check').subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/sms/messages')).request.params.get('status')).toBe('check');
    api.list().subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/sms/messages')).request.params.has('status')).toBe(false);
  });

  it('removes, adds and updates one SMS', () => {
    api.remove(5).subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/sms/messages/5/remove')).request.method).toBe('POST');
    api.add(5, { category: 'Other' }).subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/sms/messages/5/add')).request.body).toEqual({ category: 'Other' });
    api.update(5, { description: 'Team dinner' }).subscribe();
    const update = backend.expectOne((r) => r.url.endsWith('/sms/messages/5/expense'));
    expect(update.request.method).toBe('PUT');
    expect(update.request.body).toEqual({ description: 'Team dinner' });
  });

  it('makes and removes the phone key', () => {
    api.createLink().subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/sms/link')).request.method).toBe('POST');
    api.deleteLink().subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/sms/link')).request.method).toBe('DELETE');
  });
});
