import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { ReceiptService } from './receipt.service';

describe('ReceiptService', () => {
  function setup() {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    return { service: TestBed.inject(ReceiptService), backend: TestBed.inject(HttpTestingController) };
  }

  it('uploads the file as form data with PUT', () => {
    const { service, backend } = setup();
    const file = new File(['fake'], 'lulu.jpg', { type: 'image/jpeg' });
    service.upload(7, file).subscribe();
    const put = backend.expectOne((r) => r.url.endsWith('/expenses/7/receipt'));
    expect(put.request.method).toBe('PUT');
    expect(put.request.body instanceof FormData).toBe(true);
    expect((put.request.body as FormData).get('file')).toBe(file);
    put.flush({});
    backend.verify();
  });

  it('downloads the file as a Blob (so the login token is sent)', () => {
    const { service, backend } = setup();
    let received: Blob | undefined;
    service.download(7).subscribe((blob) => (received = blob));
    const get = backend.expectOne((r) => r.url.endsWith('/expenses/7/receipt'));
    expect(get.request.responseType).toBe('blob');
    get.flush(new Blob(['x'], { type: 'image/jpeg' }));
    expect(received?.type).toBe('image/jpeg');
  });

  it('removes a receipt and reads the storage use', () => {
    const { service, backend } = setup();
    service.remove(7).subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/expenses/7/receipt')).request.method).toBe('DELETE');
    service.usage().subscribe();
    backend.expectOne((r) => r.url.endsWith('/receipts/usage')).flush({ used: 1, limit: 2 });
  });

  it('sends a receipt to be read (nothing is saved)', () => {
    const { service, backend } = setup();
    const file = new File(['fake'], 'lulu.jpg', { type: 'image/jpeg' });
    service.read(file).subscribe();
    const post = backend.expectOne((r) => r.url.endsWith('/receipts/read'));
    expect(post.request.method).toBe('POST');
    expect((post.request.body as FormData).get('file')).toBe(file);
    post.flush({ merchant: 'Lulu', total: 85, spent_on: '2026-12-09', category: 'Food', text: '' });
    backend.verify();
  });
});
