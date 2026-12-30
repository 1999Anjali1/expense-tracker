import type { TextSection } from '../../components/text-sections/text-sections';
import type { Lang } from '../../core/i18n/i18n.service';

/**
 * Every line describes what the code really does. When the app starts to store or share
 * something new, change this text (both languages) and the date in privacy.ts.
 */
export const PRIVACY: Record<Lang, TextSection[]> = {
  en: [
    {
      heading: 'In short',
      list: [
        'The app saves what you give it, only to show you where your money goes.',
        'Your data is not sold, and there are no adverts and no tracking.',
        'The app never connects to your bank and never asks for a bank password.',
        'You can download your data or delete your account at any time.',
      ],
    },
    {
      heading: 'Who runs this app',
      text: ['Smart Expense Tracker is a free personal project by Anjali P in Qatar. The email address is at the end of this page.'],
    },
    {
      heading: 'What the app saves',
      list: [
        'Your account: your email address and your settings. Your password is saved only as a hash, so nobody can read it.',
        'Your money records: expenses, income, budgets, goals, loans, account names and balances, tags, and the receipts you add.',
        'Bank SMS, only if you paste them or set up your phone to send them: the sender, the text, and the amount, shop and date found in it.',
        'Your household, if you join one: the expenses you share and who owes whom. The other members can see these, and your email address.',
        'For security: the browser and time of each login, and failed login attempts with their IP address. Failed attempts are deleted after about a day.',
      ],
    },
    {
      heading: 'Bank SMS',
      text: [
        'The app cannot open the messages on your phone. It gets only the messages that you, or an automation you set up, send to it.',
        'Before a message is saved, long card and account numbers are shortened to their last four digits, and the balance is hidden where the app recognises it. In one-time password messages the code is hidden too. Some banks write messages in unusual ways, so please check the list and tell me if something was not hidden.',
      ],
    },
    {
      heading: 'Receipts',
      text: ['Receipt photos are read on the app’s own server. They are not sent to another company to be read.'],
    },
    {
      heading: 'Who else handles the data',
      text: ['The app uses these companies to work. They handle data only to provide their service:'],
      list: [
        'Render runs the server. Its technical logs can contain your IP address.',
        'Neon stores the database.',
        'Google (Gmail) sends the app’s emails, such as password reset links, household invites and the reminders you turn on.',
        'Sentry, if it is switched on, receives technical error reports. They contain an account number, but no email address and no amounts typed in forms.',
      ],
    },
    {
      heading: 'How your data is protected',
      text: [
        'The connection is encrypted, and you can turn on two-factor login in Settings. Other users cannot see your data unless you share it in a household.',
        'As in most apps, the person who runs the app can technically open the database. I do that only to keep the app working or to fix a problem you report.',
      ],
    },
    {
      heading: 'On your device',
      text: [
        'The app keeps your login, your language and theme, and a copy of your recent data so that it works without internet. The saved copy is removed when you log out. Expenses that you add offline stay on the device until they are sent.',
        'The only cookie is the one that keeps you logged in.',
      ],
    },
    {
      heading: 'How long data is kept',
      text: [
        'Your data stays until you delete it or delete your account. Deleting your account removes your data from the app at once. Recovery copies made by the database company can remain for a short time before they are overwritten.',
        'Shared household expenses stay for the other members, without your name.',
      ],
    },
    {
      heading: 'Your choices',
      list: [
        'See and correct your data in the app.',
        'Download all of it in Settings, under Backup.',
        'Delete your account in Settings, or ask by email.',
      ],
    },
    {
      heading: 'The demo',
      text: ['The demo account is shared by everybody and starts again every day. Never type real expenses or messages into it.'],
    },
    {
      heading: 'Children',
      text: ['The app is not made for children under 13.'],
    },
    {
      heading: 'Changes and questions',
      text: ['If this policy changes, the new text and date appear on this page. For any question about your data, write to the address below.'],
    },
  ],
  ar: [
    {
      heading: 'باختصار',
      list: [
        'يحفظ التطبيق ما تعطيه له فقط ليوضح لك أين تذهب أموالك.',
        'لا تُباع بياناتك، ولا توجد إعلانات ولا تتبّع.',
        'لا يتصل التطبيق ببنكك أبدًا ولا يطلب كلمة مرور البنك.',
        'يمكنك تنزيل بياناتك أو حذف حسابك في أي وقت.',
      ],
    },
    {
      heading: 'من يدير هذا التطبيق',
      text: ['Smart Expense Tracker مشروع شخصي مجاني من Anjali P في قطر. عنوان البريد الإلكتروني في آخر هذه الصفحة.'],
    },
    {
      heading: 'ما الذي يحفظه التطبيق',
      list: [
        'حسابك: بريدك الإلكتروني وإعداداتك. تُحفظ كلمة المرور بصيغة مشفّرة باتجاه واحد (hash)، فلا يستطيع أحد قراءتها.',
        'سجلاتك المالية: المصروفات والدخل والميزانيات والأهداف والقروض وأسماء الحسابات وأرصدتها والوسوم والإيصالات التي تضيفها.',
        'رسائل البنك، فقط إذا لصقتها أو أعددت هاتفك لإرسالها: المرسل والنص والمبلغ والمتجر والتاريخ الموجود فيها.',
        'أسرتك إذا انضممت إلى واحدة: المصروفات التي تشاركها ومن يدين لمن. يستطيع الأعضاء الآخرون رؤيتها ورؤية بريدك الإلكتروني.',
        'للأمان: المتصفح ووقت كل تسجيل دخول، ومحاولات الدخول الفاشلة مع عنوان IP. تُحذف المحاولات الفاشلة بعد يوم تقريبًا.',
      ],
    },
    {
      heading: 'رسائل البنك',
      text: [
        'لا يستطيع التطبيق فتح الرسائل في هاتفك. تصله فقط الرسائل التي ترسلها أنت، أو يرسلها إعداد تلقائي قمت به.',
        'قبل حفظ الرسالة تُختصر أرقام البطاقات والحسابات الطويلة إلى آخر أربعة أرقام، ويُخفى الرصيد عندما يتعرف عليه التطبيق. وفي رسائل كلمة المرور لمرة واحدة يُخفى الرمز أيضًا. تكتب بعض البنوك رسائلها بطرق غير معتادة، لذا راجع القائمة وأخبرني إذا لم يُخفَ شيء.',
      ],
    },
    {
      heading: 'الإيصالات',
      text: ['تُقرأ صور الإيصالات على خادم التطبيق نفسه، ولا تُرسل إلى شركة أخرى لقراءتها.'],
    },
    {
      heading: 'من يتعامل مع البيانات أيضًا',
      text: ['يستخدم التطبيق هذه الشركات ليعمل، وهي تتعامل مع البيانات لتقديم خدمتها فقط:'],
      list: [
        'Render تشغّل الخادم. قد تحتوي سجلاتها التقنية على عنوان IP الخاص بك.',
        'Neon تخزّن قاعدة البيانات.',
        'Google (Gmail) ترسل رسائل التطبيق، مثل روابط إعادة تعيين كلمة المرور ودعوات الأسرة والتذكيرات التي تفعّلها.',
        'Sentry، إذا كانت مفعّلة، تستلم تقارير الأخطاء التقنية. تحتوي على رقم حساب، دون البريد الإلكتروني ودون المبالغ المكتوبة في النماذج.',
      ],
    },
    {
      heading: 'كيف تُحمى بياناتك',
      text: [
        'الاتصال مشفّر، ويمكنك تفعيل تسجيل الدخول بخطوتين في الإعدادات. لا يستطيع المستخدمون الآخرون رؤية بياناتك إلا إذا شاركتها في أسرة.',
        'كما في معظم التطبيقات، يستطيع من يدير التطبيق تقنيًا فتح قاعدة البيانات. أفعل ذلك فقط لإبقاء التطبيق يعمل أو لإصلاح مشكلة تبلغ عنها.',
      ],
    },
    {
      heading: 'على جهازك',
      text: [
        'يحتفظ التطبيق بتسجيل دخولك ولغتك ومظهر التطبيق ونسخة من بياناتك الأخيرة ليعمل دون إنترنت. تُزال النسخة المحفوظة عند تسجيل الخروج. المصروفات التي تضيفها دون اتصال تبقى على الجهاز حتى تُرسل.',
        'ملف تعريف الارتباط الوحيد هو الذي يبقيك مسجلًا للدخول.',
      ],
    },
    {
      heading: 'مدة حفظ البيانات',
      text: [
        'تبقى بياناتك حتى تحذفها أو تحذف حسابك. حذف الحساب يزيل بياناتك من التطبيق فورًا. قد تبقى نسخ الاسترداد لدى شركة قاعدة البيانات مدة قصيرة قبل استبدالها.',
        'تبقى مصروفات الأسرة المشتركة للأعضاء الآخرين دون اسمك.',
      ],
    },
    {
      heading: 'خياراتك',
      list: [
        'عرض بياناتك وتصحيحها في التطبيق.',
        'تنزيلها كلها من الإعدادات، في قسم النسخ الاحتياطي.',
        'حذف حسابك من الإعدادات، أو طلب ذلك بالبريد الإلكتروني.',
      ],
    },
    {
      heading: 'النسخة التجريبية',
      text: ['الحساب التجريبي مشترك بين الجميع ويبدأ من جديد كل يوم. لا تكتب فيه مصروفات أو رسائل حقيقية أبدًا.'],
    },
    {
      heading: 'الأطفال',
      text: ['التطبيق غير مخصص للأطفال دون 13 عامًا.'],
    },
    {
      heading: 'التغييرات والأسئلة',
      text: ['إذا تغيرت هذه السياسة، يظهر النص والتاريخ الجديدان في هذه الصفحة. لأي سؤال عن بياناتك اكتب إلى العنوان أدناه.'],
    },
  ],
};
