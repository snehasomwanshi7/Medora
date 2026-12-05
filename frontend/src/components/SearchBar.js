import React, { useState, useEffect, useRef } from "react";
import { getSuggestions } from "../api/doctorApi";
import "./SearchBar.css";

const getCategoryIcon = (category) => {
  switch (category) {
    case "Specialization":
      return "bi-clipboard2-pulse";
    case "Doctor":
      return "bi-person-badge";
    case "Hospital / Clinic":
      return "bi-hospital";
    case "Specialist":
    default:
      return "bi-search";
  }
};

export default function SearchBar({
  onSearch,
  onOpenMap,
  onLocationResolved,
  isLoading,
  searchQueryValue = "",
  locationValue = "",
}) {
  const [query, setQuery] = useState(searchQueryValue || "");
  const [location, setLocation] = useState(locationValue || "");
  const [suggestions, setSuggestions] = useState([]);
  const [isOpen, setIsOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(-1);
  const [isFetchingSuggestions, setIsFetchingSuggestions] = useState(false);
  const [isGeoLoading, setIsGeoLoading] = useState(false);
  const [geoError, setGeoError] = useState("");

  const wrapperRef = useRef(null);
  const debounceRef = useRef(null);

  // Sync external filter resets
  useEffect(() => {
    if (searchQueryValue !== undefined) {
      setQuery(searchQueryValue);
    }
  }, [searchQueryValue]);

  useEffect(() => {
    if (locationValue !== undefined) {
      setLocation(locationValue);
    }
  }, [locationValue]);

  useEffect(() => {
    if (!query.trim() || query.length < 1) {
      setSuggestions([]);
      setIsOpen(false);
      return;
    }
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      setIsFetchingSuggestions(true);
      try {
        const results = await getSuggestions(query);
        setSuggestions(results);
        setIsOpen(results.length > 0);
        setActiveIndex(-1);
      } catch {
        setSuggestions([]);
        setIsOpen(false);
      } finally {
        setIsFetchingSuggestions(false);
      }
    }, 180);
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [query]);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleGeolocate = () => {
    if (!navigator.geolocation) {
      setGeoError("Geolocation is not supported by your browser.");
      return;
    }
    setGeoError("");
    setIsGeoLoading(true);
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const { latitude, longitude } = position.coords;
        try {
          const res = await fetch(
            `https://nominatim.openstreetmap.org/reverse?lat=${latitude}&lon=${longitude}&format=json`,
            { headers: { "Accept-Language": "en" } }
          );
          if (!res.ok) throw new Error("Geocoding failed");
          const data = await res.json();
          const addr = data.address || {};
          const label =
            addr.suburb ||
            addr.neighbourhood ||
            addr.village ||
            addr.town ||
            addr.city ||
            addr.county ||
            addr.state ||
            data.display_name?.split(",")[0] ||
            "";
          const resolvedLocation = label.trim();
          setLocation(resolvedLocation);
          setGeoError("");
          if (onLocationResolved) {
            onLocationResolved({ lat: latitude, lng: longitude }, resolvedLocation);
          }
          onSearch(query, resolvedLocation);
        } catch {
          setGeoError("Could not determine your location. Please try again.");
        } finally {
          setIsGeoLoading(false);
        }
      },
      (err) => {
        setIsGeoLoading(false);
        setGeoError(
          err.code === 1
            ? "Location access denied. Please allow location access in your browser."
            : "Unable to retrieve your location. Please enter it manually."
        );
      },
      { timeout: 10000, maximumAge: 60000 }
    );
  };

  const handleSelectSuggestion = (text) => {
    setQuery(text);
    setIsOpen(false);
    setSuggestions([]);
    onSearch(text, location);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (activeIndex >= 0 && activeIndex < suggestions.length) {
      handleSelectSuggestion(suggestions[activeIndex].text);
    } else {
      setIsOpen(false);
      onSearch(query, location);
    }
  };

  const handleKeyDown = (e) => {
    if (!isOpen || !suggestions.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((p) => (p < suggestions.length - 1 ? p + 1 : 0));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((p) => (p > 0 ? p - 1 : suggestions.length - 1));
    } else if (e.key === "Escape") {
      setIsOpen(false);
    }
  };

  return (
    <section className="search-hero" id="search-hero">
      <h1 className="search-hero__title">
        Book verified doctors across Luxembourg &amp; Europe
      </h1>
      <p className="search-hero__subtitle">
        Instant real-time scheduling with verified clinics and medical specialists near you
      </p>

      <div className="search-bar-container" ref={wrapperRef}>
        <form className="search-bar" onSubmit={handleSubmit} role="search" id="search-form">
          <div className={`search-bar__wrapper ${isOpen ? "search-bar__wrapper--open" : ""}`}>
            {/* Segment 1: Who */}
            <div className="search-bar__segment search-bar__segment--who">
              <input
                id="search-input"
                type="text"
                className="search-bar__input"
                placeholder="Specialty, condition, or doctor"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onFocus={() => {
                  if (suggestions.length > 0) setIsOpen(true);
                }}
                onKeyDown={handleKeyDown}
                aria-label="Specialty, condition, or doctor"
                aria-autocomplete="list"
                aria-controls="autocomplete-list"
                autoComplete="off"
              />
              {isFetchingSuggestions && (
                <span
                  className="search-bar__suggest-spinner spinner-border spinner-border-sm text-secondary"
                  role="status"
                ></span>
              )}
              {query && (
                <button
                  type="button"
                  className="search-bar__clear"
                  onClick={() => {
                    setQuery("");
                    setSuggestions([]);
                    setIsOpen(false);
                    onSearch("", location);
                  }}
                  aria-label="Clear search"
                >
                  <i className="bi bi-x-lg"></i>
                </button>
              )}
            </div>

            {/* Segment 2: Where (City/Postal Code + Map Pin + GPS Icon) */}
            <div className="search-bar__location-wrapper" id="single-location-field">
              <input
                id="location-input"
                type="text"
                className="search-bar__location-input"
                placeholder="City or postal code"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                aria-label="City or postal code"
              />
              <div className="search-bar__location-actions">
                <button
                  type="button"
                  id="open-map-btn"
                  className="search-bar__map-btn"
                  onClick={() => onOpenMap && onOpenMap(location)}
                  title="Explore clinics on map"
                  aria-label="Open interactive clinic map"
                >
                  <i className="bi bi-map"></i>
                </button>
                <button
                  type="button"
                  id="geolocate-btn"
                  className={`search-bar__geo-btn${isGeoLoading ? " search-bar__geo-btn--loading" : ""}`}
                  onClick={handleGeolocate}
                  disabled={isGeoLoading}
                  title="Use my current location"
                  aria-label="Detect my location"
                >
                  {isGeoLoading ? (
                    <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                  ) : (
                    <i className="bi bi-crosshair2"></i>
                  )}
                </button>
              </div>
            </div>

            {/* Segment 3: Search CTA */}
            <button id="find-doctor-btn" type="submit" className="search-bar__btn" disabled={isLoading}>
              {isLoading ? (
                <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
              ) : (
                <span>Find Doctor</span>
              )}
            </button>
          </div>
        </form>

        {geoError && (
          <div className="search-bar__geo-error" role="alert">
            <i className="bi bi-exclamation-triangle-fill"></i>
            <span>{geoError}</span>
          </div>
        )}

        {isOpen && suggestions.length > 0 && (
          <ul className="search-suggestions" id="autocomplete-list" role="listbox">
            {suggestions.map((item, index) => (
              <li
                key={`${item.category}-${item.text}-${index}`}
                role="option"
                aria-selected={activeIndex === index}
                className={`search-suggestions__item${activeIndex === index ? " search-suggestions__item--active" : ""}`}
                onMouseDown={(e) => {
                  e.preventDefault();
                  handleSelectSuggestion(item.text);
                }}
                onMouseEnter={() => setActiveIndex(index)}
              >
                <div className="search-suggestions__icon-wrapper">
                  <i className={`bi ${getCategoryIcon(item.category)} search-suggestions__icon`}></i>
                </div>
                <div className="search-suggestions__content">
                  <span className="search-suggestions__text">{item.text}</span>
                  {item.subtext && <span className="search-suggestions__subtext">{item.subtext}</span>}
                </div>
                <span
                  className={`search-suggestions__badge search-suggestions__badge--${item.category
                    .toLowerCase()
                    .replace(/[^a-z]/g, "")}`}
                >
                  {item.category}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
