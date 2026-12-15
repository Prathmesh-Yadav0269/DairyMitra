"""Centralized permission definitions and five-role permission mappings."""

from enum import Enum

from src.security.roles import Role


class Permission(str, Enum):
    """Concrete Phase 1 through Phase 4 permissions in `<module>:<action>` format."""

    # Authentication / self-context
    AUTH_SELF_READ = "auth:self_read"

    # System diagnostics
    SYSTEM_HEALTH_READ = "system:health_read"

    # Phase 1 user management
    USERS_READ = "users:read"
    USERS_CREATE = "users:create"
    USERS_UPDATE = "users:update"
    USERS_STATUS_UPDATE = "users:status_update"
    USERS_ROLE_ASSIGN = "users:role_assign"

    # Centralized audit trail
    AUDIT_READ = "audit:read"

    # Phase 2: Farmer management
    FARMERS_READ = "farmers:read"
    FARMERS_CREATE = "farmers:create"
    FARMERS_UPDATE = "farmers:update"
    FARMERS_STATUS_UPDATE = "farmers:status_update"

    # Phase 2: Milk collection & configurable rate rules
    MILK_COLLECTION_READ = "milk_collection:read"
    MILK_COLLECTION_CREATE = "milk_collection:create"
    MILK_COLLECTION_CORRECT = "milk_collection:correct"
    MILK_RATES_READ = "milk_rates:read"
    MILK_RATES_MANAGE = "milk_rates:manage"

    # Phase 2: Milk sales
    MILK_SALES_READ = "milk_sales:read"
    MILK_SALES_CREATE = "milk_sales:create"
    MILK_SALES_CORRECT = "milk_sales:correct"

    # Phase 2 & 3: Operational & financial reports
    REPORTS_READ = "reports:read"

    # Phase 3: Inventory & Stock
    INVENTORY_READ = "inventory:read"
    INVENTORY_CREATE = "inventory:create"
    INVENTORY_UPDATE = "inventory:update"
    INVENTORY_ADJUST = "inventory:adjust"

    # Phase 3: Suppliers & Feed Purchases
    SUPPLIERS_READ = "suppliers:read"
    SUPPLIERS_MANAGE = "suppliers:manage"
    FEED_PURCHASES_READ = "feed_purchases:read"
    FEED_PURCHASES_CREATE = "feed_purchases:create"

    # Phase 3: Feed Sales
    FEED_SALES_READ = "feed_sales:read"
    FEED_SALES_CREATE = "feed_sales:create"
    FEED_SALES_CORRECT = "feed_sales:correct"

    # Phase 3: Farmer Payments
    FARMER_PAYMENTS_READ = "farmer_payments:read"
    FARMER_PAYMENTS_CREATE = "farmer_payments:create"
    FARMER_PAYMENTS_CORRECT = "farmer_payments:correct"

    # Phase 3: Financial Management
    FINANCE_READ = "finance:read"
    FINANCE_CREATE = "finance:create"
    FINANCE_CORRECT = "finance:correct"

    # Phase 4: Data Intelligence, Analytics, Forecasting, Models, Simulations & AI Decision Support
    ANALYTICS_READ = "analytics:read"
    FORECASTS_READ = "forecasts:read"
    FORECASTS_RUN = "forecasts:run"
    MODELS_READ = "models:read"
    MODELS_MANAGE = "models:manage"
    SIMULATIONS_RUN = "simulations:run"
    AI_RECOMMENDATIONS_READ = "ai:recommendations_read"


# Provisional module registry documenting approved Phase 5 capabilities.
PROVISIONAL_FUTURE_MODULES: dict[str, dict[str, object]] = {
    "ai_assistant": {
        "phase": 5,
        "provisional": True,
        "planned_actions": ("query", "multilingual_voice_text", "automate_with_approval"),
    },
}


# Explicit Phase 1-4 default-deny role-to-permission matrix.
ROLE_PERMISSIONS: dict[Role, frozenset[str]] = {
    Role.ADMIN: frozenset(p.value for p in Permission),
    Role.MANAGER: frozenset(
        {
            Permission.AUTH_SELF_READ.value,
            Permission.SYSTEM_HEALTH_READ.value,
            Permission.USERS_READ.value,
            Permission.FARMERS_READ.value,
            Permission.FARMERS_CREATE.value,
            Permission.FARMERS_UPDATE.value,
            Permission.FARMERS_STATUS_UPDATE.value,
            Permission.MILK_COLLECTION_READ.value,
            Permission.MILK_COLLECTION_CREATE.value,
            Permission.MILK_COLLECTION_CORRECT.value,
            Permission.MILK_RATES_READ.value,
            Permission.MILK_RATES_MANAGE.value,
            Permission.MILK_SALES_READ.value,
            Permission.MILK_SALES_CREATE.value,
            Permission.MILK_SALES_CORRECT.value,
            Permission.REPORTS_READ.value,
            Permission.INVENTORY_READ.value,
            Permission.INVENTORY_CREATE.value,
            Permission.INVENTORY_UPDATE.value,
            Permission.INVENTORY_ADJUST.value,
            Permission.SUPPLIERS_READ.value,
            Permission.SUPPLIERS_MANAGE.value,
            Permission.FEED_PURCHASES_READ.value,
            Permission.FEED_PURCHASES_CREATE.value,
            Permission.FEED_SALES_READ.value,
            Permission.FEED_SALES_CREATE.value,
            Permission.FEED_SALES_CORRECT.value,
            Permission.FARMER_PAYMENTS_READ.value,
            Permission.FARMER_PAYMENTS_CREATE.value,
            Permission.FARMER_PAYMENTS_CORRECT.value,
            Permission.FINANCE_READ.value,
            Permission.FINANCE_CREATE.value,
            Permission.FINANCE_CORRECT.value,
            Permission.ANALYTICS_READ.value,
            Permission.FORECASTS_READ.value,
            Permission.FORECASTS_RUN.value,
            Permission.MODELS_READ.value,
            Permission.MODELS_MANAGE.value,
            Permission.SIMULATIONS_RUN.value,
            Permission.AI_RECOMMENDATIONS_READ.value,
        }
    ),
    Role.ACCOUNTANT: frozenset(
        {
            Permission.AUTH_SELF_READ.value,
            Permission.SYSTEM_HEALTH_READ.value,
            Permission.FARMERS_READ.value,
            Permission.MILK_COLLECTION_READ.value,
            Permission.MILK_RATES_READ.value,
            Permission.MILK_SALES_READ.value,
            Permission.MILK_SALES_CREATE.value,
            Permission.REPORTS_READ.value,
            Permission.INVENTORY_READ.value,
            Permission.SUPPLIERS_READ.value,
            Permission.FEED_PURCHASES_READ.value,
            Permission.FEED_SALES_READ.value,
            Permission.FEED_SALES_CREATE.value,
            Permission.FARMER_PAYMENTS_READ.value,
            Permission.FARMER_PAYMENTS_CREATE.value,
            Permission.FARMER_PAYMENTS_CORRECT.value,
            Permission.FINANCE_READ.value,
            Permission.FINANCE_CREATE.value,
            Permission.FINANCE_CORRECT.value,
            Permission.ANALYTICS_READ.value,
            Permission.FORECASTS_READ.value,
            Permission.MODELS_READ.value,
            Permission.SIMULATIONS_RUN.value,
            Permission.AI_RECOMMENDATIONS_READ.value,
        }
    ),
    Role.OPERATOR_STAFF: frozenset(
        {
            Permission.AUTH_SELF_READ.value,
            Permission.SYSTEM_HEALTH_READ.value,
            Permission.FARMERS_READ.value,
            Permission.FARMERS_CREATE.value,
            Permission.FARMERS_UPDATE.value,
            Permission.MILK_COLLECTION_READ.value,
            Permission.MILK_COLLECTION_CREATE.value,
            Permission.MILK_RATES_READ.value,
            Permission.MILK_SALES_READ.value,
            Permission.MILK_SALES_CREATE.value,
            Permission.REPORTS_READ.value,
            Permission.INVENTORY_READ.value,
            Permission.INVENTORY_CREATE.value,
            Permission.INVENTORY_UPDATE.value,
            Permission.SUPPLIERS_READ.value,
            Permission.SUPPLIERS_MANAGE.value,
            Permission.FEED_PURCHASES_READ.value,
            Permission.FEED_PURCHASES_CREATE.value,
            Permission.FEED_SALES_READ.value,
            Permission.FEED_SALES_CREATE.value,
            Permission.FARMER_PAYMENTS_READ.value,
            Permission.ANALYTICS_READ.value,
            Permission.FORECASTS_READ.value,
            Permission.AI_RECOMMENDATIONS_READ.value,
        }
    ),
    Role.VIEWER: frozenset(
        {
            Permission.AUTH_SELF_READ.value,
            Permission.SYSTEM_HEALTH_READ.value,
            Permission.FARMERS_READ.value,
            Permission.MILK_COLLECTION_READ.value,
            Permission.MILK_RATES_READ.value,
            Permission.MILK_SALES_READ.value,
            Permission.REPORTS_READ.value,
            Permission.INVENTORY_READ.value,
            Permission.SUPPLIERS_READ.value,
            Permission.FEED_PURCHASES_READ.value,
            Permission.FEED_SALES_READ.value,
            Permission.FARMER_PAYMENTS_READ.value,
            Permission.FINANCE_READ.value,
            Permission.ANALYTICS_READ.value,
            Permission.FORECASTS_READ.value,
            Permission.AI_RECOMMENDATIONS_READ.value,
        }
    ),
}


def get_role_permissions(role: Role) -> frozenset[str]:
    """Return assigned permissions for a role, defaulting to empty set."""
    return ROLE_PERMISSIONS.get(role, frozenset())
