import { Component, OnInit, inject } from '@angular/core';
import { RouterLink, RouterOutlet } from '@angular/router';

import { AuthService } from './core/auth.service';

@Component({
  selector: 'app-root',
  imports: [RouterLink, RouterOutlet],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  protected readonly auth = inject(AuthService);

  ngOnInit(): void {
    // After a page refresh we still have the token, so fetch who is logged in
    if (this.auth.isLoggedIn()) {
      this.auth.loadUser().subscribe({ error: () => {} }); // the interceptor handles a bad token
    }
  }
}
