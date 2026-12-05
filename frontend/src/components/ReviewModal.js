import React, { useState } from 'react';
import { submitDoctorReview } from '../api/doctorApi';
import { sanitizeText } from '../utils/sanitize';
import './ReviewModal.css';

/**
 * Star Rating + Review Modal.
 * Shows after appointment end_time has passed.
 */
export default function ReviewModal({ doctorId, doctorName, patientId, patientName, appointmentId, onClose, onSubmitted }) {
  const [rating, setRating] = useState(0);
  const [hoverRating, setHoverRating] = useState(0);
  const [reviewText, setReviewText] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (rating === 0) {
      setError('Please select a star rating.');
      return;
    }
    setError('');
    setLoading(true);

    try {
      await submitDoctorReview(doctorId, {
        patient_id: patientId,
        patient_name: sanitizeText(patientName),
        rating,
        review_text: reviewText ? sanitizeText(reviewText) : null,
      });
      if (onSubmitted) onSubmitted();
      onClose();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to submit review.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="review-modal-overlay" onClick={onClose}>
      <div className="review-modal" onClick={(e) => e.stopPropagation()} id="review-modal">
        <div className="review-modal__header">
          <h2><i className="bi bi-star-fill"></i> Leave a Review</h2>
          <button className="review-modal__close" onClick={onClose}>
            <i className="bi bi-x-lg"></i>
          </button>
        </div>

        <form onSubmit={handleSubmit} className="review-modal__body">
          <p className="review-modal__doctor-name">{doctorName}</p>

          {error && (
            <div className="review-alert review-alert--error">
              <i className="bi bi-exclamation-triangle-fill"></i>{error}
            </div>
          )}

          {/* Star Rating */}
          <div className="review-stars" id="review-stars">
            <label>Your Rating</label>
            <div className="stars-row">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  className={`star-btn ${star <= (hoverRating || rating) ? 'star-btn--active' : ''}`}
                  onClick={() => setRating(star)}
                  onMouseEnter={() => setHoverRating(star)}
                  onMouseLeave={() => setHoverRating(0)}
                  id={`star-${star}`}
                >
                  <i className={`bi ${star <= (hoverRating || rating) ? 'bi-star-fill' : 'bi-star'}`}></i>
                </button>
              ))}
              <span className="star-label">
                {rating === 1 && 'Poor'}
                {rating === 2 && 'Fair'}
                {rating === 3 && 'Good'}
                {rating === 4 && 'Very Good'}
                {rating === 5 && 'Excellent'}
              </span>
            </div>
          </div>

          {/* Review Text */}
          <div className="review-text-field">
            <label htmlFor="review-text">Your Review (Optional)</label>
            <textarea
              id="review-text"
              value={reviewText}
              onChange={(e) => setReviewText(e.target.value)}
              placeholder="Share your experience with this doctor..."
              rows={4}
            />
          </div>

          <div className="review-modal__footer">
            <button type="button" className="review-cancel-btn" onClick={onClose}>Cancel</button>
            <button type="submit" className="review-submit-btn" disabled={loading} id="submit-review">
              {loading ? (
                <><span className="spinner-border spinner-border-sm me-2"></span>Submitting...</>
              ) : (
                <><i className="bi bi-send-fill"></i>Submit Review</>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
