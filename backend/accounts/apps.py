from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.AutoField"
    name = "accounts"

    def ready(self):
        # Register drf-spectacular OpenAPI JWT Bearer security extension
        import core.schema  # noqa: F401
