"""System diagnostics and application container wiring."""

from dataclasses import dataclass
from typing import Any

from src.config.settings import Settings, get_settings
from src.core.logging_config import configure_logging
from src.db.connection import MongoDatabaseManager, get_db_manager
from src.db.indexes import ensure_all_indexes
from src.db.repositories.audit_repo import AuditRepository
from src.db.repositories.farmer_payment_repo import FarmerPaymentRepository
from src.db.repositories.farmer_repo import FarmerRepository
from src.db.repositories.feed_purchase_repo import FeedPurchaseRepository
from src.db.repositories.feed_sale_repo import FeedSaleRepository
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.db.repositories.inventory_repo import InventoryItemRepository, StockMovementRepository
from src.db.repositories.milk_collection_repo import MilkCollectionRepository
from src.db.repositories.milk_sale_repo import MilkSaleRepository
from src.db.repositories.ml_repo import ForecastRepository, ModelRegistryRepository
from src.db.repositories.rate_config_repo import RateConfigRepository
from src.db.repositories.session_repo import SessionRepository
from src.db.repositories.supplier_repo import SupplierRepository
from src.db.repositories.user_repo import UserRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.ai_decision_service import AIDecisionService
from src.services.analytics_service import AnalyticsService
from src.services.anomaly_service import AnomalyDetectionService
from src.services.audit_service import AuditService
from src.services.auth_service import AuthService
from src.services.farmer_payment_service import FarmerPaymentService
from src.services.farmer_service import FarmerService
from src.services.feed_purchase_service import FeedPurchaseService, SupplierService
from src.services.feed_sale_service import FeedSaleService
from src.services.finance_service import FinanceService
from src.services.forecasting_service import ForecastingService
from src.services.inventory_service import InventoryService
from src.services.milk_collection_service import MilkCollectionService
from src.services.milk_rate_service import MilkRateService
from src.services.milk_sale_service import MilkSaleService
from src.services.model_registry_service import ModelRegistryService
from src.services.rag_service import DairyKnowledgeService
from src.services.report_service import ReportService
from src.services.simulation_service import SimulationService
from src.services.user_service import UserService


class SystemService:
    """Authorized system health and configuration summary operations."""

    def __init__(
        self,
        *,
        db_manager: MongoDatabaseManager,
        settings: Settings,
        audit_service: AuditService,
    ) -> None:
        self._db_manager = db_manager
        self._settings = settings
        self._audit = audit_service

    def get_health_status(self, actor: ActorContext | None) -> dict[str, Any]:
        """Return safe database and config health after checking SYSTEM_HEALTH_READ."""
        authorize(actor, Permission.SYSTEM_HEALTH_READ, audit_service=self._audit, module="system")
        db_health = self._db_manager.ping()
        return {
            "database": db_health,
            "config": self._settings.safe_summary(),
        }


@dataclass(frozen=True)
class AppContainer:
    """Wired Phase 1-4 dependencies for Streamlit UI, CLI scripts, and tests."""

    settings: Settings
    db_manager: MongoDatabaseManager
    audit_service: AuditService
    auth_service: AuthService
    user_service: UserService
    system_service: SystemService
    farmer_service: FarmerService
    milk_rate_service: MilkRateService
    milk_collection_service: MilkCollectionService
    milk_sale_service: MilkSaleService
    finance_service: FinanceService
    inventory_service: InventoryService
    supplier_service: SupplierService
    feed_purchase_service: FeedPurchaseService
    feed_sale_service: FeedSaleService
    farmer_payment_service: FarmerPaymentService
    report_service: ReportService
    analytics_service: AnalyticsService
    model_registry_service: ModelRegistryService
    forecasting_service: ForecastingService
    simulation_service: SimulationService
    ai_decision_service: AIDecisionService
    anomaly_service: AnomalyDetectionService
    rag_service: DairyKnowledgeService


def build_container(
    *,
    settings: Settings | None = None,
    db_manager: MongoDatabaseManager | None = None,
    init_indexes: bool = True,
) -> AppContainer:
    """Construct and wire repositories and services."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    resolved_manager = db_manager or get_db_manager(resolved_settings)
    db = resolved_manager.get_database()
    if init_indexes:
        ensure_all_indexes(db)

    user_repo = UserRepository(db)
    session_repo = SessionRepository(db)
    audit_repo = AuditRepository(db)
    farmer_repo = FarmerRepository(db)
    rate_repo = RateConfigRepository(db)
    collection_repo = MilkCollectionRepository(db)
    sale_repo = MilkSaleRepository(db)
    inventory_repo = InventoryItemRepository(db)
    movement_repo = StockMovementRepository(db)
    supplier_repo = SupplierRepository(db)
    feed_purchase_repo = FeedPurchaseRepository(db)
    feed_sale_repo = FeedSaleRepository(db)
    payment_repo = FarmerPaymentRepository(db)
    finance_repo = FinancialTransactionRepository(db)
    model_repo = ModelRegistryRepository(db)
    forecast_repo = ForecastRepository(db)

    audit_service = AuditService(audit_repo)
    auth_service = AuthService(
        user_repo=user_repo,
        session_repo=session_repo,
        audit_service=audit_service,
        settings=resolved_settings,
    )
    user_service = UserService(
        user_repo=user_repo,
        session_repo=session_repo,
        audit_service=audit_service,
        settings=resolved_settings,
    )
    system_service = SystemService(
        db_manager=resolved_manager,
        settings=resolved_settings,
        audit_service=audit_service,
    )
    farmer_service = FarmerService(
        farmer_repo=farmer_repo,
        audit_service=audit_service,
    )
    milk_rate_service = MilkRateService(
        rate_repo=rate_repo,
        audit_service=audit_service,
    )
    milk_collection_service = MilkCollectionService(
        collection_repo=collection_repo,
        farmer_repo=farmer_repo,
        rate_service=milk_rate_service,
        audit_service=audit_service,
        payment_repo=payment_repo,
        feed_sale_repo=feed_sale_repo,
        db_manager=resolved_manager,
    )
    milk_sale_service = MilkSaleService(
        sale_repo=sale_repo,
        audit_service=audit_service,
    )
    finance_service = FinanceService(
        finance_repo=finance_repo,
        audit_service=audit_service,
    )
    inventory_service = InventoryService(
        item_repo=inventory_repo,
        movement_repo=movement_repo,
        audit_service=audit_service,
    )
    supplier_service = SupplierService(
        supplier_repo=supplier_repo,
        audit_service=audit_service,
    )
    feed_purchase_service = FeedPurchaseService(
        purchase_repo=feed_purchase_repo,
        supplier_repo=supplier_repo,
        item_repo=inventory_repo,
        movement_repo=movement_repo,
        finance_service=finance_service,
        audit_service=audit_service,
        db_manager=resolved_manager,
    )
    feed_sale_service = FeedSaleService(
        sale_repo=feed_sale_repo,
        farmer_repo=farmer_repo,
        item_repo=inventory_repo,
        movement_repo=movement_repo,
        finance_service=finance_service,
        audit_service=audit_service,
        db_manager=resolved_manager,
    )
    farmer_payment_service = FarmerPaymentService(
        payment_repo=payment_repo,
        farmer_repo=farmer_repo,
        collection_repo=collection_repo,
        feed_sale_repo=feed_sale_repo,
        finance_service=finance_service,
        audit_service=audit_service,
        db_manager=resolved_manager,
    )
    report_service = ReportService(
        farmer_repo=farmer_repo,
        collection_repo=collection_repo,
        sale_repo=sale_repo,
        audit_service=audit_service,
        inventory_repo=inventory_repo,
        feed_purchase_repo=feed_purchase_repo,
        feed_sale_repo=feed_sale_repo,
        payment_repo=payment_repo,
        farmer_payment_service=farmer_payment_service,
        finance_service=finance_service,
    )
    analytics_service = AnalyticsService(
        farmer_repo=farmer_repo,
        collection_repo=collection_repo,
        milk_sale_repo=sale_repo,
        inventory_repo=inventory_repo,
        movement_repo=movement_repo,
        feed_purchase_repo=feed_purchase_repo,
        feed_sale_repo=feed_sale_repo,
        payment_repo=payment_repo,
        finance_repo=finance_repo,
        farmer_payment_service=farmer_payment_service,
        audit_service=audit_service,
    )
    model_registry_service = ModelRegistryService(
        model_repo=model_repo,
        settings=resolved_settings,
        audit_service=audit_service,
    )
    forecasting_service = ForecastingService(
        collection_repo=collection_repo,
        feed_sale_repo=feed_sale_repo,
        finance_repo=finance_repo,
        forecast_repo=forecast_repo,
        model_registry=model_registry_service,
        audit_service=audit_service,
        min_observed_days=resolved_settings.forecast_min_observed_days,
        max_missing_ratio=resolved_settings.forecast_max_missing_ratio,
    )
    simulation_service = SimulationService(
        collection_repo=collection_repo,
        milk_sale_repo=sale_repo,
        inventory_repo=inventory_repo,
        feed_sale_repo=feed_sale_repo,
        payment_repo=payment_repo,
        finance_repo=finance_repo,
        audit_service=audit_service,
    )
    ai_decision_service = AIDecisionService(
        inventory_repo=inventory_repo,
        collection_repo=collection_repo,
        farmer_repo=farmer_repo,
        finance_repo=finance_repo,
        forecast_repo=forecast_repo,
        farmer_payment_service=farmer_payment_service,
        audit_service=audit_service,
    )
    anomaly_service = AnomalyDetectionService(
        collection_repo=collection_repo,
        feed_sale_repo=feed_sale_repo,
        finance_repo=finance_repo,
        model_registry=model_registry_service,
        audit_service=audit_service,
    )
    rag_service = DairyKnowledgeService(
        settings=resolved_settings,
        audit_service=audit_service,
    )
    return AppContainer(
        settings=resolved_settings,
        db_manager=resolved_manager,
        audit_service=audit_service,
        auth_service=auth_service,
        user_service=user_service,
        system_service=system_service,
        farmer_service=farmer_service,
        milk_rate_service=milk_rate_service,
        milk_collection_service=milk_collection_service,
        milk_sale_service=milk_sale_service,
        finance_service=finance_service,
        inventory_service=inventory_service,
        supplier_service=supplier_service,
        feed_purchase_service=feed_purchase_service,
        feed_sale_service=feed_sale_service,
        farmer_payment_service=farmer_payment_service,
        report_service=report_service,
        analytics_service=analytics_service,
        model_registry_service=model_registry_service,
        forecasting_service=forecasting_service,
        simulation_service=simulation_service,
        ai_decision_service=ai_decision_service,
        anomaly_service=anomaly_service,
        rag_service=rag_service,
    )
