/**
 * Security & Anti-XSS Sanitization Utilities for React Frontend.
 * Ensures all user-generated strings (Symptoms Descriptions, Doctor Reviews, Comments)
 * are thoroughly sanitized and HTML entity encoded before rendering.
 */

/**
 * Encodes special HTML characters into safe HTML entities to prevent DOM XSS.
 * @param {string} str - Raw user input string
 * @returns {string} Sanitized string safe for JSX text nodes
 */
export function sanitizeText(str) {
  if (!str || typeof str !== 'string') return '';
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#x27;')
    .replace(/\//g, '&#x2F;');
}

/**
 * Strips dangerous HTML tags (<script>, <iframe>, <object>, inline event handlers)
 * while preserving safe formatting if HTML is needed.
 * @param {string} html - Raw HTML snippet
 * @returns {string} Sanitized HTML string
 */
export function sanitizeHtml(html) {
  if (!html || typeof html !== 'string') return '';
  
  // Create an in-memory document parser to strip script tags and dangerous attributes
  const parser = new DOMParser();
  const doc = parser.parseFromString(html, 'text/html');

  // Remove blacklisted elements
  const blacklistedTags = ['script', 'style', 'iframe', 'object', 'embed', 'form', 'base', 'meta'];
  blacklistedTags.forEach((tag) => {
    const elements = doc.querySelectorAll(tag);
    elements.forEach((el) => el.remove());
  });

  // Remove inline event handlers (onerror, onload, onclick, etc.) and javascript: links
  const allElements = doc.querySelectorAll('*');
  allElements.forEach((el) => {
    Array.from(el.attributes).forEach((attr) => {
      if (attr.name.startsWith('on') || (attr.name === 'href' && attr.value.toLowerCase().startsWith('javascript:'))) {
        el.removeAttribute(attr.name);
      }
    });
  });

  return doc.body.innerHTML || '';
}

export default {
  sanitizeText,
  sanitizeHtml,
};
