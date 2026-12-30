/**
 * Sends the emails of Smart Expense Tracker from your own Gmail.
 * It can only SEND: it has no access to your inbox. Setup: see EMAIL.md.
 */

/** Run this once by hand. It shows the secret for Render (GMAIL_SCRIPT_SECRET). */
function setup() {
  const store = PropertiesService.getScriptProperties();
  if (!store.getProperty('SECRET')) {
    store.setProperty('SECRET', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  }
  console.log('Emails left today: ' + MailApp.getRemainingDailyQuota());
  console.log('Your secret (put it only in Render): ' + store.getProperty('SECRET'));
}

/** The app calls this for every email. */
function doPost(e) {
  try {
    const mail = JSON.parse(e.postData.contents);
    const secret = PropertiesService.getScriptProperties().getProperty('SECRET');
    if (!secret || mail.secret !== secret) return answer({ ok: false, error: 'secret' });
    if (MailApp.getRemainingDailyQuota() < 1) return answer({ ok: false, error: 'quota' });
    MailApp.sendEmail({
      to: mail.to,
      subject: mail.subject,
      body: mail.text,
      htmlBody: mail.html,
      name: mail.name,
    });
    return answer({ ok: true });
  } catch (error) {
    console.error(error);
    return answer({ ok: false, error: 'failed' });
  }
}

/** Open the web app link in a browser to see that it is running. */
function doGet() {
  return ContentService.createTextOutput('The email script is running.');
}

function answer(result) {
  return ContentService.createTextOutput(JSON.stringify(result)).setMimeType(ContentService.MimeType.JSON);
}
