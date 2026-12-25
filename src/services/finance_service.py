"""Financial management service (Income, Expenses, Cash/Bank balances, Corrections)."""

from collections import defaultdict
from decimal import Decimal
import secrets
from typing import Any

from src.core.exceptions import ConflictError, NotFoundError, ValidationError
from src.core.validators import (
    require_non_empty_str,
    validate_account_type,
    validate_date_str,
    validate_finance_category,
    validate_finance_tx_type,
    validate_object_id,
    validate_optional_idempotency_key,
    validate_positive_amount,
    validate_utc_datetime,
)
from src.db.repositories.base import utc_now
from src.db.repositories.finance_repo import FinancialTransactionRepository
from src.security.permissions import Permission
from src.security.rbac import ActorContext, authorize
from src.services.audit_service import AuditOutcome, AuditService
from src.services.milk_rate_service import round_currency

_ALLOWED_TX_STATUSES = {"RECORDED", "CORRECTED", "CANCELLED"}


def payment_method_to_account_type(payment_method: str) -> str:
    """Map cooperative payment method to CASH or BANK account bucket."""
    return "CASH" if payment_method == "CASH" else "BANK"


def to_public_finance_tx(doc: dict[str, Any]) -> dict[str, Any]:
    """Convert raw financial transaction document into clean dict."""
    return {
        "id": str(doc["_id"]),
        "transaction_ref": doc["transaction_ref"],
        "tx_type": doc["tx_type"],
        "category": doc["category"],
        "account_type": doc["account_type"],
        "amount": doc["amount"],
        "transaction_datetime": doc["transaction_datetime"],
        "transaction_date": doc["transaction_date"],
        "description": doc["description"],
        "external_reference": doc.get("external_reference"),
        "source_module": doc.get("source_module") or "manual",
        "source_id": doc.get("source_id"),
        "status": doc["status"],
        "recorded_by_id": doc["recorded_by_id"],
        "recorded_by_username": doc["recorded_by_username"],
        "correction_history": list(doc.get("correction_history", [])),
        "created_at": doc.get("created_at"),
        "updated_at": doc.get("updated_at"),
    }


class FinanceService:
    """Manages cooperative income, expense, cash/bank ledger, and balance computation."""

    def __init__(
        self,
        *,
        finance_repo: FinancialTransactionRepository,
        audit_service: AuditService,
    ) -> None:
        self._finance = finance_repo
        self._audit = audit_service

    def record_transaction(
        self,
        actor: ActorContext | None,
        *,
        tx_type: str,
        category: str,
        account_type: str,
        amount: Any,
        description: str,
        transaction_datetime: Any = None,
        external_reference: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record a manual income or expense financial transaction."""
        verified_actor = authorize(
            actor,
            Permission.FINANCE_CREATE,
            audit_service=self._audit,
            module="finance",
        )
        return self._create_entry(
            verified_actor,
            tx_type=tx_type,
            category=category,
            account_type=account_type,
            amount=amount,
            description=description,
            transaction_datetime=transaction_datetime,
            external_reference=external_reference,
            idempotency_key=idempotency_key,
            source_module="manual",
            source_id=None,
        )

    def record_linked_entry(
        self,
        actor: ActorContext,
        *,
        tx_type: str,
        category: str,
        account_type: str,
        amount: Any,
        description: str,
        source_module: str,
        source_id: str,
        transaction_datetime: Any = None,
        external_reference: str | None = None,
        session: Any = None,
        emit_audit: bool = True,
    ) -> dict[str, Any]:
        """Record an automated ledger posting linked to an operational transaction."""
        existing = self._finance.find_by_source(source_module, source_id, session=session)
        if existing is not None:
            raise ConflictError("Financial entry for this source transaction already exists.")

        return self._create_entry(
            actor,
            tx_type=tx_type,
            category=category,
            account_type=account_type,
            amount=amount,
            description=description,
            transaction_datetime=transaction_datetime,
            external_reference=external_reference,
            idempotency_key=None,
            source_module=source_module,
            source_id=source_id,
            session=session,
            emit_audit=emit_audit,
        )

    def log_entry_audit(self, actor: ActorContext, public: dict[str, Any]) -> None:
        """Emit audit log for a previously deferred transactional ledger posting."""
        self._audit.safe_log_event(
            actor_id=actor.user_id,
            actor_username=actor.username,
            actor_role=actor.role.value,
            action="record_financial_transaction",
            module="finance",
            resource_id=public["id"],
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "transaction_ref": public["transaction_ref"],
                "tx_type": public["tx_type"],
                "category": public["category"],
                "account_type": public["account_type"],
                "amount": float(public["amount"]),
                "source_module": public["source_module"],
            },
        )

    def _create_entry(
        self,
        actor: ActorContext,
        *,
        tx_type: str,
        category: str,
        account_type: str,
        amount: Any,
        description: str,
        transaction_datetime: Any,
        external_reference: str | None,
        idempotency_key: str | None,
        source_module: str,
        source_id: str | None,
        session: Any = None,
        emit_audit: bool = True,
    ) -> dict[str, Any]:
        clean_type = validate_finance_tx_type(tx_type)
        clean_cat = validate_finance_category(clean_type, category)
        clean_acct = validate_account_type(account_type)
        clean_amt = validate_positive_amount(amount, "amount")
        clean_desc = require_non_empty_str(description, "description", min_len=3, max_len=300)
        clean_dt = (
            validate_utc_datetime(transaction_datetime, "transaction_datetime")
            if transaction_datetime is not None
            else utc_now()
        )
        clean_date = clean_dt.date().isoformat()
        clean_ext = (
            require_non_empty_str(external_reference, "external_reference", min_len=1, max_len=100)
            if isinstance(external_reference, str) and external_reference.strip()
            else None
        )
        clean_idem = validate_optional_idempotency_key(idempotency_key)
        if clean_idem and self._finance.find_by_idempotency_key(clean_idem, session=session) is not None:
            raise ConflictError("Duplicate financial transaction submission rejected.")

        tx_ref = f"FIN-{clean_date.replace('-', '')}-{secrets.token_hex(3).upper()}"
        payload: dict[str, Any] = {
            "transaction_ref": tx_ref,
            "tx_type": clean_type,
            "category": clean_cat,
            "account_type": clean_acct,
            "amount": float(clean_amt),
            "transaction_datetime": clean_dt,
            "transaction_date": clean_date,
            "description": clean_desc,
            "external_reference": clean_ext,
            "source_module": source_module,
            "status": "RECORDED",
            "recorded_by_id": actor.user_id,
            "recorded_by_username": actor.username,
        }
        if source_id is not None:
            payload["source_id"] = source_id
        if clean_idem is not None:
            payload["idempotency_key"] = clean_idem

        created = self._finance.create(payload, session=session)
        public = to_public_finance_tx(created)
        if emit_audit:
            self.log_entry_audit(actor, public)
        return public

    def list_transactions(
        self,
        actor: ActorContext | None,
        *,
        tx_type: str | None = None,
        category: str | None = None,
        account_type: str | None = None,
        status: str | None = None,
        start_date: Any = None,
        end_date: Any = None,
        query_text: str | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        """Search and filter financial ledger transactions."""
        authorize(actor, Permission.FINANCE_READ, audit_service=self._audit, module="finance")
        clean_type = validate_finance_tx_type(tx_type) if tx_type else None
        clean_acct = validate_account_type(account_type) if account_type else None
        clean_cat = (
            require_non_empty_str(category, "category", min_len=3, max_len=40).upper()
            if category
            else None
        )
        clean_status = None
        if status:
            clean_status = require_non_empty_str(status, "status").upper()
            if clean_status not in _ALLOWED_TX_STATUSES:
                raise ValidationError("Invalid financial status filter.", field="status")
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        docs = self._finance.search(
            tx_type=clean_type,
            category=clean_cat,
            account_type=clean_acct,
            status=clean_status,
            start_date=clean_start,
            end_date=clean_end,
            query_text=query_text,
            limit=max(1, min(int(limit), 1000)),
        )
        return [to_public_finance_tx(doc) for doc in docs]

    def correct_transaction(
        self,
        actor: ActorContext | None,
        tx_id: str,
        *,
        reason: str,
        category: str | None = None,
        account_type: str | None = None,
        amount: Any = None,
        description: str | None = None,
        cancel_tx: bool = False,
    ) -> dict[str, Any]:
        """Correct or cancel a manual financial transaction with full history."""
        obj_id = validate_object_id(tx_id, "tx_id")
        verified_actor = authorize(
            actor,
            Permission.FINANCE_CORRECT,
            audit_service=self._audit,
            module="finance",
            resource_id=str(obj_id),
        )
        clean_reason = require_non_empty_str(reason, "reason", min_len=5, max_len=300)
        existing = self._finance.find_by_id(obj_id)
        if existing is None:
            raise NotFoundError("Financial transaction not found.")
        if existing.get("source_module", "manual") != "manual":
            raise ValidationError(
                "System-linked transactions must be corrected or cancelled from their source module."
            )
        return self._apply_correction(
            verified_actor,
            existing,
            reason=clean_reason,
            category=category,
            account_type=account_type,
            amount=amount,
            description=description,
            cancel_tx=cancel_tx,
        )

    def has_linked_entry(self, source_module: str, source_id: str) -> bool:
        """Return whether a financial entry already exists for a source document."""
        return self._finance.find_by_source(source_module, source_id) is not None

    def sync_linked_entry(
        self,
        actor: ActorContext,
        *,
        source_module: str,
        source_id: str,
        reason: str,
        new_amount: Any = None,
        new_account_type: str | None = None,
        cancel_tx: bool = False,
    ) -> dict[str, Any] | None:
        """Update or cancel an operational-linked financial entry."""
        existing = self._finance.find_by_source(source_module, source_id)
        if existing is None or existing.get("status") == "CANCELLED":
            return None
        return self._apply_correction(
            actor,
            existing,
            reason=reason,
            category=None,
            account_type=new_account_type,
            amount=new_amount,
            description=None,
            cancel_tx=cancel_tx,
        )

    def _apply_correction(
        self,
        actor: ActorContext,
        existing: dict[str, Any],
        *,
        reason: str,
        category: str | None,
        account_type: str | None,
        amount: Any,
        description: str | None,
        cancel_tx: bool,
    ) -> dict[str, Any]:
        if existing.get("status") == "CANCELLED":
            raise ValidationError("Cancelled financial transactions cannot be modified.")

        new_cat = (
            validate_finance_category(existing["tx_type"], category)
            if category is not None
            else existing["category"]
        )
        new_acct = (
            validate_account_type(account_type)
            if account_type is not None
            else existing["account_type"]
        )
        new_amt = (
            validate_positive_amount(amount, "amount")
            if amount is not None
            else Decimal(str(existing["amount"]))
        )
        new_desc = (
            require_non_empty_str(description, "description", min_len=3, max_len=300)
            if description is not None
            else existing["description"]
        )
        new_status = "CANCELLED" if cancel_tx else "CORRECTED"

        snapshot = {
            "category": existing["category"],
            "account_type": existing["account_type"],
            "amount": existing["amount"],
            "description": existing["description"],
            "status": existing["status"],
            "reason": reason,
            "corrected_by_id": actor.user_id,
            "corrected_by_username": actor.username,
            "corrected_at": utc_now(),
        }
        history = list(existing.get("correction_history", []))
        history.append(snapshot)

        updated = self._finance.update_fields(
            existing["_id"],
            {
                "category": new_cat,
                "account_type": new_acct,
                "amount": float(new_amt),
                "description": new_desc,
                "status": new_status,
                "correction_history": history,
            },
        )
        if updated is None:
            raise NotFoundError("Financial transaction not found.")

        self._audit.safe_log_event(
            actor_id=actor.user_id,
            actor_username=actor.username,
            actor_role=actor.role.value,
            action="cancel_financial_transaction" if cancel_tx else "correct_financial_transaction",
            module="finance",
            resource_id=str(existing["_id"]),
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "transaction_ref": existing["transaction_ref"],
                "reason": reason,
                "old_amount": existing["amount"],
                "new_amount": float(new_amt),
                "new_status": new_status,
            },
        )
        return to_public_finance_tx(updated)

    def get_financial_summary(
        self,
        actor: ActorContext | None,
        *,
        start_date: Any = None,
        end_date: Any = None,
    ) -> dict[str, Any]:
        """Compute income, expense, cash/bank balances, and category/date breakdowns."""
        authorize(actor, Permission.FINANCE_READ, audit_service=self._audit, module="finance")
        clean_start = validate_date_str(start_date, "start_date") if start_date else None
        clean_end = validate_date_str(end_date, "end_date") if end_date else None
        if clean_start and clean_end and clean_start > clean_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")

        agg = self._finance.aggregate_grouped(start_date=clean_start, end_date=clean_end)

        total_income = Decimal("0.00")
        total_expense = Decimal("0.00")
        cash_in = Decimal("0.00")
        cash_out = Decimal("0.00")
        bank_in = Decimal("0.00")
        bank_out = Decimal("0.00")
        active_count = 0

        by_category: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0.00"))
        by_date: dict[str, dict[str, Decimal]] = defaultdict(
            lambda: {"income": Decimal("0.00"), "expense": Decimal("0.00")}
        )

        for row in agg["rows"]:
            key = row["_id"]
            amt = Decimal(str(row["total_amount"]))
            t_type = key["tx_type"]
            acct = key["account_type"]
            dt = key["transaction_date"]
            cat = key["category"]
            active_count += int(row["count"])

            by_category[(t_type, cat)] += amt
            if t_type == "INCOME":
                total_income += amt
                by_date[dt]["income"] += amt
                if acct == "CASH":
                    cash_in += amt
                else:
                    bank_in += amt
            else:
                total_expense += amt
                by_date[dt]["expense"] += amt
                if acct == "CASH":
                    cash_out += amt
                else:
                    bank_out += amt

        cash_bal = round_currency(cash_in - cash_out)
        bank_bal = round_currency(bank_in - bank_out)
        net_bal = round_currency(total_income - total_expense)

        return {
            "total_income": float(round_currency(total_income)),
            "total_expense": float(round_currency(total_expense)),
            "net_balance": float(net_bal),
            "cash_balance": float(cash_bal),
            "bank_balance": float(bank_bal),
            "active_count": active_count,
            "cancelled_count": int(agg["cancelled_count"]),
            "by_category": [
                {"tx_type": k[0], "category": k[1], "total_amount": float(round_currency(v))}
                for k, v in sorted(by_category.items())
            ],
            "daily": [
                {
                    "transaction_date": dt,
                    "income": float(round_currency(vals["income"])),
                    "expense": float(round_currency(vals["expense"])),
                    "net": float(round_currency(vals["income"] - vals["expense"])),
                }
                for dt, vals in sorted(by_date.items(), reverse=True)
            ],
        }
