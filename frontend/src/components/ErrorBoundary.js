import React from 'react';
import logger from '../utils/logger';
import './ErrorBoundary.css';

/**
 * React Error Boundary Component.
 * Catches JavaScript errors anywhere in its child component tree,
 * logs the crash details via logger.error(), and displays a graceful fallback UI.
 */
class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    // Update state so the next render will show the fallback UI.
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    // Log the crash using central logger
    logger.error('React UI Crash Caught by ErrorBoundary', {
      error: error?.toString(),
      componentStack: errorInfo?.componentStack,
    });
    this.setState({ errorInfo });
  }

  handleReload = () => {
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="error-boundary-container" id="error-boundary-fallback">
          <div className="error-boundary-card">
            <div className="error-boundary-icon">
              <i className="bi bi-exclamation-triangle-fill"></i>
            </div>
            <h2>Something went wrong</h2>
            <p>
              An unhandled UI error occurred. Our engineering team has been notified via log monitoring.
            </p>

            {process.env.NODE_ENV !== 'production' && this.state.error && (
              <div className="error-boundary-details">
                <strong>{this.state.error.toString()}</strong>
                <pre>{this.state.errorInfo?.componentStack}</pre>
              </div>
            )}

            <div className="error-boundary-actions">
              <button className="error-boundary-btn" onClick={this.handleReload} id="reload-app-btn">
                <i className="bi bi-arrow-clockwise me-2"></i>
                Reload Application
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
