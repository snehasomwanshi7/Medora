"""
drf-spectacular OpenAPI extensions and postprocessing hooks:
1. Maps PyJWTAuthentication (and subclasses) to a single `BearerAuth` security scheme.
2. Strips trailing slashes on OpenAPI path keys to match FastAPI route documentation.
"""

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class PyJWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "accounts.authentication.PyJWTAuthentication"
    name = "BearerAuth"
    match_subclasses = True

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": (
                "Paste a valid JWT access token obtained from `/api/auth/login`. "
                "Format: paste the raw token string."
            ),
        }


def strip_trailing_slashes_hook(result, generator, request, public):
    """Ensure OpenAPI paths omit trailing slashes for exact FastAPI parity."""
    paths = result.get("paths", {})
    normalized = {}
    for path_key, path_item in paths.items():
        clean_key = path_key.rstrip("/") if path_key != "/" else path_key
        if clean_key in normalized:
            normalized[clean_key].update(path_item)
        else:
            normalized[clean_key] = path_item
    result["paths"] = normalized
    return result
