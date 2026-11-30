// The one data table (036-1): a scroller with a .rows table, the shape
// every settings table rides, so a wide trail scrolls inside its card
// instead of stretching the column. Cells are the caller's rendered
// content, because the settings tables carry buttons and badges, not
// only words.
import type { ReactNode } from 'react';

interface DataTableProps {
  columns: string[];
  rows: ReactNode[][];
  /** The honest empty state, when there is nothing to row. */
  empty?: string;
  /** Wrap the table in its own scroller; off on a page that is one scroller. */
  scroll?: boolean;
}

/** The one data table: a .rows table and the caller's rendered cells. */
export default function DataTable({
  columns, rows, empty, scroll = true,
}: DataTableProps) {
  if (!rows.length && empty) {
    return <p className="empty">{empty}</p>;
  }
  const table = (
    <table className="rows">
      <thead>
        <tr>
          {columns.map((label) => (
            <th scope="col" key={label}>{label}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((cells, rowIndex) => (
          // The rows are a rendered snapshot keyed by position; the
          // documents that feed them reorder wholesale, never per row.
          <tr key={rowIndex}>
            {cells.map((cell, cellIndex) => (
              // eslint-disable-next-line react/no-array-index-key
              <td key={cellIndex}>{cell}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
  return scroll ? <div className="table-scroll">{table}</div> : table;
}
