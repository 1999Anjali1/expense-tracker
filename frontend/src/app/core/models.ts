// TypeScript shapes that match the FastAPI schemas (backend/app/schemas.py)

export type Category = 'Food' | 'Transport' | 'Bills' | 'Shopping' | 'Health' | 'Other';

export interface Expense {
  id: number;
  amount: number;
  category: Category;
  description: string;
  spent_on: string; // "2026-12-07"
}

export type ExpenseInput = Omit<Expense, 'id'>;

export type BudgetLevel = 'OK' | 'WARNING' | 'OVER_BUDGET' | 'NO_BUDGET';

export interface BudgetStatus {
  budget: number | null;
  spent: number;
  remaining: number | null;
  percent: number | null;
  level: BudgetLevel;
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
  total: number;
  by_category: CategoryTotal[];
  monthly_totals: MonthTotal[];
  top_expenses: Expense[];
  budget: BudgetStatus;
}

export interface User {
  id: number;
  email: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

// ---------- Search (Expenses page) ----------
export type SortColumn = 'date' | 'amount' | 'category' | 'description';
export type SortOption = SortColumn | `-${SortColumn}`; // "-" = largest / newest first

export interface SearchParams {
  q: string;
  category: Category | '';
  date_from: string;
  date_to: string;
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
