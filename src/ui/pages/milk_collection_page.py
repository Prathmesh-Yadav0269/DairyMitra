"""Milk Collection and Configurable Rate Rules Streamlit page."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import humanize_rows, render_page_header
from src.ui.layout import render_safe_error
from src.ui.session_state import get_or_create_form_idempotency_key, rotate_form_idempotency_key

_MILK_TYPES = ["COW", "BUFFALO", "MIXED"]
_SHIFTS = ["MORNING", "EVENING"]


def render_milk_collection_page(
    container: AppContainer,
    actor: ActorContext | None,
    lang: str,
) -> None:
    """Render milk collection entry, records/corrections, and cooperative rate rules."""
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.MILK_COLLECTION_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("milk_collection_heading", lang), subtitle=t("milk_collection_subtitle", lang), icon="🥛")

    can_create = has_permission(verified, Permission.MILK_COLLECTION_CREATE)
    can_manage_rates = has_permission(verified, Permission.MILK_RATES_MANAGE)

    tab_names = [t("collection_records", lang)]
    if can_create:
        tab_names.insert(0, t("new_collection", lang))
    if has_permission(verified, Permission.MILK_RATES_READ):
        tab_names.append(t("rate_config_heading", lang))

    tabs = st.tabs(tab_names)
    idx = 0

    if can_create:
        with tabs[idx]:
            st.caption(t("no_rate_configured_hint", lang))
            try:
                active_farmers = container.farmer_service.search_farmers(
                    verified,
                    is_active=True,
                    limit=200,
                )
            except DairyMitraError as exc:
                render_safe_error(exc)
                active_farmers = []

            if not active_farmers:
                st.warning(t("no_records", lang))
            else:
                with st.form("milk_collection_form", clear_on_submit=False):
                    c1, c2 = st.columns(2)
                    with c1:
                        farmer_id = st.selectbox(
                            t("select_farmer", lang),
                            options=[f["id"] for f in active_farmers],
                            format_func=lambda fid: next(
                                f"{item['farmer_code']} - {item['full_name']}"
                                for item in active_farmers
                                if item["id"] == fid
                            ),
                        )
                        milk_type = st.selectbox(t("milk_type", lang), options=_MILK_TYPES)
                        shift = st.selectbox(t("shift", lang), options=_SHIFTS)
                        coll_date = st.date_input(t("collection_date", lang))
                    with c2:
                        quantity = st.number_input(
                            t("quantity_liters", lang),
                            min_value=0.01,
                            max_value=100000.0,
                            step=0.5,
                            value=1.0,
                        )
                        fat = st.number_input(
                            t("fat_percent", lang),
                            min_value=0.5,
                            max_value=15.0,
                            step=0.1,
                            value=4.0,
                        )
                        snf = st.number_input(
                            t("snf_percent", lang),
                            min_value=4.0,
                            max_value=15.0,
                            step=0.1,
                            value=8.5,
                        )
                        manual_rate = st.text_input(t("manual_rate_input", lang), value="")

                    notes = st.text_input(t("notes_optional", lang), max_chars=300)
                    submitted = st.form_submit_button(t("new_collection", lang))

                if submitted:
                    idem_key = get_or_create_form_idempotency_key("milk_collection_form")
                    try:
                        created = container.milk_collection_service.record_collection(
                            verified,
                            farmer_id=farmer_id,
                            milk_type=milk_type,
                            quantity_liters=quantity,
                            fat_percent=fat,
                            snf_percent=snf,
                            shift=shift,
                            collection_datetime=coll_date,
                            manual_rate=manual_rate or None,
                            notes=notes or None,
                            idempotency_key=idem_key,
                        )
                        rotate_form_idempotency_key("milk_collection_form")
                        st.success(
                            f"{created['collection_ref']} | {created['quantity_liters']} L @ {created['rate_per_liter']} = {created['total_amount']}"
                        )
                        st.rerun()
                    except DairyMitraError as exc:
                        render_safe_error(exc)
        idx += 1

    with tabs[idx]:
        f1, f2, f3 = st.columns(3)
        with f1:
            q_text = st.text_input("Search Ref / Farmer", key="coll_filter_q")
        with f2:
            m_filter = st.selectbox(t("milk_type", lang), options=["ALL", *_MILK_TYPES], key="coll_filter_m")
        with f3:
            s_filter = st.selectbox(
                t("status_filter", lang),
                options=["ALL", "RECORDED", "CORRECTED", "VOIDED"],
                key="coll_filter_s",
            )

        try:
            records = container.milk_collection_service.list_collections(
                verified,
                milk_type=None if m_filter == "ALL" else m_filter,
                status=None if s_filter == "ALL" else s_filter,
                query_text=q_text or None,
            )
        except DairyMitraError as exc:
            render_safe_error(exc)
            records = []

        if not records:
            st.info(t("no_records", lang))
        else:
            rows = [
                {
                    t("collection_ref", lang): r["collection_ref"],
                    t("collection_date", lang): r["collection_date"],
                    t("farmer_code", lang): r["farmer_code"],
                    t("full_name", lang): r["farmer_name"],
                    t("shift", lang): r["shift"],
                    t("milk_type", lang): r["milk_type"],
                    t("quantity_liters", lang): r["quantity_liters"],
                    t("fat_percent", lang): r["fat_percent"],
                    t("snf_percent", lang): r["snf_percent"],
                    t("rate_per_liter", lang): r["rate_per_liter"],
                    t("total_amount", lang): r["total_amount"],
                    t("status_col", lang): r["status"],
                    t("record_type_col", lang): t("demo_data_badge", lang) if r.get("is_demo") else t("real_data_badge", lang),
                }
                for r in records
            ]
            st.dataframe(rows, use_container_width=True, hide_index=True)

            if has_permission(verified, Permission.MILK_COLLECTION_CORRECT):
                eligible = [r for r in records if r["status"] != "VOIDED"]
                if eligible:
                    with st.expander(t("correct_record", lang), expanded=False):
                        selected_coll_id = st.selectbox(
                            t("collection_ref", lang),
                            options=[r["id"] for r in eligible],
                            format_func=lambda cid: next(
                                f"{x['collection_ref']} ({x['farmer_code']} - {x['quantity_liters']} L)"
                                for x in eligible
                                if x["id"] == cid
                            ),
                        )
                        target = next(x for x in eligible if x["id"] == selected_coll_id)
                        with st.form(f"correct_coll_form_{selected_coll_id}"):
                            c_qty = st.number_input(
                                t("quantity_liters", lang),
                                min_value=0.01,
                                max_value=100000.0,
                                value=float(target["quantity_liters"]),
                            )
                            c_fat = st.number_input(
                                t("fat_percent", lang),
                                min_value=0.5,
                                max_value=15.0,
                                value=float(target["fat_percent"]),
                            )
                            c_snf = st.number_input(
                                t("snf_percent", lang),
                                min_value=4.0,
                                max_value=15.0,
                                value=float(target["snf_percent"]),
                            )
                            c_rate = st.text_input(
                                t("rate_per_liter", lang),
                                value=str(target["rate_per_liter"]),
                            )
                            c_reason = st.text_input(t("correction_reason", lang), max_chars=300)
                            c_void = st.checkbox("Void record")
                            c_submit = st.form_submit_button(t("save_changes", lang))

                        if c_submit:
                            try:
                                container.milk_collection_service.correct_collection(
                                    verified,
                                    selected_coll_id,
                                    reason=c_reason,
                                    quantity_liters=c_qty,
                                    fat_percent=c_fat,
                                    snf_percent=c_snf,
                                    manual_rate=c_rate,
                                    void_record=c_void,
                                )
                                st.success(t("save_changes", lang))
                                st.rerun()
                            except DairyMitraError as exc:
                                render_safe_error(exc)
    idx += 1

    if has_permission(verified, Permission.MILK_RATES_READ):
        with tabs[idx]:
            st.caption(t("no_rate_configured_hint", lang))
            if can_manage_rates:
                with st.expander(t("create_rate_config", lang), expanded=False):
                    with st.form("linear_rate_form", clear_on_submit=True):
                        r_code = st.text_input(t("config_code", lang), max_chars=40)
                        r_milk = st.selectbox(t("milk_type", lang), options=_MILK_TYPES, key="rate_milk_sel")
                        r_base = st.number_input(t("base_rate", lang), min_value=0.0, value=0.0, step=0.5)
                        r_fat = st.number_input(t("fat_factor", lang), min_value=0.0, value=0.0, step=0.5)
                        r_snf = st.number_input(t("snf_factor", lang), min_value=0.0, value=0.0, step=0.5)
                        r_min = st.number_input(t("min_rate", lang), min_value=0.01, value=1.0, step=0.5)
                        r_notes = st.text_input(t("notes_optional", lang), max_chars=300, key="rate_notes")
                        r_submit = st.form_submit_button(t("create_rate_config", lang))

                    if r_submit:
                        try:
                            created_rule = container.milk_rate_service.configure_linear_rule(
                                verified,
                                config_code=r_code,
                                milk_type=r_milk,
                                base_rate=r_base,
                                fat_factor=r_fat,
                                snf_factor=r_snf,
                                min_rate=r_min,
                                notes=r_notes or None,
                            )
                            st.success(f"Saved rate rule `{created_rule['config_code']}`")
                            st.rerun()
                        except DairyMitraError as exc:
                            render_safe_error(exc)

            try:
                configs = container.milk_rate_service.list_rate_configs(verified)
                if not configs:
                    st.info(t("no_records", lang))
                else:
                    st.dataframe(humanize_rows(configs), use_container_width=True, hide_index=True)
            except DairyMitraError as exc:
                render_safe_error(exc)
