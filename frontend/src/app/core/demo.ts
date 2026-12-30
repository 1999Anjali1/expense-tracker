/** The public demo logins (made by backend/app/seed.py). Everybody who tries the app shares them. */
export const DEMO = {
  owner: 'demo@example.com',
  partner: 'partner@example.com',
  password: 'demo12345',
};

export function isDemo(email: string | undefined): boolean {
  return email === DEMO.owner || email === DEMO.partner;
}
