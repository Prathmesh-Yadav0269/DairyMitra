"""Suppliers & Feed Purchases Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import humanize_rows, render_page_header
from src.ui.layout import render_safe_error
from src.ui.session_state import get_or_create_form_idempotency_key, rotate_form_idempotency_key

_PAY_STATUSES = ["PAID", "CREDIT"]
_PAY_METHODS = ["CASH", "BANK_TRANSFER", "UPI", "CHEQUE"]


def render_feed_purchases_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FEED_PURCHASES_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("purchases_heading", lang), subtitle="Manage feed suppliers and incoming inventory purchases.", icon="🛒")

    can_purchase = has_permission(verified, Permission.FEED_PURCHASES_CREATE)
    can_manage_sup = has_permission(verified, Permission.SUPPLIERS_MANAGE)

    tab_names = ["Purchase History", "Suppliers"]
    if can_purchase:
        tab_names.insert(0, t("record_purchase", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_purchase:
        with tabs[idx]:
            try:
                suppliers = container.supplier_service.search_suppliers(verified, is_active=True)
                items = container.inventory_service.search_items(verified, is_active=True)
            except DairyMitraError as exc:
                render_safe_error(exc)
                suppliers, items = [], []

            if not suppliers or not items:
                st.warning("Register at least one active supplier and one active inventory item first.")
            else:
                with st.form("feed_purchase_form", clear_on_submit=False):
                    c1, c2 = st.columns(2)
                    with c1:
                        sup_id = st.selectbox(
                            t("supplier_name", lang),
                            options=[s["id"] for s in suppliers],
                            format_func=lambda sid: next(
                                f"{x['supplier_code']} - {x['name']}" for x in suppliers if x["id"] == sid
                            ),
                        )
                        item_id = st.selectbox(
                            t("item_name", lang),
                            options=[i["id"] for i in items],
                            format_func=lambda iid: next(
                                f"{x['item_code']} - {x['name']} ({x['unit']})" for x in items if x["id"] == iid
                            ),
                        )
                        qty = st.number_input(t("quantity", lang), min_value=0.01, step=1.0, value=1.0)
                        unit_price = st.number_input(t("unit_price", lang), min_value=0.01, step=1.0, value=1.0)
                    with c2:
                        invoice = st.text_input(t("invoice_number", lang), max_chars=80)
                        p_date = st.date_input(t("purchase_date", lang))
                        pay_status = st.selectbox(t("payment_status", lang), options=_PAY_STATUSES)
                        pay_method = st.selectbox(t("payment_method", lang), options=_PAY_METHODS)
                    notes = st.text_input(t("notes_optional", lang), max_chars=300)
                    sub = st.form_submit_button(t("record_purchase", lang))

                if sub:
                    idem_key = get_or_create_form_idempotency_key("feed_purchase_form")
                    try:
                        created = container.feed_purchase_service.record_purchase(
                            verified,
                            supplier_id=sup_id,
                            item_id=item_id,
                            quantity=qty,
                            unit_price=unit_price,
                            invoice_number=invoice or None,
                            payment_status=pay_status,
                            payment_method=pay_method,
                            purchase_datetime=p_date,
                            notes=notes or None,
                            idempotency_key=idem_key,
                        )
                        rotate_form_idempotency_key("feed_purchase_form")
                        st.success(f"{created['purchase_ref']} | Total: {created['total_amount']}")
                        st.rerun()
                    except DairyMitraError as exc:
                        render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        q_text = st.text_input("Search Purchase Ref / Invoice / Supplier / Item", key="fp_q")
        try:
            purchases = container.feed_purchase_service.list_purchases(verified, query_text=q_text or None)
            if not purchases:
                st.info(t("no_records", lang))
            else:
                st.dataframe(humanize_rows(purchases), use_container_width=True, hide_index=True)
        except DairyMitraError as exc:
            render_safe_error(exc)
    idx += 1

    with tabs[idx]:
        if can_manage_sup:
            with st.expander(t("register_supplier", lang), expanded=False):
                with st.form("register_supplier_form", clear_on_submit=True):
                    s_code = st.text_input(t("supplier_code", lang), max_chars=40)
                    s_name = st.text_input(t("supplier_name", lang), max_chars=120)
                    s_contact = st.text_input(t("contact_number", lang), max_chars=20)
                    s_addr = st.text_input(t("address", lang), max_chars=250)
                    s_sub = st.form_submit_button(t("register_supplier", lang))

                if s_sub:
                    try:
                        created_sup = container.supplier_service.register_supplier(
                            verified,
                            supplier_code=s_code,
                            name=s_name,
                            contact_number=s_contact,
                            address=s_addr,
                        )
                        st.success(f"{created_sup['supplier_code']} - {created_sup['name']}")
                        st.rerun()
                    except DairyMitraError as exc:
                        render_safe_error(exc)

        try:
            all_sup = container.supplier_service.search_suppliers(verified)
            if not all_sup:
                st.info(t("no_records", lang))
            else:
                st.dataframe(humanize_rows(all_sup), use_container_width=True, hide_index=True)
        except DairyMitraError as exc:
            render_safe_error(exc)
