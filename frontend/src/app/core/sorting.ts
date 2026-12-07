import { SortColumn, SortOption } from './models';

/**
 * What happens when a column header is clicked:
 * the same column again flips the direction; a new column starts with the most useful direction
 * (newest date / largest amount first, A to Z for text).
 */
export function nextSort(current: SortOption, column: SortColumn): SortOption {
  if (current === column) {
    return `-${column}`;
  }
  if (current === `-${column}`) {
    return column;
  }
  return column === 'date' || column === 'amount' ? `-${column}` : column;
}

/** The little arrow shown next to the sorted column header. */
export function sortArrow(current: SortOption, column: SortColumn): string {
  if (current === column) {
    return '▲';
  }
  if (current === `-${column}`) {
    return '▼';
  }
  return '';
}
