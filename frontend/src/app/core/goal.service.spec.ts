import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { GoalService } from './goal.service';

describe('GoalService', () => {
  it('creates a goal, adds money and takes money out', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const service = TestBed.inject(GoalService);
    const backend = TestBed.inject(HttpTestingController);

    service.create({ name: 'Trip', target_amount: 5000, target_date: null, starting_amount: 100 }).subscribe();
    const create = backend.expectOne((r) => r.url.endsWith('/goals') && r.method === 'POST');
    expect(create.request.body.starting_amount).toBe(100);
    create.flush({});

    service.contribute(3, 250).subscribe();
    const add = backend.expectOne((r) => r.url.endsWith('/goals/3/contributions'));
    expect(add.request.body).toEqual({ amount: 250 });
    add.flush({});

    service.contribute(3, -50).subscribe();
    expect(backend.expectOne((r) => r.url.endsWith('/goals/3/contributions')).request.body).toEqual({
      amount: -50,
    });
    backend.verify();
  });
});
