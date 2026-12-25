"""Feed Sales to Farmers Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error
from src.ui.session_state import get_or_create_form_idempotency_key, rotate_form_idempotency_key

_FEED_SALE_PAY_METHODS = ["CASH", "CREDIT", "UPI", "BANK_TRANSFER", "CHEQUE"]


def render_feed_sales_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FEED_SALES_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("feed_sales_heading", lang), subtitle="Farmer-linked feed sales with atomic stock deduction and credit tracking.", icon="🌾")

    can_create = has_permission(verified, Permission.FEED_SALES_CREATE)
    tab_names = [t("sales_records", lang)]
    if can_create:
        tab_names.insert(0, t("record_feed_sale", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_create:
        with tabs[idx]:
            try:
                farmers = container.farmer_service.search_farmers(verified, is_active=True)
                items = container.inventory_service.search_items(verified, is_active=True)
            except DairyMitraError as exc:
                render_safe_error(exc)
                farmers, items = [], []

            if not farmers or not items:
                st.warning("Active farmers and active inventory items are required.")
            else:
                with st.form("feed_sale_form", clear_on_submit=False):
                    c1, c2 = st.columns(2)
                    with c1:
                        farmer_id = st.selectbox(
                            t("select_farmer", lang),
                            options=[f["id"] for f in farmers],
                            format_func=lambda fid: next(
                                f"{x['farmer_code']} - {x['full_name']}" for x in farmers if x["id"] == fid
                            ),
                        )
                        item_id = st.selectbox(
                            t("item_name", lang),
                            options=[i["id"] for i in items],
                            format_func=lambda iid: next(
                                f"{x['item_code']} - {x['name']} (Stock: {x['current_stock']} {x['unit']})"
                                for x in items
                                if x["id"] == iid
                            ),
                        )
                        qty = st.number_input(t("quantity", lang), min_value=0.01, step=1.0, value=1.0)
                        unit_price = st.number_input(t("unit_price", lang), min_value=0.01, step=1.0, value=1.0)
                    with c2:
                        pay_method = st.selectbox(t("payment_method", lang), options=_FEED_SALE_PAY_METHODS)
                        amount_paid = st.text_input(f"{t('amount_paid', lang)} (blank = full if non-credit)", value="")
                        s_date = st.date_input(t("sale_date", lang))
                        notes = st.text_input(t("notes_optional", lang), max_chars=300)
                    sub = st.form_submit_button(t("record_feed_sale", lang))

                if sub:
                    idem_key = get_or_create_form_idempotency_key("feed_sale_form")
                    try:
                        created = container.feed_sale_service.record_feed_sale(
                            verified,
                            farmer_id=farmer_id,
                            item_id=item_id,
                            quantity=qty,
                            unit_price=unit_price,
                            payment_method=pay_method,
                            amount_paid=amount_paid or None,
                            sale_datetime=s_date,
                            notes=notes or None,
                            idempotency_key=idem_key,
                        )
                        rotate_form_idempotency_key("feed_sale_form")
                        st.success(
                            f"{created['sale_ref']} | Total: {created['total_amount']} | Due: {created['balance_due']}"
                        )
                        st.rerun()
                    except DairyMitraError as exc:
                        render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        f1, f2 = st.columns([3, 1])
        with f1:
            q_text = st.text_input("Search Sale Ref / Farmer / Item", key="fs_q")
        with f2:
            pay_f = st.selectbox(t("payment_status", lang), options=["ALL", "PAID", "PARTIAL", "CREDIT"], key="fs_pay")

        try:
            sales = container.feed_sale_service.list_sales(
                verified,
                query_text=q_text or None,
                payment_status=None if pay_f == "ALL" else pay_f,
            )
        except DairyMitraError as exc:
            render_safe_error(exc)
            sales = []

        if not sales:
            st.info(t("no_records", lang))
        else:
            st.dataframe(
                [
                    {
                        t("sale_ref", lang): s["sale_ref"],
                        t("sale_date", lang): s["sale_date"],
                        t("farmer_code", lang): s["farmer_code"],
                        t("full_name", lang): s["farmer_name"],
                        t("item_name", lang): s["item_name"],
                        t("quantity", lang): s["quantity"],
                        t("total_amount", lang): s["total_amount"],
                        t("amount_paid", lang): s["amount_paid"],
                        t("balance_due", lang): s["balance_due"],
                        t("payment_status", lang): s["payment_status"],
                        "Status": s["status"],
                    }
                    for s in sales
                ],
                use_container_width=True,
                hide_index=True,
            )

            if has_permission(verified, Permission.FEED_SALES_CORRECT):
                eligible = [s for s in sales if s["status"] != "CANCELLED"]
                if eligible:
                    with st.expander(t("correct_record", lang), expanded=False):
                        sel_id = st.selectbox(
                            t("sale_ref", lang),
                            options=[s["id"] for s in eligible],
                            format_func=lambda sid: next(
                                f"{x['sale_ref']} ({x['farmer_code']} - {x['item_name']})"
                                for x in eligible
                                if x["id"] == sid
                            ),
                        )
                        target = next(x for x in eligible if x["id"] == sel_id)
                        with st.form(f"corr_fs_{sel_id}"):
                            c_qty = st.number_input(t("quantity", lang), min_value=0.01, value=float(target["quantity"]))
                            c_price = st.number_input(t("unit_price", lang), min_value=0.01, value=float(target["unit_price"]))
                            c_reason = st.text_input(t("correction_reason", lang), max_chars=300)
                            c_cancel = st.checkbox("Cancel sale & restore stock")
                            confirmed = st.checkbox(t("confirm_action", lang))
                            c_sub = st.form_submit_button(t("save_changes", lang))

                        if c_sub:
                            if not confirmed:
                                st.warning(t("confirm_action", lang))
                            else:
                                try:
                                    container.feed_sale_service.correct_or_cancel_sale(
                                        verified,
                                        sel_id,
                                        reason=c_reason,
                                        quantity=c_qty,
                                        unit_price=c_price,
                                        cancel_sale=c_cancel,
                                    )
                                    st.success(t("save_changes", lang))
                                    st.rerun()
                                except DairyMitraError as exc:
                                    render_safe_error(exc)
