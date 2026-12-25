"""Farmer Management Streamlit page (registration, directory, profile, and history)."""

import streamlit as st

from src.core.exceptions import DairyMitraError
from src.core.i18n import t
from src.security.permissions import Permission
from src.security.rbac import ActorContext, has_permission, require_authenticated
from src.services.system_service import AppContainer
from src.ui.components import render_page_header
from src.ui.layout import render_safe_error

_MILK_TYPES = ["COW", "BUFFALO", "MIXED"]


def render_farmers_page(container: AppContainer, actor: ActorContext | None, lang: str) -> None:
    """Render farmer registration, searchable directory, profile updates, and history."""
    verified = require_authenticated(actor)
    if not has_permission(verified, Permission.FARMERS_READ):
        st.error(t("no_permission", lang))
        return

    render_page_header(t("farmers_heading", lang), subtitle=t("farmers_subtitle", lang), icon="🧑‍🌾")

    tab_labels = [t("farmer_directory", lang), t("farmer_profile_history", lang)]
    can_create = has_permission(verified, Permission.FARMERS_CREATE)
    if can_create:
        tab_labels.insert(0, t("register_farmer", lang))

    tabs = st.tabs(tab_labels)
    tab_idx = 0

    if can_create:
        with tabs[tab_idx]:
            with st.form("register_farmer_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                with c1:
                    farmer_code = st.text_input(t("farmer_code", lang), max_chars=32)
                    full_name = st.text_input(t("full_name", lang), max_chars=120)
                    contact_number = st.text_input(t("contact_number", lang), max_chars=20)
                with c2:
                    village = st.text_input(t("village", lang), max_chars=100)
                    address = st.text_input(t("address", lang), max_chars=250)
                    milk_types = st.multiselect(t("milk_types_supplied", lang), options=_MILK_TYPES)
                reg_date = st.date_input(t("registration_date", lang))
                notes = st.text_input(t("notes_optional", lang), max_chars=300)
                submitted = st.form_submit_button(t("register_farmer", lang))

            if submitted:
                try:
                    created = container.farmer_service.register_farmer(
                        verified,
                        farmer_code=farmer_code,
                        full_name=full_name,
                        contact_number=contact_number,
                        village=village,
                        address=address,
                        registration_date=reg_date,
                        milk_types_supplied=milk_types,
                        notes=notes or None,
                    )
                    st.success(f"{created['farmer_code']} - {created['full_name']}")
                    st.rerun()
                except DairyMitraError as exc:
                    render_safe_error(exc)
        tab_idx += 1

    with tabs[tab_idx]:
        f1, f2, f3 = st.columns([3, 2, 1])
        with f1:
            query_text = st.text_input(t("search_farmers", lang), key="farmer_search_q")
        with f2:
            village_filter = st.text_input(t("village", lang), key="farmer_search_village")
        with f3:
            status_opt = st.selectbox(
                t("status_filter", lang),
                options=["ALL", "ACTIVE", "INACTIVE"],
                key="farmer_search_status",
            )
        is_active_filter = True if status_opt == "ACTIVE" else (False if status_opt == "INACTIVE" else None)

        try:
            page_size = 100
            page_num = int(st.number_input("Page", min_value=1, value=1, step=1, key="farmer_search_page"))
            page_res = container.farmer_service.search_farmers_paginated(
                verified,
                query_text=query_text or None,
                village=village_filter or None,
                is_active=is_active_filter,
                limit=page_size,
                skip=(page_num - 1) * page_size,
            )
            farmers = page_res["items"]
            total_farmers = page_res["total_count"]
        except DairyMitraError as exc:
            render_safe_error(exc)
            return

        if not farmers:
            st.info(t("no_records", lang))
        else:
            start_idx = page_res["skip"] + 1
            end_idx = page_res["skip"] + len(farmers)
            st.caption(f"Showing {start_idx}–{end_idx} of {total_farmers} farmer(s)")
            rows = [
                {
                    t("farmer_code", lang): f["farmer_code"],
                    t("full_name", lang): f["full_name"],
                    t("contact_number", lang): f["contact_number"],
                    t("village", lang): f["village"],
                    t("milk_types_supplied", lang): ", ".join(f["milk_types_supplied"]),
                    t("status_col", lang): t("active", lang) if f["is_active"] else t("inactive", lang),
                    t("record_type_col", lang): t("demo_data_badge", lang) if f.get("is_demo") else t("real_data_badge", lang),
                }
                for f in farmers
            ]
            st.dataframe(rows, use_container_width=True, hide_index=True)

    with tabs[tab_idx + 1]:
        try:
            all_farmers = container.farmer_service.search_farmers(verified, limit=200)
        except DairyMitraError as exc:
            render_safe_error(exc)
            return

        if not all_farmers:
            st.info(t("no_records", lang))
            return

        selected_id = st.selectbox(
            t("select_farmer", lang),
            options=[f["id"] for f in all_farmers],
            format_func=lambda fid: next(
                f"{item['farmer_code']} - {item['full_name']} ({item['village']})"
                for item in all_farmers
                if item["id"] == fid
            ),
        )
        selected_farmer = next(f for f in all_farmers if f["id"] == selected_id)

        c_left, c_right = st.columns([2, 1])
        with c_left:
            st.write(f"**{t('farmer_code', lang)}:** `{selected_farmer['farmer_code']}`")
            st.write(f"**{t('full_name', lang)}:** {selected_farmer['full_name']}")
            st.write(f"**{t('contact_number', lang)}:** {selected_farmer['contact_number']}")
            st.write(f"**{t('village', lang)}:** {selected_farmer['village']}")
            st.write(f"**{t('address', lang)}:** {selected_farmer['address']}")
        with c_right:
            status_txt = t("active", lang) if selected_farmer["is_active"] else t("inactive", lang)
            st.metric("Status", status_txt)
            if has_permission(verified, Permission.FARMERS_STATUS_UPDATE):
                target_active = not selected_farmer["is_active"]
                btn_lbl = t("activate", lang) if target_active else t("deactivate", lang)
                if st.button(btn_lbl, key=f"toggle_farmer_{selected_id}"):
                    try:
                        container.farmer_service.set_farmer_active_status(
                            verified,
                            selected_id,
                            target_active,
                        )
                        st.rerun()
                    except DairyMitraError as exc:
                        render_safe_error(exc)

        if has_permission(verified, Permission.FARMERS_UPDATE):
            with st.expander(t("update_farmer", lang), expanded=False):
                with st.form(f"update_farmer_form_{selected_id}"):
                    u_name = st.text_input(t("full_name", lang), value=selected_farmer["full_name"])
                    u_contact = st.text_input(t("contact_number", lang), value=selected_farmer["contact_number"])
                    u_village = st.text_input(t("village", lang), value=selected_farmer["village"])
                    u_address = st.text_input(t("address", lang), value=selected_farmer["address"])
                    u_types = st.multiselect(
                        t("milk_types_supplied", lang),
                        options=_MILK_TYPES,
                        default=[m for m in selected_farmer["milk_types_supplied"] if m in _MILK_TYPES],
                    )
                    u_notes = st.text_input(t("notes_optional", lang), value=selected_farmer["notes"])
                    u_submit = st.form_submit_button(t("save_changes", lang))

                if u_submit:
                    try:
                        container.farmer_service.update_farmer(
                            verified,
                            selected_id,
                            full_name=u_name,
                            contact_number=u_contact,
                            village=u_village,
                            address=u_address,
                            milk_types_supplied=u_types,
                            notes=u_notes,
                        )
                        st.success(t("save_changes", lang))
                        st.rerun()
                    except DairyMitraError as exc:
                        render_safe_error(exc)

        if has_permission(verified, Permission.MILK_COLLECTION_READ):
            st.subheader(t("farmer_history", lang))
            try:
                history = container.report_service.get_farmer_history(verified, selected_id)
                summary = history["summary"]
                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Entries", summary["entries"])
                m2.metric(t("quantity_liters", lang), summary["total_quantity_liters"])
                m3.metric(t("total_amount", lang), summary["total_amount"])
                m4.metric("Avg FAT / SNF", f"{summary['weighted_avg_fat']}% / {summary['weighted_avg_snf']}%")

                if history["collections"]:
                    coll_rows = [
                        {
                            t("collection_ref", lang): c["collection_ref"],
                            t("collection_date", lang): c["collection_date"],
                            t("shift", lang): c["shift"],
                            t("milk_type", lang): c["milk_type"],
                            t("quantity_liters", lang): c["quantity_liters"],
                            t("fat_percent", lang): c["fat_percent"],
                            t("snf_percent", lang): c["snf_percent"],
                            t("rate_per_liter", lang): c["rate_per_liter"],
                            t("total_amount", lang): c["total_amount"],
                            "Status": c["status"],
                        }
                        for c in history["collections"]
                    ]
                    st.dataframe(coll_rows, use_container_width=True, hide_index=True)
                else:
                    st.info(t("no_records", lang))
            except DairyMitraError as exc:
                render_safe_error(exc)
