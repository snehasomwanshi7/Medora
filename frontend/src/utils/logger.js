/**
 * Central Frontend Logging Utility for React Application.
 * Wraps console logging methods and manages environment log levels.
 *
 * Behavior:
 *   - Development / Staging: Logs INFO, WARN, and ERROR messages to browser console.
 *   - Production: Suppresses INFO and WARN messages (preventing user console spam),
 *     while keeping ERROR logs active for crash monitoring.
 */

const IS_PRODUCTION = process.env.NODE_ENV === 'production' || process.env.REACT_APP_ENV === 'prd';

export const logger = {
  /**
   * Log informational event (suppressed in production).
   * @param {string} message - Information payload title
   * @param {any} [data] - Optional metadata object or payload
   */
  info: (message, data) => {
    if (!IS_PRODUCTION) {
      if (data !== undefined) {
        console.info(`[INFO] ${message}`, data);
      } else {
        console.info(`[INFO] ${message}`);
      }
    }
  },

  /**
   * Log warning event (suppressed in production).
   * @param {string} message - Warning title
   * @param {any} [data] - Optional metadata object
   */
  warn: (message, data) => {
    if (!IS_PRODUCTION) {
      if (data !== undefined) {
        console.warn(`[WARN] ${message}`, data);
      } else {
        console.warn(`[WARN] ${message}`);
      }
    }
  },

  /**
   * Log error event (always active in all environments).
   * @param {string} message - Error description
   * @param {any} [error] - Error object, stack trace, or response payload
   */
  error: (message, error) => {
    const timestamp = new Date().toISOString();
    if (error !== undefined) {
      console.error(`[ERROR ${timestamp}] ${message}`, error);
    } else {
      console.error(`[ERROR ${timestamp}] ${message}`);
    }
  },
};

export default logger;
