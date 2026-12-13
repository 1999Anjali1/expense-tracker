/**
 * Where to go after logging in. Only paths INSIDE this app are allowed:
 * "/household/join?token=..." is fine, but "https://evil.example" or "//evil.example"
 * would turn the login page into an "open redirect" that sends people to another site.
 */
export function safeReturnUrl(value: string | null | undefined): string {
  if (!value || !value.startsWith('/') || value.startsWith('//') || value.startsWith('/\\')) {
    return '/dashboard';
  }
  return value;
}
