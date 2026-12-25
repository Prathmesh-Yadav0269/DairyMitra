"""Feed Inventory & Stock Adjustments Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import humanize_rows, render_page_header
from src.ui.layout import render_safe_error

_CATEGORIES = ["CATTLE_FEED", "MINERAL_MIXTURE", "FODDER", "SUPPLEMENT", "EQUIPMENT", "OTHER"]
_UNITS = ["KG", "BAG", "LITER", "UNIT", "TON"]


def render_inventory_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.INVENTORY_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("inventory_heading", lang), subtitle="Monitor cattle feed stock levels, low-stock thresholds, and adjustments.", icon="📦")

    can_create = has_permission(verified, Permission.INVENTORY_CREATE)
    can_adjust = has_permission(verified, Permission.INVENTORY_ADJUST)

    tab_names = [t("inventory_heading", lang), t("stock_movements", lang)]
    if can_create:
        tab_names.insert(0, t("register_item", lang))
    if can_adjust:
        tab_names.append(t("stock_adjustment", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_create:
        with tabs[idx]:
            with st.form("register_inventory_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                with c1:
                    item_code = st.text_input(t("item_code", lang), max_chars=40)
                    name = st.text_input(t("item_name", lang), max_chars=120)
                    category = st.selectbox(t("category", lang), options=_CATEGORIES)
                    unit = st.selectbox(t("unit", lang), options=_UNITS)
                with c2:
                    min_stock = st.number_input(t("min_stock_level", lang), min_value=0.0, value=0.0, step=1.0)
                    init_stock = st.number_input("Initial Stock", min_value=0.0, value=0.0, step=1.0)
                    unit_cost = st.number_input(t("unit_cost", lang), min_value=0.0, value=0.0, step=1.0)
                    desc = st.text_input(t("description", lang), max_chars=300)
                submitted = st.form_submit_button(t("register_item", lang))

            if submitted:
                try:
                    created = container.inventory_service.register_item(
                        verified,
                        item_code=item_code,
                        name=name,
                        category=category,
                        unit=unit,
                        description=desc or None,
                        min_stock_level=min_stock,
                        initial_stock=init_stock,
                        unit_cost=unit_cost,
                    )
                    st.success(f"{created['item_code']} - {created['name']}")
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        f1, f2, f3 = st.columns([3, 2, 1])
        with f1:
            q_text = st.text_input("Search Code / Name", key="inv_search_q")
        with f2:
            cat_filter = st.selectbox(t("category", lang), options=["ALL", *_CATEGORIES], key="inv_cat")
        with f3:
            low_only = st.checkbox(t("low_stock_alert", lang), value=False)

        try:
            items = container.inventory_service.search_items(
                verified,
                query_text=q_text or None,
                category=None if cat_filter == "ALL" else cat_filter,
                low_stock_only=low_only,
            )
        except DairyMitraError as exc:
            render_safe_error(exc)
            items = []

        if not items:
            st.info(t("no_records", lang))
        else:
            low_items = [i for i in items if i["is_low_stock"]]
            if low_items:
                st.warning(f"{t('low_stock_alert', lang)}: {len(low_items)} item(s)")
            st.dataframe(
                [
                    {
                        t("item_code", lang): i["item_code"],
                        t("item_name", lang): i["name"],
                        t("category", lang): i["category"],
                        t("unit", lang): i["unit"],
                        t("current_stock", lang): i["current_stock"],
                        t("min_stock_level", lang): i["min_stock_level"],
                        t("unit_cost", lang): i["unit_cost"],
                        t("stock_value", lang): i["stock_value"],
                        "Low Stock": i["is_low_stock"],
                        "Active": i["is_active"],
                    }
                    for i in items
                ],
                use_container_width=True,
                hide_index=True,
            )

            if has_permission(verified, Permission.INVENTORY_UPDATE):
                with st.expander("Update Item / Status", expanded=False):
                    sel_id = st.selectbox(
                        t("item_name", lang),
                        options=[i["id"] for i in items],
                        format_func=lambda iid: next(
                            f"{x['item_code']} - {x['name']}" for x in items if x["id"] == iid
                        ),
                    )
                    target = next(x for x in items if x["id"] == sel_id)
                    with st.form(f"upd_inv_{sel_id}"):
                        u_name = st.text_input(t("item_name", lang), value=target["name"])
                        u_min = st.number_input(t("min_stock_level", lang), min_value=0.0, value=float(target["min_stock_level"]))
                        u_cost = st.number_input(t("unit_cost", lang), min_value=0.0, value=float(target["unit_cost"]))
                        u_active = st.checkbox(t("active", lang), value=target["is_active"])
                        u_sub = st.form_submit_button(t("save_changes", lang))

                    if u_sub:
                        try:
                            container.inventory_service.update_item(
                                verified,
                                sel_id,
                                name=u_name,
                                min_stock_level=u_min,
                                unit_cost=u_cost,
                                is_active=u_active,
                            )
                            st.success(t("save_changes", lang))
                            st.rerun()
                        except DairyMitraError as exc:
                            render_safe_error(exc)
    idx += 1

    with tabs[idx]:
        try:
            movements = container.inventory_service.list_stock_movements(verified, limit=200)
            if not movements:
                st.info(t("no_records", lang))
            else:
                st.dataframe(humanize_rows(movements), use_container_width=True, hide_index=True)
        except DairyMitraError as exc:
            render_safe_error(exc)
    idx += 1

    if can_adjust:
        with tabs[idx]:
            try:
                all_items = container.inventory_service.search_items(verified)
            except DairyMitraError as exc:
                render_safe_error(exc)
                all_items = []
            if not all_items:
                st.info(t("no_records", lang))
            else:
                with st.form("stock_adjust_form"):
                    adj_id = st.selectbox(
                        t("item_name", lang),
                        options=[i["id"] for i in all_items],
                        format_func=lambda iid: next(
                            f"{x['item_code']} - {x['name']} ({x['current_stock']} {x['unit']})"
                            for x in all_items
                            if x["id"] == iid
                        ),
                    )
                    adj_delta = st.number_input(t("adjustment_delta", lang), step=1.0, value=0.0)
                    adj_reason = st.text_input(t("adjustment_reason", lang), max_chars=300)
                    confirmed = st.checkbox(t("confirm_action", lang))
                    adj_sub = st.form_submit_button(t("stock_adjustment", lang))

                if adj_sub:
                    if not confirmed:
                        st.warning(t("confirm_action", lang))
                    else:
                        try:
                            res = container.inventory_service.adjust_stock(
                                verified,
                                adj_id,
                                quantity_delta=adj_delta,
                                reason=adj_reason,
                            )
                            st.success(f"{res['item_code']} -> {res['current_stock']} {res['unit']}")
                            st.rerun()
                        except DairyMitraError as exc:
                            render_safe_error(exc)
