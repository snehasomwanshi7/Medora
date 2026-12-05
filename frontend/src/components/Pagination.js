import React from 'react';
import './Pagination.css';

/**
 * Pagination with Previous / Next buttons and "Page X of Y" indicator.
 * Strictly 5 results per page.
 */
export default function Pagination({ page, totalPages, onPageChange }) {
  if (totalPages <= 1) return null;

  const pages = [];
  const maxVisible = 5;
  let start = Math.max(1, page - Math.floor(maxVisible / 2));
  let end = Math.min(totalPages, start + maxVisible - 1);
  if (end - start + 1 < maxVisible) {
    start = Math.max(1, end - maxVisible + 1);
  }

  for (let i = start; i <= end; i++) {
    pages.push(i);
  }

  return (
    <nav className="pagination-section" id="pagination" aria-label="Search results pagination">
      <div className="pagination-controls">
        {/* Previous */}
        <button
          id="pagination-prev"
          className="pagination-btn pagination-btn--nav"
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          aria-label="Previous page"
        >
          <i className="bi bi-chevron-left"></i>
          <span>Previous</span>
        </button>

        {/* Page Numbers */}
        <div className="pagination-pages">
          {start > 1 && (
            <>
              <button className="pagination-btn pagination-btn--page" onClick={() => onPageChange(1)}>1</button>
              {start > 2 && <span className="pagination-ellipsis">...</span>}
            </>
          )}
          {pages.map((p) => (
            <button
              key={p}
              className={`pagination-btn pagination-btn--page ${p === page ? 'pagination-btn--active' : ''}`}
              onClick={() => onPageChange(p)}
              aria-current={p === page ? 'page' : undefined}
            >
              {p}
            </button>
          ))}
          {end < totalPages && (
            <>
              {end < totalPages - 1 && <span className="pagination-ellipsis">...</span>}
              <button className="pagination-btn pagination-btn--page" onClick={() => onPageChange(totalPages)}>{totalPages}</button>
            </>
          )}
        </div>

        {/* Next */}
        <button
          id="pagination-next"
          className="pagination-btn pagination-btn--nav"
          onClick={() => onPageChange(page + 1)}
          disabled={page >= totalPages}
          aria-label="Next page"
        >
          <span>Next</span>
          <i className="bi bi-chevron-right"></i>
        </button>
      </div>

      <p className="pagination-info">
        Page <strong>{page}</strong> of <strong>{totalPages}</strong>
      </p>
    </nav>
  );
}
