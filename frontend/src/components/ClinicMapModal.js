import React, { useState, useEffect, useMemo, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { searchDoctors } from '../api/doctorApi';
import './ClinicMapModal.css';

// Coordinates aligned with backend CLINIC_COORDINATES & DOCTOR_DEFAULT_COORDINATES + Luxembourg
const POSTCODE_COORDS = {
  '10117': { lat: 52.5253, lng: 13.3789 },
  '13353': { lat: 52.5422, lng: 13.3468 },
  '12351': { lat: 52.4418, lng: 13.4475 },
  '81377': { lat: 48.1118, lng: 11.4705 },
  '81547': { lat: 48.0945, lng: 11.5645 },
  '20099': { lat: 53.5574, lng: 10.0195 },
  '20246': { lat: 53.5916, lng: 9.9754 },
  '50937': { lat: 50.9254, lng: 6.9179 },
  '50968': { lat: 50.8995, lng: 6.9818 },
  '70199': { lat: 48.7607, lng: 9.1624 },
  '70376': { lat: 48.8143, lng: 9.1916 },
  '60590': { lat: 50.0935, lng: 8.6657 },
  '60318': { lat: 50.1287, lng: 8.6872 },
  '01307': { lat: 51.0543, lng: 13.7779 },
  '30625': { lat: 52.3831, lng: 9.8037 },
};

const CITY_KEYWORDS = [
  { key: 'luxembourg', lat: 49.6116, lng: 6.1319 },
  { key: 'berlin', lat: 52.5253, lng: 13.3789 },
  { key: 'münchen', lat: 48.1118, lng: 11.4705 },
  { key: 'munich', lat: 48.1118, lng: 11.4705 },
  { key: 'hamburg', lat: 53.5574, lng: 10.0195 },
  { key: 'cologne', lat: 50.9254, lng: 6.9179 },
  { key: 'köln', lat: 50.9254, lng: 6.9179 },
  { key: 'stuttgart', lat: 48.7607, lng: 9.1624 },
  { key: 'frankfurt', lat: 50.0935, lng: 8.6657 },
  { key: 'dresden', lat: 51.0543, lng: 13.7779 },
  { key: 'hannover', lat: 52.3831, lng: 9.8037 },
];

const DEFAULT_EU_CENTER = { lat: 50.85, lng: 9.95 }; // Central Europe covering Luxembourg & Germany

function resolveDoctorCoords(doc) {
  if (typeof doc.latitude === 'number' && typeof doc.longitude === 'number') {
    return { lat: doc.latitude, lng: doc.longitude };
  }
  const pc = String(doc.area_pincode || '').trim();
  if (POSTCODE_COORDS[pc]) {
    // Deterministic tiny offset for clinics sharing identical postal codes
    const jitter = ((doc.id % 5) - 2) * 0.004;
    return { lat: POSTCODE_COORDS[pc].lat + jitter, lng: POSTCODE_COORDS[pc].lng - jitter };
  }
  const addr = String(doc.hospital_address || '').toLowerCase();
  const matched = CITY_KEYWORDS.find((c) => addr.includes(c.key));
  if (matched) {
    const jitter = ((doc.id % 5) - 2) * 0.005;
    return { lat: matched.lat + jitter, lng: matched.lng + jitter };
  }
  return DEFAULT_EU_CENTER;
}

function haversineKm(lat1, lon1, lat2, lon2) {
  const toRad = (deg) => (deg * Math.PI) / 180;
  const R = 6371;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

// Web Mercator projection helpers for live OSM tiles
const TILE_SIZE = 256;
function latLngToWorldPx(lat, lng, zoom) {
  const scale = TILE_SIZE * Math.pow(2, zoom);
  const clampedLat = Math.max(-85, Math.min(85, lat));
  const sinLat = Math.sin((clampedLat * Math.PI) / 180);
  const x = ((lng + 180) / 360) * scale;
  const y = (0.5 - Math.log((1 + sinLat) / (1 - sinLat)) / (4 * Math.PI)) * scale;
  return { x, y };
}

function worldPxToLatLng(px, py, zoom) {
  const scale = TILE_SIZE * Math.pow(2, zoom);
  const lng = (px / scale) * 360 - 180;
  const n = Math.PI - (2 * Math.PI * py) / scale;
  const lat = (180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)));
  return { lat, lng };
}

/**
 * Full-screen interactive Map Overlay showing nearby clinics, distance badges,
 * fees, and direct "View Profile" navigation.
 */
export default function ClinicMapModal({
  isOpen,
  onClose,
  doctors = [],
  userCoords = null,
  locationLabel = '',
}) {
  const navigate = useNavigate();
  const canvasRef = useRef(null);

  const [mapDoctors, setMapDoctors] = useState(doctors);
  const [isLoadingDocs, setIsLoadingDocs] = useState(false);
  const [activeCoords, setActiveCoords] = useState(userCoords);
  const [resolvedCity, setResolvedCity] = useState(locationLabel || 'Luxembourg & Europe');
  const [selectedDocId, setSelectedDocId] = useState(null);
  const [zoom, setZoom] = useState(userCoords ? 11 : 6);
  const [center, setCenter] = useState(userCoords || DEFAULT_EU_CENTER);
  const [viewportSize, setViewportSize] = useState({ width: 960, height: 600 });
  const [dragState, setDragState] = useState(null);

  // Sync doctors when modal opens; fetch initial list if user opened Map before searching
  useEffect(() => {
    if (!isOpen) return;
    if (doctors && doctors.length > 0) {
      setMapDoctors(doctors);
      return;
    }
    let cancelled = false;
    setIsLoadingDocs(true);
    searchDoctors({ page: 1 })
      .then((res) => {
        if (!cancelled) setMapDoctors(res.doctors || []);
      })
      .catch(() => {
        if (!cancelled) setMapDoctors([]);
      })
      .finally(() => {
        if (!cancelled) setIsLoadingDocs(false);
      });
    return () => { cancelled = true; };
  }, [isOpen, doctors]);

  // Center on user coordinates via browser geolocation + reverse geocoding when opened
  useEffect(() => {
    if (!isOpen) return;
    if (userCoords) {
      setActiveCoords(userCoords);
      setCenter(userCoords);
      setZoom(11);
      if (locationLabel) setResolvedCity(locationLabel);
      return;
    }

    if (locationLabel && locationLabel.trim()) {
      const lower = locationLabel.trim().toLowerCase();
      const hit = CITY_KEYWORDS.find((c) => lower.includes(c.key));
      if (hit) {
        setCenter({ lat: hit.lat, lng: hit.lng });
        setZoom(11);
        setResolvedCity(locationLabel);
        return;
      }
    }

    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const coords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
          setActiveCoords(coords);
          setCenter(coords);
          setZoom(11);
          try {
            const resp = await fetch(
              `https://nominatim.openstreetmap.org/reverse?lat=${coords.lat}&lon=${coords.lng}&format=json`,
              { headers: { 'Accept-Language': 'en' } }
            );
            if (resp.ok) {
              const data = await resp.json();
              const addr = data.address || {};
              const lbl = addr.city || addr.town || addr.village || addr.suburb || data.display_name?.split(',')[0];
              if (lbl) setResolvedCity(lbl);
            }
          } catch {
            // Keep coordinates without failing modal
          }
        },
        () => {
          setCenter(DEFAULT_EU_CENTER);
          setZoom(6);
        },
        { timeout: 6000, maximumAge: 60000 }
      );
    }
  }, [isOpen, userCoords, locationLabel]);

  // Measure map viewport & Escape listener
  useEffect(() => {
    if (!isOpen) return;
    const updateSize = () => {
      if (canvasRef.current) {
        const rect = canvasRef.current.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          setViewportSize({ width: rect.width, height: rect.height });
        }
      }
    };
    updateSize();
    window.addEventListener('resize', updateSize);
    const onEsc = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onEsc);
    return () => {
      window.removeEventListener('resize', updateSize);
      document.removeEventListener('keydown', onEsc);
    };
  }, [isOpen, onClose]);

  const enrichedDoctors = useMemo(() => {
    const refPoint = activeCoords || center;
    return (mapDoctors || []).map((doc) => {
      const coords = resolveDoctorCoords(doc);
      const distanceKm = haversineKm(refPoint.lat, refPoint.lng, coords.lat, coords.lng);
      return { ...doc, coords, distanceKm };
    });
  }, [mapDoctors, activeCoords, center]);

  const selectedDoc = useMemo(
    () => enrichedDoctors.find((d) => d.id === selectedDocId) || null,
    [enrichedDoctors, selectedDocId]
  );

  // Compute visible OSM tiles
  const centerWorld = latLngToWorldPx(center.lat, center.lng, zoom);
  const topLeftWorld = {
    x: centerWorld.x - viewportSize.width / 2,
    y: centerWorld.y - viewportSize.height / 2,
  };
  const maxTileIdx = Math.pow(2, zoom) - 1;
  const startTileX = Math.floor(topLeftWorld.x / TILE_SIZE);
  const endTileX = Math.floor((topLeftWorld.x + viewportSize.width) / TILE_SIZE);
  const startTileY = Math.max(0, Math.floor(topLeftWorld.y / TILE_SIZE));
  const endTileY = Math.min(maxTileIdx, Math.floor((topLeftWorld.y + viewportSize.height) / TILE_SIZE));

  const tiles = [];
  const totalTiles = Math.pow(2, zoom);
  for (let tx = startTileX; tx <= endTileX; tx++) {
    const wrappedX = ((tx % totalTiles) + totalTiles) % totalTiles;
    for (let ty = startTileY; ty <= endTileY; ty++) {
      tiles.push({
        key: `${zoom}-${tx}-${ty}`,
        url: `https://tile.openstreetmap.org/${zoom}/${wrappedX}/${ty}.png`,
        left: tx * TILE_SIZE - topLeftWorld.x,
        top: ty * TILE_SIZE - topLeftWorld.y,
      });
    }
  }

  const handlePointerDown = (e) => {
    if (e.target.closest('.clinic-map-pin') || e.target.closest('.clinic-map-controls')) return;
    setDragState({ startX: e.clientX, startY: e.clientY, startCenterWorld: centerWorld });
  };

  const handlePointerMove = (e) => {
    if (!dragState) return;
    const dx = e.clientX - dragState.startX;
    const dy = e.clientY - dragState.startY;
    const nextWorldX = dragState.startCenterWorld.x - dx;
    const nextWorldY = dragState.startCenterWorld.y - dy;
    setCenter(worldPxToLatLng(nextWorldX, nextWorldY, zoom));
  };

  const handlePointerUp = () => setDragState(null);

  if (!isOpen) return null;

  return (
    <div
      className="clinic-map-modal-backdrop"
      id="clinic-map-modal"
      role="dialog"
      aria-modal="true"
      aria-label="Interactive clinic map"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="clinic-map-modal">
        {/* Top Modal Header */}
        <header className="clinic-map-modal__header">
          <div className="clinic-map-modal__title-wrap">
            <span className="clinic-map-modal__icon">
              <i className="bi bi-geo-alt-fill" aria-hidden="true"></i>
            </span>
            <div>
              <h2 className="clinic-map-modal__title">Nearby Clinics &amp; Verified Doctors</h2>
              <p className="clinic-map-modal__subtitle">
                Centered near <strong>{resolvedCity}</strong> • {enrichedDoctors.length} clinic{enrichedDoctors.length !== 1 ? 's' : ''} shown
              </p>
            </div>
          </div>

          <button
            type="button"
            id="close-map-modal-btn"
            className="clinic-map-modal__close"
            onClick={onClose}
            aria-label="Close Map"
          >
            <i className="bi bi-x-lg" aria-hidden="true"></i>
            <span>Close Map</span>
          </button>
        </header>

        {/* Map Canvas + Floating Summary Card */}
        <div className="clinic-map-modal__body">
          <div
            ref={canvasRef}
            className={`clinic-map-canvas ${dragState ? 'clinic-map-canvas--dragging' : ''}`}
            onMouseDown={handlePointerDown}
            onMouseMove={handlePointerMove}
            onMouseUp={handlePointerUp}
            onMouseLeave={handlePointerUp}
          >
            {/* OpenStreetMap Tile Layer */}
            <div className="clinic-map-tiles" aria-hidden="true">
              {tiles.map((t) => (
                <img
                  key={t.key}
                  src={t.url}
                  alt=""
                  className="clinic-map-tile"
                  style={{ left: `${t.left}px`, top: `${t.top}px` }}
                  draggable={false}
                />
              ))}
            </div>

            {/* User Current Location Blue Pulse Marker */}
            {activeCoords && (() => {
              const pt = latLngToWorldPx(activeCoords.lat, activeCoords.lng, zoom);
              const left = pt.x - topLeftWorld.x;
              const top = pt.y - topLeftWorld.y;
              return (
                <div
                  className="clinic-map-user-marker"
                  style={{ left: `${left}px`, top: `${top}px` }}
                  title="Your current location"
                >
                  <span className="clinic-map-user-marker__pulse"></span>
                  <span className="clinic-map-user-marker__dot"></span>
                </div>
              );
            })()}

            {/* Doctor / Clinic Interactive Pins */}
            {enrichedDoctors.map((doc) => {
              const pt = latLngToWorldPx(doc.coords.lat, doc.coords.lng, zoom);
              const left = pt.x - topLeftWorld.x;
              const top = pt.y - topLeftWorld.y;
              const isSelected = selectedDocId === doc.id;
              return (
                <button
                  key={doc.id}
                  type="button"
                  id={`map-pin-${doc.id}`}
                  className={`clinic-map-pin ${isSelected ? 'clinic-map-pin--active' : ''}`}
                  style={{ left: `${left}px`, top: `${top}px` }}
                  onClick={() => setSelectedDocId(doc.id)}
                  aria-label={`Dr. ${doc.firstname} ${doc.lastname} - €${Number(doc.fees_euro || 0).toFixed(0)}`}
                >
                  <span className="clinic-map-pin__fee">€{Number(doc.fees_euro || 0).toFixed(0)}</span>
                  <span className="clinic-map-pin__dist">{doc.distanceKm.toFixed(1)} km</span>
                </button>
              );
            })}

            {/* Zoom & Recenter Controls */}
            <div className="clinic-map-controls">
              <button
                type="button"
                className="clinic-map-ctrl-btn"
                onClick={() => setZoom((z) => Math.min(16, z + 1))}
                aria-label="Zoom in"
                title="Zoom in"
              >
                <i className="bi bi-plus-lg"></i>
              </button>
              <button
                type="button"
                className="clinic-map-ctrl-btn"
                onClick={() => setZoom((z) => Math.max(4, z - 1))}
                aria-label="Zoom out"
                title="Zoom out"
              >
                <i className="bi bi-dash-lg"></i>
              </button>
              <button
                type="button"
                className="clinic-map-ctrl-btn"
                onClick={() => {
                  if (activeCoords) {
                    setCenter(activeCoords);
                    setZoom(11);
                  } else {
                    setCenter(DEFAULT_EU_CENTER);
                    setZoom(6);
                  }
                }}
                aria-label="Recenter map"
                title="Recenter map"
              >
                <i className="bi bi-crosshair2"></i>
              </button>
            </div>

            {isLoadingDocs && (
              <div className="clinic-map-loading">
                <span className="spinner-border spinner-border-sm text-primary"></span>
                <span>Loading nearby clinics...</span>
              </div>
            )}

            {/* Selected Pin Summary Card */}
            {selectedDoc && (
              <div className="clinic-map-summary-card" id="clinic-map-summary-card">
                <button
                  type="button"
                  className="clinic-map-summary-card__close"
                  onClick={() => setSelectedDocId(null)}
                  aria-label="Dismiss summary card"
                >
                  <i className="bi bi-x"></i>
                </button>
                <div className="clinic-map-summary-card__top">
                  <div>
                    <span className="clinic-map-summary-card__spec">{selectedDoc.specialization}</span>
                    <h3 className="clinic-map-summary-card__name">
                      Dr. {selectedDoc.firstname} {selectedDoc.lastname}
                    </h3>
                  </div>
                  <span className="clinic-map-summary-card__fee">
                    €{Number(selectedDoc.fees_euro || 0).toFixed(0)}
                  </span>
                </div>
                <p className="clinic-map-summary-card__addr">
                  <i className="bi bi-hospital" aria-hidden="true"></i>
                  <span>{selectedDoc.hospital_address}</span>
                </p>
                <div className="clinic-map-summary-card__footer">
                  <div className="clinic-map-summary-card__badges">
                    <span className="clinic-map-badge clinic-map-badge--dist">
                      <i className="bi bi-sign-turn-right"></i> {selectedDoc.distanceKm.toFixed(1)} km away
                    </span>
                    <span className="clinic-map-badge clinic-map-badge--rating">
                      <i className="bi bi-star-fill"></i>{' '}
                      {selectedDoc.rating_avg ? Number(selectedDoc.rating_avg).toFixed(1) : '4.9'}
                    </span>
                  </div>
                  <button
                    type="button"
                    id="map-view-profile-btn"
                    className="clinic-map-summary-card__cta"
                    onClick={() => {
                      onClose();
                      navigate(`/book-appointment/${selectedDoc.id}`);
                    }}
                  >
                    <span>View Profile</span>
                    <i className="bi bi-arrow-right"></i>
                  </button>
                </div>
              </div>
            )}

            <div className="clinic-map-attribution">
              © OpenStreetMap contributors
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
