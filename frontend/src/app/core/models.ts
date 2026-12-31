// TypeScript shapes that match the FastAPI schemas (backend/app/schemas.py)

/** The 6 built-in categories (shared household expenses use only these). */
export type BuiltInCategory = 'Food' | 'Transport' | 'Bills' | 'Shopping' | 'Health' | 'Other';
/** A category name: a built-in one or one the user made ("Kids school"). */
export type Category = string;

/** One category with its look. id is null for the built-in ones (they cannot be changed). */
export interface CategoryInfo {
  id: number | null;
  name: string;
  color: string; // "#2e86de"
  icon: string; // an emoji
  builtin: boolean;
  hidden: boolean; // not offered when adding expenses; the history stays
  expense_count: number;
}

export interface CategoryInput {
  name: string;
  color: string;
  icon: string;
}

export interface Expense {
  id: number;
  amount: number;
  category: Category;
  description: string;
  spent_on: string; // "2026-12-07"
  account_id: number | null; // the wallet it was paid from (optional)
  tags: string[]; // e.g. ["trip-india", "work"], A-Z
  split_id: string | null; // set when it is one part of a split receipt
  has_receipt: boolean; // a receipt photo / PDF is attached
  // Paid in another currency: what was paid, in what, and the rate (`amount` is converted)
  original_amount: number | null; // e.g. 1000
  original_currency: Currency | null; // e.g. "INR"
  exchange_rate: number | null; // e.g. 0.0437 (1 INR = 0.0437 QAR)
  source?: 'sms' | null; // "sms": read from a bank SMS
}

export type ExpenseInput = Omit<Expense, 'id' | 'split_id' | 'has_receipt' | 'source'>;

export interface ReceiptInfo {
  content_type: string; // "image/jpeg" or "application/pdf"
  size: number; // bytes
  original_name: string;
  created_at: string;
}

/** What was read from a receipt photo or PDF. Any field can be missing. */
export interface ReceiptScan {
  merchant: string | null;
  total: number | null;
  spent_on: string | null; // "2026-12-09"
  category: string; // suggested from the shop name
  text: string; // what was read
}

export interface StorageUse {
  used: number;
  limit: number;
}

// ---------- One receipt split across categories ----------
export interface SplitPart {
  category: Category;
  amount: number;
}

export interface SplitInput {
  description: string;
  spent_on: string;
  account_id: number | null;
  tags: string[];
  parts: SplitPart[]; // 2-10, each category once
}

export interface SplitReceipt extends SplitInput {
  split_id: string;
  total: number;
  parts: Expense[]; // each part is a normal expense
}

/** One tag with how many expenses have it and their total. */
export interface TagSummary {
  name: string;
  count: number;
  total: number;
}

export type BudgetLevel = 'OK' | 'WARNING' | 'OVER_BUDGET' | 'NO_BUDGET';

export interface BudgetStatus {
  budget: number | null;
  spent: number;
  remaining: number | null;
  percent: number | null;
  level: BudgetLevel;
  /** budget = monthly_amount + carried_over (unspent money from earlier months). */
  monthly_amount: number | null;
  carried_over: number;
  /** Is carrying unspent money over turned on? */
  carry_over: boolean;
}

export interface CategoryTotal {
  category: Category;
  total: number;
  percent: number;
}

export interface MonthTotal {
  month: string;
  total: number;
}

export interface Summary {
  month: string;
  total: number; // spent
  income: number;
  savings: number; // income - spent
  savings_rate: number | null; // % of income saved
  by_category: CategoryTotal[];
  monthly_totals: MonthTotal[];
  top_expenses: Expense[];
  budget: BudgetStatus;
}

/** An ISO 4217 code: 'QAR', 'INR', 'KES'… (every currency in core/currencies.ts) */
export type Currency = string;

export interface User {
  id: number;
  email: string;
  currency: Currency; // your own currency: every amount is in it (others are converted)
  bill_reminders: boolean; // email a few days before recurring expenses are due
  totp_enabled: boolean; // two-factor login is on
}

/** The password was right, but the account has two-factor login: a code is needed. */
export interface TwoFactorChallenge {
  two_factor_required: true;
  challenge: string;
}

export interface TwoFactorSetup {
  secret: string;
  otpauth_uri: string;
  qr_png: string; // data:image/png;base64,...
}

/** What a login attempt gives back: logged in, or "now enter the code". */
export type LoginResult = { twoFactor: false; user: User } | { twoFactor: true; challenge: string };

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in?: number;
}

// ---------- Search (Expenses page) ----------
export type SortColumn = 'date' | 'amount' | 'category' | 'description';
export type SortOption = SortColumn | `-${SortColumn}`; // "-" = largest / newest first

export interface SearchParams {
  q: string;
  category: Category | '';
  date_from: string;
  date_to: string;
  account_id: number | '';
  tag: string;
  sort: SortOption;
  page: number;
  page_size: number;
}

export interface ExpensePage {
  items: Expense[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

// ---------- Income ----------
export type IncomeSource = 'Salary' | 'Freelance' | 'Business' | 'Investment' | 'Gift' | 'Other';

export interface Income {
  id: number;
  amount: number;
  source: IncomeSource;
  description: string;
  received_on: string;
  account_id: number | null;
}

export type IncomeInput = Omit<Income, 'id'>;

/** One month in the trend chart: money out and money in. */
export interface TrendMonth {
  month: string;
  total: number; // spent
  income: number;
}

// ---------- Budget per category (Budgets page) ----------
/** One category for one month: its limit (null = none), what was spent and how far along it is. */
export interface CategoryBudgetStatus extends BudgetStatus {
  category: Category;
}

// ---------- Recurring (monthly) expenses ----------
/** A payment that came back every month and is not a recurring expense yet. */
export interface SubscriptionSuggestion {
  key: string;
  description: string;
  category: Category;
  amount: number; // the usual amount
  amount_varies: boolean;
  day_of_month: number;
  times: number; // how many payments were found
  first_date: string;
  last_date: string;
  next_due: string; // when the recurring expense would start
  yearly_cost: number;
}

export interface Recurring {
  id: number;
  amount: number;
  category: Category;
  description: string;
  day_of_month: number; // repeats on this day every month
  next_due: string; // date of the next expense the app will add
  active: boolean;
  account_id: number | null;
}

/** spent_on = the date of the first expense; it then repeats on that day each month. */
export interface RecurringInput {
  amount: number;
  category: Category;
  description: string;
  spent_on: string;
  active?: boolean;
  account_id: number | null;
}

// ---------- Reports page ----------
export interface YearMonth {
  month: string;
  spent: number;
  income: number;
  savings: number;
}

export interface YearReport {
  year: number;
  months: YearMonth[]; // always 12, January first
  total_spent: number;
  total_income: number;
  total_savings: number;
  savings_rate: number | null;
  by_category: CategoryTotal[];
}

export interface CategoryChange {
  category: Category;
  this_month: number;
  last_month: number;
  change: number;
  change_percent: number | null; // null = nothing last month to compare with
}

export interface MonthComparison {
  month: string;
  previous_month: string;
  total_this_month: number;
  total_last_month: number;
  change: number;
  change_percent: number | null;
  categories: CategoryChange[];
}

// ---------- Login sessions (Settings page) ----------
export interface Session {
  id: number;
  user_agent: string;
  session_started: string; // when this browser logged in
  last_active: string;
  current: boolean; // the browser you are using now
}

// ---------- Savings goals ----------
export type GoalStatus = 'ON_TRACK' | 'ACHIEVED' | 'OVERDUE';

export interface Goal {
  id: number;
  name: string;
  target_amount: number;
  target_date: string | null;
  saved: number;
  remaining: number;
  percent: number;
  months_left: number | null;
  monthly_needed: number | null; // save this much a month to reach it on time
  status: GoalStatus;
}

export interface GoalInput {
  name: string;
  target_amount: number;
  target_date: string | null;
  starting_amount?: number;
}

export interface Contribution {
  id: number;
  amount: number; // negative = money taken out
  made_on: string;
}

// ---------- Bank statement import ----------
export type AmountSign = 'negative' | 'positive';
export type CategorySource = 'learned' | 'keyword' | 'default';

export interface ColumnMapping {
  date: string;
  description: string;
  amount: string | null;
  debit: string | null;
  credit: string | null;
  date_format: string;
  sign: AmountSign;
}

export interface ImportRow {
  line: number;
  spent_on: string;
  description: string;
  amount: number;
  category: Category;
  category_source: CategorySource;
  duplicate: boolean;
}

export interface ImportPreview {
  columns: string[];
  mapping: ColumnMapping;
  rows: ImportRow[];
  skipped_income: number;
  errors: string[];
}

// ---------- Accounts (wallets) and transfers ----------
export type AccountKind = 'Cash' | 'Bank' | 'Credit card' | 'Savings';

export interface Account {
  id: number;
  name: string;
  kind: AccountKind;
  opening_balance: number;
  money_in: number;
  money_out: number;
  balance: number; // negative = you owe (e.g. a credit card)
  transactions: number;
}

export interface AccountsOverview {
  accounts: Account[];
  net_worth: number;
}

export interface AccountInput {
  name: string;
  kind: AccountKind;
  opening_balance: number;
}

export interface Transfer {
  id: number;
  from_account_id: number;
  to_account_id: number;
  amount: number;
  made_on: string;
  note: string;
}

export type TransferInput = Omit<Transfer, 'id'>;

// ---------- Shared household ----------
export type HouseholdRole = 'owner' | 'member';

export interface HouseholdMember {
  user_id: number;
  email: string;
  role: HouseholdRole;
  balance: number; // + = the others owe them, - = they owe the others
}

export interface Debt {
  from_user_id: number;
  to_user_id: number;
  amount: number;
}

export interface Invite {
  id: number;
  email: string;
  expires_at: string;
  link?: string;
  emailed?: boolean; // false: the owner has to share the link
}

export interface Household {
  id: number;
  name: string;
  my_role: HouseholdRole;
  members: HouseholdMember[];
  debts: Debt[];
  invites: Invite[];
}

export interface InvitePreview {
  household_name: string;
  invited_email: string;
  expires_at: string;
}

export interface SharedExpense {
  id: number;
  amount: number;
  category: BuiltInCategory;
  description: string;
  spent_on: string;
  paid_by_id: number | null; // null = a former member
  created_by_id: number | null;
  shares: { user_id: number | null; amount: number }[];
}

export interface SharedExpenseInput {
  amount: number;
  category: BuiltInCategory;
  description: string;
  spent_on: string;
  paid_by_id: number;
  split_between: number[];
}

export interface Settlement {
  id: number;
  from_user_id: number | null;
  to_user_id: number | null;
  amount: number;
  made_on: string;
}

// ---------- Month calendar ----------
export interface CalendarDay {
  date: string; // "2026-12-09"
  spent: number;
  expenses: number; // how many
  income: number;
}

/** A recurring expense that will be added on this day (not paid yet). */
export interface CalendarBill {
  date: string;
  recurring_id: number;
  description: string;
  category: Category;
  amount: number;
}

export interface CalendarMonth {
  month: string;
  days: CalendarDay[]; // every day, the 1st first
  bills: CalendarBill[];
  total_spent: number;
  total_income: number;
  bills_total: number;
  busiest_day: number;
}

/** 1 base = rate quote on that day. */
export interface ExchangeRate {
  base: Currency;
  quote: Currency;
  day: string;
  rate: number;
}

// ---------- Loans and the payoff plan ----------
export interface LoanInput {
  name: string;
  balance: number; // still owed
  annual_rate: number; // % a year
  monthly_payment: number;
}

export interface Loan extends LoanInput {
  id: number;
  payoff_months: number | null; // with only the monthly payment (null = never)
  covers_interest: boolean;
}

export type PayoffStrategy = 'minimum' | 'avalanche' | 'snowball';

export interface StrategyResult {
  strategy: PayoffStrategy;
  months: number | null;
  debt_free_on: string | null;
  total_interest: number;
  interest_saved: number;
  months_saved: number | null;
  order: string[];
  balances: number[]; // total owed at the end of each month
}

export interface LoanPlan {
  extra: number;
  monthly_total: number;
  total_owed: number;
  strategies: StrategyResult[];
  recommended: PayoffStrategy;
}

/** What a restore put back. */
export interface RestoreResult {
  expenses: number;
  income: number;
  accounts: number;
  goals: number;
  loans: number;
  receipts_removed: number; // receipt photos are not in the file
}

// ---------- Bank SMS ----------

export type SmsStatus = 'added' | 'check' | 'ignored' | 'removed';

/** Is a phone linked to send bank SMS? */
export interface SmsLinkStatus {
  enabled: boolean;
  created_at: string | null;
  last_used_at: string | null; // the last SMS the phone sent
}

/** Shown once, right after making a key. */
export interface SmsLinkCreated {
  key: string;
  inbox_url: string;
}

/** What happened to one SMS. */
export interface SmsResult {
  id: number;
  status: SmsStatus;
  reason: string;
  duplicate: boolean;
  amount: number | null;
  currency: string | null;
  merchant: string | null;
  expense_id: number | null;
}

/** A received SMS, what was read from it and the expense it became. */
export interface SmsMessage {
  id: number;
  received_at: string;
  sender: string | null;
  text: string; // card number and balance hidden
  kind: 'payment' | 'refund' | 'income' | 'withdrawal' | 'ignored' | 'unclear';
  status: SmsStatus;
  reason: string;
  amount: number | null;
  currency: string | null;
  merchant: string | null;
  card_last4: string | null;
  paid_at: string | null; // "2026-12-19T18:14:00" (the bank's local time)
  expense_id: number | null;
  income_id: number | null;
  category: string | null;
  description: string | null; // the expense's description: the "reason", editable
}

export interface SmsList {
  messages: SmsMessage[];
  counts: Partial<Record<SmsStatus, number>>;
}

export interface SmsChange {
  category?: string;
  description?: string;
}
