import React from 'react';
import './EmptyState.css';

/**
 * Reusable Empty State Component for lists and data grids.
 * Displays an icon illustration, title, helpful description, and an optional Action button.
 */
export default function EmptyState({
  title = 'No Data Found',
  description = 'There are currently no items to display.',
  icon = 'bi-inbox-fill',
  actionButton = null, // { label: string, onClick: function, icon?: string }
}) {
  return (
    <div className="empty-state-card" id="empty-state-card">
      <div className="empty-state-icon">
        <i className={`bi ${icon}`}></i>
      </div>
      <h3 className="empty-state-title">{title}</h3>
      <p className="empty-state-description">{description}</p>

      {actionButton && (
        <button
          className="empty-state-action-btn"
          onClick={actionButton.onClick}
          id="empty-state-action-btn"
        >
          {actionButton.icon && <i className={`bi ${actionButton.icon} me-2`}></i>}
          {actionButton.label}
        </button>
      )}
    </div>
  );
}
