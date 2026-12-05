import React, { useState, useEffect } from 'react';
import { useTranslation } from '../i18n';
import { getActiveAds } from '../api/doctorApi';
import './AdBanner.css';

/**
 * Reusable Advertisement Banner Component.
 * Fetches active ad based on location prop ('HOME_BANNER' | 'SEARCH_SIDEBAR').
 * Collapses gracefully (returns null) if no active ad exists.
 */
export default function AdBanner({ location = 'HOME_BANNER' }) {
  const { t } = useTranslation();
  const [ad, setAd] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    async function fetchAd() {
      try {
        const ads = await getActiveAds(location);
        if (isMounted) {
          if (ads && ads.length > 0) {
            // Pick the latest active ad or random active ad
            setAd(ads[0]);
          } else {
            setAd(null);
          }
        }
      } catch (err) {
        console.error(`Failed to fetch ad for location ${location}:`, err);
        if (isMounted) setAd(null);
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    fetchAd();
    return () => {
      isMounted = false;
    };
  }, [location]);

  if (loading || !ad) {
    return null; // Collapse gracefully if loading or no ad available
  }

  const isHomeBanner = location === 'HOME_BANNER';

  return (
    <div
      className={`ad-banner ad-banner--${location.toLowerCase().replace('_', '-')}`}
      id={`ad-banner-${location.toLowerCase().replace('_', '-')}`}
    >
      <a
        href={ad.target_link}
        target="_blank"
        rel="noopener noreferrer"
        className="ad-banner__link"
        id={`ad-link-${ad.id}`}
      >
        <div className="ad-banner__badge">
          <i className="bi bi-megaphone-fill me-1"></i> {t('sponsored')}
        </div>

        {ad.image_url && (
          <div className="ad-banner__image-container">
            <img
              src={ad.image_url}
              alt={ad.title}
              className="ad-banner__image"
              onError={(e) => {
                e.target.style.display = 'none';
              }}
            />
          </div>
        )}

        <div className="ad-banner__content">
          <h4 className="ad-banner__title">{ad.title}</h4>
          <span className="ad-banner__cta">
            {t('learn_more')} <i className="bi bi-arrow-right-circle-fill ms-1"></i>
          </span>
        </div>
      </a>
    </div>
  );
}
