# Sending email from Gmail

The app sends password reset links, household invites and bill reminders. With this setup they
go out from the owner's Gmail: free, no email company, no own domain, 100 recipients a day.

Render's free plan blocks the usual email ports, so the app calls a small Google Apps Script
over HTTPS. The script checks a secret, sends the email, and cannot read the inbox.

## Set it up

1. Open [script.google.com](https://script.google.com) and create a **New project**.
2. Delete the example code, paste [gmail-script.gs](gmail-script.gs) and save.
3. Choose the function **setup** and press **Run**. Allow the script to send email as you.
4. The log shows a secret. Copy it.
5. **Deploy → New deployment → Web app**. Execute as: **Me**. Who has access: **Anyone**.
   ("Anyone" lets the server call it; without the secret it sends nothing.)
6. Copy the web app link, which ends with `/exec`.
7. In Render, under **Environment**, add:

| Key | Value |
|---|---|
| `EMAIL_BACKEND` | `gmail` |
| `GMAIL_SCRIPT_URL` | the web app link |
| `GMAIL_SCRIPT_SECRET` | the secret |
| `APP_URL` | the address of the app |

8. Deploy, then press **Send me a test email** in Settings.

The secret belongs only in Render. If it leaks, delete the `SECRET` script property (Project
settings), run **setup** again and put the new secret in Render.
