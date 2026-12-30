import type { TextSection } from '../../components/text-sections/text-sections';
import type { Lang } from '../../core/i18n/i18n.service';

export const DELETE_ACCOUNT: Record<Lang, { steps: TextSection[]; details: TextSection[] }> = {
  en: {
    steps: [
      {
        heading: 'Delete it yourself in Smart Expense Tracker',
        list: [
          'Log in and open Settings.',
          'If you want to keep a copy, download a backup first.',
          'Go to Delete account at the bottom, type your password and the word DELETE, and press Delete my account.',
        ],
      },
    ],
    details: [
      {
        heading: 'What is deleted',
        text: ['Your account and everything in it: expenses, income, budgets, goals, loans, accounts, receipts, bank SMS, tags and logins. This happens at once and cannot be undone.'],
      },
      {
        heading: 'What stays',
        list: [
          'Expenses you shared in a household stay for the other members, without your name.',
          'Recovery copies made by the database company can remain for a short time before they are overwritten.',
        ],
      },
      {
        heading: 'If you cannot log in',
        text: ['Reset your password first, or send an email from the address of your account and ask for it to be deleted. It will be done within 30 days. Never send your password.'],
      },
    ],
  },
  ar: {
    steps: [
      {
        heading: 'احذفه بنفسك في Smart Expense Tracker',
        list: [
          'سجّل الدخول وافتح الإعدادات.',
          'إذا أردت الاحتفاظ بنسخة، فنزّل نسخة احتياطية أولًا.',
          'انتقل إلى حذف الحساب في الأسفل، واكتب كلمة المرور وكلمة التأكيد، ثم اضغط زر حذف حسابي.',
        ],
      },
    ],
    details: [
      {
        heading: 'ما الذي يُحذف',
        text: ['حسابك وكل ما فيه: المصروفات والدخل والميزانيات والأهداف والقروض والحسابات والإيصالات ورسائل البنك والوسوم وتسجيلات الدخول. يحدث ذلك فورًا ولا يمكن التراجع عنه.'],
      },
      {
        heading: 'ما الذي يبقى',
        list: [
          'المصروفات التي شاركتها في أسرة تبقى للأعضاء الآخرين دون اسمك.',
          'قد تبقى نسخ الاسترداد لدى شركة قاعدة البيانات مدة قصيرة قبل استبدالها.',
        ],
      },
      {
        heading: 'إذا لم تستطع تسجيل الدخول',
        text: ['أعد تعيين كلمة المرور أولًا، أو أرسل رسالة من البريد المسجّل في حسابك واطلب حذفه. سيتم ذلك خلال 30 يومًا. لا ترسل كلمة مرورك أبدًا.'],
      },
    ],
  },
};
