import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { BackupService } from './backup.service';

describe('BackupService', () => {
  it('downloads the backup as a file, and restores with the password', () => {
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
    const service = TestBed.inject(BackupService);
    const backend = TestBed.inject(HttpTestingController);

    service.download().subscribe();
    const get = backend.expectOne((r) => r.url.endsWith('/backup'));
    expect(get.request.responseType).toBe('blob');
    get.flush(new Blob(['{}']));

    const file = new File(['{}'], 'backup.json', { type: 'application/json' });
    service.restore(file, 'secret').subscribe();
    const post = backend.expectOne((r) => r.url.endsWith('/backup/restore'));
    const body = post.request.body as FormData;
    expect(body.get('file')).toBe(file);
    expect(body.get('password')).toBe('secret');
    backend.verify();
  });
});
