import React, { useState, useCallback, useRef, useEffect } from 'react';
import './DirectionsModal.css';

const GOOGLE_MAPS_API_KEY = process.env.REACT_APP_GOOGLE_MAPS_API_KEY || '';

const MAP_CONTAINER_STYLE = {
  width: '100%',
  height: '100%',
  borderRadius: '12px',
};

const DEFAULT_CENTER = { lat: 51.1657, lng: 10.4515 }; // Germany center
const MAP_LIBRARIES = ['places'];

/**
 * Attempts to dynamically require @react-google-maps/api.
 * Returns null components if the package isn't installed.
 */
function getGoogleMapsComponents() {
  try {
    const gmaps = require('@react-google-maps/api');
    return {
      GoogleMap: gmaps.GoogleMap,
      DirectionsRenderer: gmaps.DirectionsRenderer,
      useJsApiLoader: gmaps.useJsApiLoader,
    };
  } catch {
    return { GoogleMap: null, DirectionsRenderer: null, useJsApiLoader: null };
  }
}

const gmapsComponents = getGoogleMapsComponents();

/**
 * Inner map component — only rendered when @react-google-maps/api is available
 * and an API key is configured. This ensures hooks are always called.
 */
function MapPanel({ origin, destination, directions, onDirectionsResult }) {
  const { GoogleMap, DirectionsRenderer, useJsApiLoader } = gmapsComponents;

  const { isLoaded } = useJsApiLoader({
    googleMapsApiKey: GOOGLE_MAPS_API_KEY,
    libraries: MAP_LIBRARIES,
  });

  // Expose isLoaded upward via a ref or callback if needed
  useEffect(() => {
    if (isLoaded && onDirectionsResult) {
      onDirectionsResult('loaded', null);
    }
  }, [isLoaded, onDirectionsResult]);

  if (!isLoaded) {
    return (
      <div className="directions-modal__map-placeholder">
        <span className="spinner-border text-primary" role="status"></span>
        <p>Loading Google Maps...</p>
      </div>
    );
  }

  return (
    <GoogleMap
      mapContainerStyle={MAP_CONTAINER_STYLE}
      center={DEFAULT_CENTER}
      zoom={6}
      options={{
        zoomControl: true,
        streetViewControl: false,
        mapTypeControl: false,
        fullscreenControl: true,
      }}
    >
      {directions && DirectionsRenderer && (
        <DirectionsRenderer
          directions={directions}
          options={{
            polylineOptions: {
              strokeColor: '#2563eb',
              strokeWeight: 5,
              strokeOpacity: 0.85,
            },
          }}
        />
      )}
    </GoogleMap>
  );
}

/**
 * DirectionsModal — a Google Maps routing modal overlay.
 *
 * Props:
 *   - destination: string (hospital address)
 *   - doctorName: string
 *   - onClose: () => void
 */
export default function DirectionsModal({ destination, doctorName, onClose }) {
  const [origin, setOrigin] = useState('');
  const [directions, setDirections] = useState(null);
  const [isLoadingRoute, setIsLoadingRoute] = useState(false);
  const [isGeolocating, setIsGeolocating] = useState(false);
  const [error, setError] = useState('');
  const [showLocationDropdown, setShowLocationDropdown] = useState(false);
  const [routeInfo, setRouteInfo] = useState(null);
  const [mapsLoaded, setMapsLoaded] = useState(false);

  const modalRef = useRef(null);
  const originInputRef = useRef(null);

  const apiKeyMissing = !GOOGLE_MAPS_API_KEY;
  const hasGmapsPackage = gmapsComponents.GoogleMap !== null;
  const canShowMap = !apiKeyMissing && hasGmapsPackage;

  // Close on Escape key
  useEffect(() => {
    const handleEsc = (e) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', handleEsc);
    return () => document.removeEventListener('keydown', handleEsc);
  }, [onClose]);

  // Prevent body scroll while modal is open
  useEffect(() => {
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = ''; };
  }, []);

  // Close on click outside modal content
  const handleBackdropClick = (e) => {
    if (e.target === e.currentTarget) {
      onClose();
    }
  };

  // Callback from MapPanel when Google Maps SDK loads
  const handleMapCallback = useCallback((type) => {
    if (type === 'loaded') {
      setMapsLoaded(true);
    }
  }, []);

  // Use browser geolocation
  const handleUseCurrentLocation = useCallback(() => {
    setShowLocationDropdown(false);
    setError('');

    if (!navigator.geolocation) {
      setError('Geolocation is not supported by your browser.');
      return;
    }

    setIsGeolocating(true);

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const { latitude, longitude } = position.coords;
        const coordStr = `${latitude.toFixed(6)}, ${longitude.toFixed(6)}`;

        // Try reverse geocoding if Google Maps is loaded
        if (mapsLoaded && window.google) {
          try {
            const geocoder = new window.google.maps.Geocoder();
            const result = await new Promise((resolve, reject) => {
              geocoder.geocode(
                { location: { lat: latitude, lng: longitude } },
                (results, status) => {
                  if (status === 'OK' && results[0]) {
                    resolve(results[0].formatted_address);
                  } else {
                    reject(new Error('Geocoding failed'));
                  }
                }
              );
            });
            setOrigin(result);
          } catch {
            setOrigin(coordStr);
          }
        } else {
          setOrigin(coordStr);
        }

        setIsGeolocating(false);
      },
      (err) => {
        setIsGeolocating(false);
        switch (err.code) {
          case err.PERMISSION_DENIED:
            setError('Location permission denied. Please enter your address manually.');
            break;
          case err.POSITION_UNAVAILABLE:
            setError('Location unavailable. Please enter your address manually.');
            break;
          case err.TIMEOUT:
            setError('Location request timed out. Please try again.');
            break;
          default:
            setError('Unable to get your location. Please enter your address manually.');
        }
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
    );
  }, [mapsLoaded]);

  // Get directions route
  const handleGetRoute = useCallback(() => {
    if (!origin.trim()) {
      setError('Please enter a starting point.');
      return;
    }

    if (!mapsLoaded || !window.google) {
      setError('Google Maps is not loaded. Please configure your API key.');
      return;
    }

    setError('');
    setIsLoadingRoute(true);
    setDirections(null);
    setRouteInfo(null);

    const directionsService = new window.google.maps.DirectionsService();

    directionsService.route(
      {
        origin: origin.trim(),
        destination: destination,
        travelMode: window.google.maps.TravelMode.DRIVING,
      },
      (result, status) => {
        setIsLoadingRoute(false);
        if (status === window.google.maps.DirectionsStatus.OK) {
          setDirections(result);
          const leg = result.routes[0]?.legs[0];
          if (leg) {
            setRouteInfo({
              distance: leg.distance?.text || '',
              duration: leg.duration?.text || '',
            });
          }
        } else {
          setError(
            status === 'NOT_FOUND'
              ? 'Could not find one or both locations. Please check the addresses.'
              : status === 'ZERO_RESULTS'
              ? 'No route found between these locations.'
              : `Directions request failed: ${status}`
          );
        }
      }
    );
  }, [origin, destination, mapsLoaded]);

  // Submit on Enter key in origin input
  const handleOriginKeyDown = (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleGetRoute();
    }
  };

  return (
    <div className="directions-overlay" onClick={handleBackdropClick} role="dialog" aria-modal="true" aria-label="Get Directions">
      <div className="directions-modal" ref={modalRef}>
        {/* Header */}
        <div className="directions-modal__header">
          <div className="directions-modal__header-info">
            <h2 className="directions-modal__title">
              <i className="bi bi-sign-turn-right-fill"></i>
              Get Directions
            </h2>
            <p className="directions-modal__subtitle">to {doctorName}</p>
          </div>
          <button className="directions-modal__close" onClick={onClose} aria-label="Close directions modal">
            <i className="bi bi-x-lg"></i>
          </button>
        </div>

        {/* API Key Warning */}
        {apiKeyMissing && (
          <div className="directions-modal__api-warning">
            <i className="bi bi-exclamation-triangle-fill"></i>
            <div>
              <strong>Google Maps API Key Required</strong>
              <p>Set <code>REACT_APP_GOOGLE_MAPS_API_KEY</code> in your environment to enable the map and route display. You can still use the form inputs below.</p>
            </div>
          </div>
        )}

        {/* Inputs */}
        <div className="directions-modal__inputs">
          {/* Origin */}
          <div className="directions-modal__field">
            <label className="directions-modal__label" htmlFor="directions-origin">
              <span className="directions-modal__dot directions-modal__dot--origin"></span>
              Start Point
            </label>
            <div className="directions-modal__input-wrapper">
              <input
                id="directions-origin"
                ref={originInputRef}
                type="text"
                className="directions-modal__input"
                placeholder="Enter your address or location..."
                value={origin}
                onChange={(e) => setOrigin(e.target.value)}
                onFocus={() => setShowLocationDropdown(true)}
                onBlur={() => setTimeout(() => setShowLocationDropdown(false), 200)}
                onKeyDown={handleOriginKeyDown}
                autoComplete="off"
              />
              {isGeolocating && (
                <span className="directions-modal__input-spinner">
                  <span className="spinner-border spinner-border-sm" role="status"></span>
                </span>
              )}
            </div>
            {/* Current Location Dropdown */}
            {showLocationDropdown && !isGeolocating && (
              <div className="directions-modal__location-dropdown">
                <button
                  className="directions-modal__location-option"
                  onMouseDown={(e) => {
                    e.preventDefault();
                    handleUseCurrentLocation();
                  }}
                >
                  <i className="bi bi-crosshair"></i>
                  <span>Use Your Current Location</span>
                </button>
              </div>
            )}
          </div>

          {/* Destination */}
          <div className="directions-modal__field">
            <label className="directions-modal__label" htmlFor="directions-destination">
              <span className="directions-modal__dot directions-modal__dot--destination"></span>
              Destination
            </label>
            <input
              id="directions-destination"
              type="text"
              className="directions-modal__input directions-modal__input--readonly"
              value={destination}
              readOnly
              tabIndex={-1}
            />
          </div>

          {/* Route Button */}
          <button
            className="directions-modal__route-btn"
            onClick={handleGetRoute}
            disabled={isLoadingRoute || !origin.trim() || apiKeyMissing}
          >
            {isLoadingRoute ? (
              <>
                <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                <span>Calculating Route...</span>
              </>
            ) : (
              <>
                <i className="bi bi-map"></i>
                <span>Get Route</span>
              </>
            )}
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="directions-modal__error">
            <i className="bi bi-exclamation-circle-fill"></i>
            <span>{error}</span>
          </div>
        )}

        {/* Route Info */}
        {routeInfo && (
          <div className="directions-modal__route-info">
            <div className="directions-modal__route-chip">
              <i className="bi bi-speedometer2"></i>
              <span>{routeInfo.distance}</span>
            </div>
            <div className="directions-modal__route-chip">
              <i className="bi bi-clock-history"></i>
              <span>{routeInfo.duration}</span>
            </div>
          </div>
        )}

        {/* Map */}
        <div className="directions-modal__map-container">
          {canShowMap ? (
            <MapPanel
              origin={origin}
              destination={destination}
              directions={directions}
              onDirectionsResult={handleMapCallback}
            />
          ) : (
            <div className="directions-modal__map-placeholder">
              <i className="bi bi-map"></i>
              <p>
                {apiKeyMissing
                  ? 'Map will appear here once the API key is configured'
                  : 'Google Maps package not available'}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
