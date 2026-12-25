"""Milk Sales Management Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error
from src.ui.session_state import get_or_create_form_idempotency_key, rotate_form_idempotency_key

_MILK_TYPES = ["COW", "BUFFALO", "MIXED"]
_BUYER_TYPES = ["RETAIL", "BULK", "UNION", "OTHER"]


def render_milk_sales_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    """Render milk sale recording, sales history, and record corrections."""
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.MILK_SALES_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("milk_sales_heading", lang), subtitle="Record and audit wholesale/retail milk sales.", icon="🚚")
    st.info(t("sales_distinct_notice", lang))

    can_create = has_permission(verified, Permission.MILK_SALES_CREATE)
    tab_names = [t("sales_records", lang)]
    if can_create:
        tab_names.insert(0, t("new_sale", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_create:
        with tabs[idx]:
            with st.form("milk_sale_form", clear_on_submit=False):
                c1, c2 = st.columns(2)
                with c1:
                    milk_type = st.selectbox(t("milk_type", lang), options=_MILK_TYPES)
                    quantity = st.number_input(
                        t("quantity_liters", lang),
                        min_value=0.01,
                        max_value=100000.0,
                        step=0.5,
                        value=1.0,
                    )
                    sale_rate = st.number_input(
                        t("sale_rate", lang),
                        min_value=0.01,
                        max_value=10000.0,
                        step=0.5,
                        value=50.0,
                    )
                    sale_date = st.date_input(t("sale_date", lang))
                with c2:
                    buyer_name = st.text_input(t("buyer_name", lang), max_chars=120)
                    buyer_type = st.selectbox(t("buyer_type", lang), options=_BUYER_TYPES)
                    buyer_contact = st.text_input(t("buyer_contact_optional", lang), max_chars=20)
                    notes = st.text_input(t("notes_optional", lang), max_chars=300)

                submitted = st.form_submit_button(t("new_sale", lang))

            if submitted:
                idem_key = get_or_create_form_idempotency_key("milk_sale_form")
                try:
                    created = container.milk_sale_service.record_sale(
                        verified,
                        milk_type=milk_type,
                        quantity_liters=quantity,
                        sale_rate_per_liter=sale_rate,
                        buyer_name=buyer_name,
                        buyer_type=buyer_type,
                        buyer_contact=buyer_contact or None,
                        sale_datetime=sale_date,
                        notes=notes or None,
                        idempotency_key=idem_key,
                    )
                    rotate_form_idempotency_key("milk_sale_form")
                    st.success(
                        f"{created['sale_ref']} | {created['quantity_liters']} L @ {created['sale_rate_per_liter']} = {created['total_amount']}"
                    )
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        f1, f2, f3 = st.columns(3)
        with f1:
            q_text = st.text_input("Search Ref / Buyer", key="sale_filter_q")
        with f2:
            m_filter = st.selectbox(t("milk_type", lang), options=["ALL", *_MILK_TYPES], key="sale_filter_m")
        with f3:
            s_filter = st.selectbox(
                t("status_filter", lang),
                options=["ALL", "RECORDED", "CORRECTED", "CANCELLED"],
                key="sale_filter_s",
            )

        try:
            sales = container.milk_sale_service.list_sales(
                verified,
                milk_type=None if m_filter == "ALL" else m_filter,
                status=None if s_filter == "ALL" else s_filter,
                query_text=q_text or None,
            )
        except DairyMitraError as exc:
            render_safe_error(exc)
            sales = []

        if not sales:
            st.info(t("no_records", lang))
        else:
            rows = [
                {
                    t("sale_ref", lang): s["sale_ref"],
                    t("sale_date", lang): s["sale_date"],
                    t("buyer_name", lang): s["buyer_name"],
                    t("buyer_type", lang): s["buyer_type"],
                    t("milk_type", lang): s["milk_type"],
                    t("quantity_liters", lang): s["quantity_liters"],
                    t("sale_rate", lang): s["sale_rate_per_liter"],
                    t("total_amount", lang): s["total_amount"],
                    "Status": s["status"],
                }
                for s in sales
            ]
            st.dataframe(rows, use_container_width=True, hide_index=True)

            if has_permission(verified, Permission.MILK_SALES_CORRECT):
                eligible = [s for s in sales if s["status"] != "CANCELLED"]
                if eligible:
                    with st.expander(t("correct_record", lang), expanded=False):
                        selected_sale_id = st.selectbox(
                            t("sale_ref", lang),
                            options=[s["id"] for s in eligible],
                            format_func=lambda sid: next(
                                f"{x['sale_ref']} ({x['buyer_name']} - {x['quantity_liters']} L)"
                                for x in eligible
                                if x["id"] == sid
                            ),
                        )
                        target = next(x for x in eligible if x["id"] == selected_sale_id)
                        with st.form(f"correct_sale_form_{selected_sale_id}"):
                            c_qty = st.number_input(
                                t("quantity_liters", lang),
                                min_value=0.01,
                                max_value=100000.0,
                                value=float(target["quantity_liters"]),
                            )
                            c_rate = st.number_input(
                                t("sale_rate", lang),
                                min_value=0.01,
                                max_value=10000.0,
                                value=float(target["sale_rate_per_liter"]),
                            )
                            c_buyer = st.text_input(t("buyer_name", lang), value=target["buyer_name"])
                            c_reason = st.text_input(t("correction_reason", lang), max_chars=300)
                            c_cancel = st.checkbox("Cancel sale")
                            c_submit = st.form_submit_button(t("save_changes", lang))

                        if c_submit:
                            try:
                                container.milk_sale_service.correct_sale(
                                    verified,
                                    selected_sale_id,
                                    reason=c_reason,
                                    quantity_liters=c_qty,
                                    sale_rate_per_liter=c_rate,
                                    buyer_name=c_buyer,
                                    cancel_sale=c_cancel,
                                )
                                st.success(t("save_changes", lang))
                                st.rerun()
                            except DairyMitraError as exc:
                                render_safe_error(exc)
